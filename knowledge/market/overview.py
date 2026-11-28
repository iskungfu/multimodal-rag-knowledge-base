"""只读投资总览：同一实际行情日、独立字段覆盖率、明确缺失。"""
from datetime import date, datetime, timedelta, timezone
import math

from knowledge.market.models import DailyQuote, date_window, market_symbol, security_name
from knowledge.market.security_status import NON_TRADING, status_by_code, status_counts
from knowledge.summary.indices import IndexQuote, OVERVIEW_INDICES


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class MarketOverview:
    def __init__(self, quotes, indices, runs, *, now=None):
        self.quotes, self.indices, self.runs = quotes, indices, runs
        self.now = now or (lambda: datetime.now(timezone.utc))

    def stock_rows(self, day, universe=None):
        rows = []
        for row in self.quotes.find({"date": day.isoformat()}, {"_id": 0, "raw": 0}):
            try:
                parsed = DailyQuote.model_validate({**row, "raw": {}})
                market_symbol(parsed.code)
                if universe is not None and (parsed.code not in universe or
                        security_name(parsed.name) != security_name(universe[parsed.code])):
                    continue
            except (ValueError, TypeError):
                continue
            rows.append(parsed.model_dump(mode="json", exclude={"raw"}))
        return rows

    def index_rows(self, symbol, start, end):
        rows = []
        for row in self.indices.find({"symbol": symbol, "date": {
                "$gte": start.isoformat(), "$lte": end.isoformat()}}, {"_id": 0, "raw": 0}).sort("date", 1):
            try:
                parsed = IndexQuote.model_validate({**row, "raw": {}})
                if parsed.name != OVERVIEW_INDICES[symbol][1]:
                    continue
            except (ValueError, TypeError):
                continue
            rows.append(parsed.model_dump(mode="json", exclude={"raw"}))
        return rows

    def valid_day(self, day):
        run = self.runs.find_one({"date": day.isoformat()}, {"universe": 1, "security_status": 1}) or {}
        items = run.get("universe", [])
        universe = {item["code"]: item["name"] for item in items}
        states = status_by_code(run.get("security_status"), items, day)
        return any(states.get(row["code"]) not in NON_TRADING for row in self.stock_rows(day, universe or None)) or any(
            self.index_rows(symbol, day, day) for symbol in OVERVIEW_INDICES)

    def read(self, day=None, months=1):
        if months not in (1, 3, 6, 12):
            raise ValueError("时间范围只能为 1、3、6、12 个月")
        _, latest_allowed = date_window(None, None, self.now())
        earliest = latest_allowed - timedelta(days=366)
        if day is not None:
            date_window(day, day, self.now())
            if day < earliest:
                raise ValueError("请选择最近 366 天内的日期")
        candidates = set()
        for collection in (self.quotes, self.indices):
            candidates.update(collection.distinct("date", {"date": {"$gte": earliest.isoformat(), "$lte": latest_allowed.isoformat()},
                                                            "close": {"$gt": 0, "$lt": 1e15}}))
        available = []
        for value in sorted(candidates, reverse=True):
            try:
                candidate = date.fromisoformat(value)
            except (ValueError, TypeError):
                continue
            available.append(candidate.isoformat())
        selected = day
        if selected is None:
            for value in available:
                candidate = date.fromisoformat(value)
                if self.valid_day(candidate):
                    selected = candidate
                    break
        result = {"date": selected.isoformat() if selected else None, "dates": available,
                  "latest_allowed_date": latest_allowed.isoformat(), "months": months,
                  "indices": [], "market": None, "collection": None}
        if selected is None:
            result["indices"] = [{"symbol": s, "name": n[1], "latest": None, "history": []} for s, n in OVERVIEW_INDICES.items()]
            return result
        start = selected - timedelta(days={1: 31, 3: 92, 6: 183, 12: 366}[months])
        for symbol, (_, name) in OVERVIEW_INDICES.items():
            history = self.index_rows(symbol, start, selected)
            result["indices"].append({"symbol": symbol, "name": name, "history": history,
                                      "latest": next((r for r in reversed(history) if r["date"] == selected.isoformat()), None)})
        run = self.runs.find_one({"date": selected.isoformat()}, {"_id": 0}) or {}
        items = run.get("universe", [])
        universe = {item["code"]: item["name"] for item in items}
        evidence = run.get("security_status") or {}
        states = status_by_code(evidence, items, selected)
        excluded = {code for code, state in states.items() if state in NON_TRADING}
        rows = [row for row in self.stock_rows(selected, universe or None) if row["code"] not in excluded]
        expected = len(universe) - len(excluded) if universe else None
        def cover(valid):
            return {"valid": valid, "collected": len(rows), "expected": expected,
                    "missing": (expected if expected is not None else len(rows)) - valid}
        changes = [r for r in rows if finite(r.get("change_pct"))]
        amounts = [r for r in rows if finite(r.get("amount")) and r["amount"] >= 0]
        up = sorted((r for r in changes if r["change_pct"] > 0), key=lambda r: (-r["change_pct"], r["code"]))[:5]
        down = sorted((r for r in changes if r["change_pct"] < 0), key=lambda r: (r["change_pct"], r["code"]))[:5]
        result["market"] = {
            "scope": "已采集样本", "universe_complete": bool(run.get("universe_complete")),
            "directory_total": len(universe) if universe else None,
            "status_counts": status_counts(items, states, {row["code"] for row in rows}) if universe else None,
            "security_status": {key: evidence.get(key) for key in ("date", "source", "checked_at", "warning", "cached", "last_attempt_at")},
            "coverage": cover(len(rows)),
            "breadth": {"up": sum(r["change_pct"] > 0 for r in changes),
                        "flat": sum(r["change_pct"] == 0 for r in changes),
                        "down": sum(r["change_pct"] < 0 for r in changes), "coverage": cover(len(changes))},
            "turnover": {"amount": sum(r["amount"] for r in amounts) if amounts else None, "coverage": cover(len(amounts))},
            "gainers": up, "losers": down,
        }
        if run:
            result["collection"] = {key: run.get(key) for key in
                ("date", "status", "total", "succeeded", "failed", "pending", "error", "warning", "indices")}
        return result
