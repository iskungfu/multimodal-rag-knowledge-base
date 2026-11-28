"""全市场收盘采集：持久进度、互斥租约、有限重试及真实日期核验。"""

from datetime import datetime, timedelta, timezone
import threading
import time
from uuid import uuid4

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from knowledge.market.batch import BatchQuotes
from knowledge.market.models import DailyQuote, SHANGHAI, date_window, security_name
from knowledge.market.security_status import NON_TRADING, status_by_code, status_counts
from knowledge.summary.indices import OVERVIEW_INDICES
from knowledge.market.universe import MarketUniverse


class CollectionBusy(RuntimeError):
    pass


class CollectionStopped(RuntimeError):
    pass


class CollectionRepository:
    def __init__(self, runs, locks):
        self.runs, self.locks = runs, locks
        self.runs.create_index("updated_at")

    def recover(self, now):
        for record in self.runs.find({"status": "running", "lease_until": {"$lte": now}}):
            if self.locks.find_one({"_id": "market", "token": record["token"], "lease_until": {"$gt": now}}):
                continue
            completed = set(record.get("completed_codes", []))
            items = record.get("universe", [])
            states = status_by_code(record.get("security_status"), items, datetime.fromisoformat(record["date"]).date())
            failures = [{"code": item["code"], "reason": "进程中断，尚未确认已保存"}
                        for item in items if item["code"] not in completed and states.get(item["code"]) not in NON_TRADING]
            self.runs.update_one({"_id": record["_id"], "token": record["token"], "status": "running", "lease_until": {"$lte": now}}, {
                "$set": {"status": "failed", "error": "采集进程中断或租约过期，可重试未完成证券", "updated_at": now,
                         "failures": failures, "failed": len(failures), "pending": 0,
                         "status_counts": status_counts(items, states, completed)},
            })

    def claim(self, day, now, retry=False):
        self.recover(now)
        previous = self.runs.find_one({"_id": day.isoformat()})
        if previous and previous["status"] == "completed" and not retry:
            return None
        token = uuid4().hex
        lease = now + timedelta(seconds=180)
        try:
            lock = self.locks.find_one_and_update({"_id": "market", "lease_until": {"$lte": now}}, {
                "$set": {"token": token, "lease_until": lease},
            }, upsert=True, return_document=ReturnDocument.AFTER)
        except DuplicateKeyError:
            raise CollectionBusy("全市场采集正在进行，请查看进度") from None
        if not lock:
            raise CollectionBusy("全市场采集正在进行")
        try:
            query = {"_id": day.isoformat(), "token": previous["token"] if previous else {"$exists": False}}
            updated = self.runs.update_one(query, {
                "$set": {"date": day.isoformat(), "status": "running", "token": token, "lease_until": lease,
                         "error": "", "phase": "preparing", "updated_at": now},
                "$setOnInsert": {"created_at": now, "total": 0, "succeeded": 0, "failed": 0,
                                 "completed_codes": [], "failures": [], "pending": 0, "universe_complete": False},
                "$inc": {"attempts": 1},
            }, upsert=previous is None)
            if not updated.matched_count and updated.upserted_id is None:
                raise CollectionStopped("采集任务已被新的请求接管")
            self.renew(day, token, now)
        except DuplicateKeyError:
            self.release(token)
            raise CollectionStopped("采集任务已被新的请求接管") from None
        except Exception:
            self.release(token)
            raise
        return token

    def renew(self, day, token, now):
        lease = now + timedelta(seconds=180)
        result = self.locks.update_one({"_id": "market", "token": token, "lease_until": {"$gt": now}},
                                       {"$set": {"lease_until": lease}})
        if result.matched_count != 1:
            raise CollectionStopped("采集租约失效")
        result = self.runs.update_one({"_id": day.isoformat(), "token": token, "status": "running"},
                                     {"$set": {"lease_until": lease, "updated_at": now}})
        if result.matched_count != 1:
            raise CollectionStopped("采集任务已失效")

    def save_progress(self, day, token, now, **fields):
        result = self.runs.update_one({"_id": day.isoformat(), "token": token, "status": "running", "lease_until": {"$gt": now}},
                                     {"$set": {**fields, "updated_at": now}})
        if result.matched_count != 1:
            raise CollectionStopped("采集任务已失效")

    def release(self, token):
        self.locks.delete_one({"_id": "market", "token": token})

    def get(self, day, now):
        self.recover(now)
        return self.public_record(self.runs.find_one({"_id": day.isoformat()}, {"_id": 0, "token": 0, "lease_until": 0,
                                                                              "completed_codes": 0, "universe": 0}))

    def latest(self, now):
        self.recover(now)
        return self.public_record(self.runs.find_one({}, {"_id": 0, "token": 0, "lease_until": 0,
                                                        "completed_codes": 0, "universe": 0}, sort=[("updated_at", -1)]))

    @staticmethod
    def public_record(record):
        if record and record.get("security_status"):
            evidence = record["security_status"]
            evidence["items"] = [row for row in evidence.get("items", []) if row.get("status") in NON_TRADING]
        return record


class MarketCollectionService:
    def __init__(self, repository, quotes, *, universe=None, batch=None, indices=None, security_status=None, now=None, clock=time.monotonic, budget=1200):
        self.repository, self.quotes = repository, quotes
        self.universe, self.batch = universe or MarketUniverse(), batch or BatchQuotes()
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.clock, self.budget = clock, budget
        self.guard = threading.Lock()
        self.stop = threading.Event()
        self.worker = None
        self.indices = indices
        self.security_status = security_status

    def validate_day(self, day):
        now = self.now()
        day = day or now.astimezone(SHANGHAI).date()
        date_window(day, day, now)
        if (now.astimezone(SHANGHAI).date() - day).days > 366:
            raise ValueError("仅支持最近 366 天内已收盘日期")
        if day.weekday() > 4:
            raise ValueError("请选择已收盘的工作日，节假日仍须由实际行情核验")
        return day

    def start(self, day=None, retry=False):
        day = self.validate_day(day)
        with self.guard:
            if self.worker and self.worker.is_alive():
                raise CollectionBusy("全市场采集正在进行，请查看进度")
            token = self.repository.claim(day, self.now(), retry)
            if token is None:
                return {"started": False, "record": self.repository.get(day, self.now())}
            self.stop.clear()
            self.worker = threading.Thread(target=self.run, args=(day, token), daemon=True,
                                           name="market-collection")
            try:
                self.worker.start()
            except Exception:
                self.repository.save_progress(day, token, self.now(), status="failed", error="采集线程无法启动，请重试")
                self.repository.release(token)
                raise
        return {"started": True, "record": self.repository.get(day, self.now())}

    def run(self, day, token):
        started = self.clock()
        renewed = started - 30
        items, completed, failures = [], set(), {}
        incomplete = set()
        snapshot_errors = {}
        states, excluded = {}, set()

        def checkpoint(force=False):
            nonlocal renewed
            if self.stop.is_set() or self.clock() - started >= self.budget:
                raise CollectionStopped("采集达到时间上限或服务正在停止，可重试剩余证券")
            if force or self.clock() - renewed >= 30:
                self.repository.renew(day, token, self.now())
                renewed = self.clock()

        def publish_progress(**fields):
            pending_codes = {item["code"] for item in items} - completed - excluded - failures.keys()
            self.repository.save_progress(day, token, self.now(), succeeded=len(completed), failed=len(failures),
                                          expected=len(items) - len(excluded), pending=len(pending_codes),
                                          status_counts=status_counts(items, states, completed, pending_codes),
                                          incomplete_fields=len(incomplete),
                                          data_warning="部分已保存行情缺少估值或其他可选字段" if incomplete else "",
                                          completed_codes=sorted(completed),
                                          failures=[{"code": code, "reason": reason}
                                                    for code, reason in sorted(failures.items())], **fields)

        def save_group(group, quotes, errors, final):
            expected = {item["code"]: item["name"] for item in group}
            for quote in quotes:
                if quote.code not in expected or quote.date != day or security_name(quote.name) != security_name(expected[quote.code]):
                    raise ValueError("批次返回不匹配行情")
            if len({quote.code for quote in quotes}) != len(quotes):
                raise ValueError("批次返回重复行情")
            checkpoint(force=True)
            stored = self.quotes.save_missing(quotes)
            for row in stored:
                try:
                    saved = DailyQuote.model_validate(row)
                    if saved.date != day or security_name(saved.name) != security_name(expected[saved.code]):
                        raise ValueError("已有行情与目录不符")
                    completed.add(saved.code)
                    if any(getattr(saved, field) is None for field in ("pe", "pb", "turnover", "change_pct", "amount")):
                        incomplete.add(saved.code)
                except (ValueError, KeyError):
                    errors[row["code"]] = "已有记录格式或身份不符，需通过单股刷新核对"
                    failures[row["code"]] = errors[row["code"]]
            if final:
                for code in expected:
                    if code in completed or code in failures:
                        continue
                    reason = errors.get(code, "无可核实的目标日行情")
                    failures[code] = f"{snapshot_errors[code]}；{reason}" if code in snapshot_errors else reason
            publish_progress()

        try:
            if self.indices is not None:
                index_status = []
                checkpoint(force=True)
                self.repository.save_progress(day, token, self.now(), indices=[], phase="indices")
                for symbol in OVERVIEW_INDICES:
                    checkpoint(force=True)
                    try:
                        rows, warnings = self.indices.fetch(symbol, day - timedelta(days=366), day, self.now())
                        index_status.append({"symbol": symbol, "status": "completed", "samples": len(rows), "warnings": warnings})
                    except Exception:
                        index_status.append({"symbol": symbol, "status": "unavailable", "samples": 0,
                                             "warnings": ["目标日指数未核实，已保存的历史数据保留"]})
                    checkpoint(force=True)
                    self.repository.save_progress(day, token, self.now(), indices=index_status)
            checkpoint(force=True)
            self.repository.save_progress(day, token, self.now(), phase="stocks")
            universe = self.universe.fetch(checkpoint)
            items = universe["items"]
            codes = {item["code"] for item in items}
            previous = self.repository.runs.find_one({"_id": day.isoformat()}, {"security_status": 1}) or {}
            prior = previous.get("security_status")
            states = status_by_code(prior, items, day)
            evidence = prior if states else None
            excluded = {code for code, state in states.items() if state in NON_TRADING}
            names = {item["code"]: item["name"] for item in items}
            for row in self.quotes.collection.find({"date": day.isoformat(), "code": {"$in": list(codes)}}):
                try:
                    cached = DailyQuote.model_validate(row)
                    if security_name(cached.name) != security_name(names[cached.code]):
                        raise ValueError("已有行情与目录不符")
                    completed.add(cached.code)
                    if any(getattr(cached, field) is None for field in ("pe", "pb", "turnover", "change_pct", "amount")):
                        incomplete.add(cached.code)
                except ValueError:
                    failures[row["code"]] = "已有记录格式或身份不符，需通过单股刷新核对"
            stored_completed, stored_incomplete, stored_failures = completed.copy(), incomplete.copy(), failures.copy()
            completed -= excluded
            incomplete -= excluded
            failures = {code: reason for code, reason in failures.items() if code not in excluded}
            publish_progress(total=len(items), phase="security_status" if self.security_status is not None else "stocks", security_status=evidence,
                             universe=items, universe_source=universe["source"], universe_complete=universe["complete"],
                             reported_total=universe.get("reported_total", len(items)), excluded_codes=universe.get("excluded_codes", []),
                             warning="" if universe["complete"] else "证券目录使用备用源或含未识别代码，覆盖范围未完全核实，不能视为全市场成功")
            checkpoint()
            if self.security_status is not None:
                try:
                    evidence = self.security_status.fetch(items, day, self.now(), checkpoint, previous=prior)
                except CollectionStopped:
                    raise
                except Exception:
                    evidence = {"date": day.isoformat(), "source": "baostock", "items": [],
                                "available": False, "warning": "证券状态暂不可用，未核实的证券仍保留在应核对范围"}
                checkpoint(force=True)
                if evidence.get("available") is False and status_by_code(prior, items, day):
                    evidence = {**prior, "cached": True, "last_attempt_at": self.now(),
                                "warning": evidence.get("warning", "") + "；沿用同日已核实状态，核对时间保持原值"}
                states = status_by_code(evidence, items, day)
                excluded = {code for code, state in states.items() if state in NON_TRADING}
                completed = stored_completed - excluded
                incomplete = stored_incomplete - excluded
                failures = {code: reason for code, reason in stored_failures.items() if code not in excluded}
            pending = [item for item in items if item["code"] not in completed and item["code"] not in failures and item["code"] not in excluded]
            publish_progress(phase="stocks", security_status=evidence)
            for offset in range(0, len(pending), 50):
                checkpoint()
                group = pending[offset:offset + 50]
                quotes, errors = self.batch.fetch_snapshots(group, day, self.now(), checkpoint)
                snapshot_errors.update(errors)
                save_group(group, quotes, errors, False)
            for item in pending:
                if item["code"] in completed or item["code"] in failures:
                    continue
                checkpoint()
                quotes, errors = self.batch.fetch_history([item], day, self.now(), checkpoint)
                save_group([item], quotes, errors, True)
            checkpoint()
            status = "completed" if len(completed) + len(excluded) == len(items) and universe["complete"] else "partial"
            if not completed and not excluded:
                status = "failed"
            self.repository.save_progress(day, token, self.now(), status=status, finished_at=self.now(),
                                          error="没有目标日收盘数据，可能休市或来源不可用" if not completed and not excluded else "")
        except Exception as exc:
            message = str(exc) if isinstance(exc, CollectionStopped) else "全市场采集未完成，已入库行情保留，可重试"
            try:
                remaining = [{"code": item["code"], "reason": failures.get(item["code"], "本轮未完成，可继续补采")}
                             for item in items if item["code"] not in completed and item["code"] not in excluded]
                fields = {"failed": len(remaining), "failures": remaining, "pending": 0,
                          "status_counts": status_counts(items, states, completed)} if items else {}
                self.repository.save_progress(day, token, self.now(), status="failed", error=message, **fields)
            except Exception:
                pass
        finally:
            try:
                self.repository.release(token)
            except Exception:
                pass
