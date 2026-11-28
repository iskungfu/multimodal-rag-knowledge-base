"""按目标日核验证券状态；未知状态不能用于缩小行情覆盖分母。"""

from collections import Counter
from datetime import date

from knowledge.market.baostock_source import get_baostock_gateway
from knowledge.market.models import market_symbol, security_name

NON_TRADING = frozenset({"delisted", "not_listed", "suspended"})
STATUS_LABELS = {"delisted": "目标日已退市", "not_listed": "目标日尚未上市",
                 "suspended": "目标日停牌", "trading": "目标日正常交易", "unknown": "状态未核实"}


def status_by_code(evidence, items, day):
    """只接受本日、本目录身份的证据；旧记录/重复身份降级为未知。"""
    if not evidence or evidence.get("date") != day.isoformat() or evidence.get("source") != "baostock":
        return {}
    names = {item["code"]: item["name"] for item in items}
    records = evidence.get("items", [])
    counts = Counter(row.get("code") for row in records)
    result = {}
    for row in records:
        code = row.get("code")
        if code not in names or counts[code] != 1:
            continue
        if (row.get("date") == day.isoformat() and row.get("source") == "baostock"
                and row.get("symbol") == market_symbol(code) and row.get("name") == names[code]
                and row.get("status") in STATUS_LABELS and row.get("checked_at")):
            result[code] = row["status"]
    return result


def status_counts(items, states, collected, pending=()):
    counts = dict.fromkeys(("collected", "delisted", "suspended", "not_listed", "unavailable", "unknown", "pending"), 0)
    for item in items:
        code = item["code"]
        state = states.get(code, "unknown")
        if state in NON_TRADING:
            category = state
        elif code in collected:
            category = "collected"
        elif code in pending:
            category = "pending"
        else:
            category = "unavailable" if state == "trading" else "unknown"
        counts[category] += 1
    return counts


def unique_rows(rows):
    if not isinstance(rows, list):
        return {}
    counts = Counter(row.get("code") for row in rows if isinstance(row, dict))
    return {row["code"]: row if counts[row["code"]] == 1 else {"_ambiguous": True}
            for row in rows if isinstance(row, dict) and row.get("code")}


class BaoStockSecurityStatus:
    def __init__(self, gateway=None):
        self.gateway = gateway or get_baostock_gateway()

    def fetch(self, items, day, now, checkpoint=lambda: None, *, previous=None):
        responses, warnings, unavailable = {}, [], set()
        for action in ("security_basic", "security_day"):
            checkpoint()
            try:
                payload = self.gateway.request(action, day, day)
                if payload.get("date") != day.isoformat() or not isinstance(payload.get("rows"), list) or not payload["rows"]:
                    raise ValueError("状态响应无效")
                responses[action] = unique_rows(payload["rows"])
            except Exception:
                responses[action] = {}
                unavailable.add(action)
                warnings.append("证券基本资料暂不可用" if action == "security_basic" else "目标日交易状态暂不可用")
            checkpoint()
        prior_states = status_by_code(previous, items, day)
        prior_rows = {row['code']: row for row in (previous or {}).get('items', []) if row.get('code') in prior_states}
        records, cached = [], False
        for item in items:
            symbol = market_symbol(item["code"])
            qualified = symbol[:2] + "." + symbol[2:]
            basic = responses["security_basic"].get(qualified)
            daily = responses["security_day"].get(qualified)
            prior = prior_rows.get(item['code'], {})
            old = prior.get('evidence', {})
            retained = False
            if 'security_basic' in unavailable and old.get('basic'):
                basic, retained = old['basic'], True
            if 'security_day' in unavailable and old.get('daily'):
                daily, retained = old['daily'], True
            state, dates = self.classify(item, day, basic, daily)
            cached = cached or retained
            records.append({"code": item["code"], "name": item["name"], "symbol": symbol,
                            "date": day.isoformat(), "status": state, "reason": STATUS_LABELS[state],
                            "source": "baostock", "checked_at": prior['checked_at'] if retained else now,
                            "cached": retained, **dates,
                            "evidence": {
                                "basic": {key: basic.get(key) for key in ("code", "code_name", "type", "status", "ipoDate", "outDate")} if basic else None,
                                "daily": {key: daily.get(key) for key in ("code", "code_name", "tradeStatus")} if daily else None,
                            }})
        if cached:
            warnings.append('部分状态沿用同日原证据，核对时间保持原值')
        return {"date": day.isoformat(), "source": "baostock",
                "checked_at": min((row['checked_at'] for row in records), key=str) if records else now,
                "cached": cached, "last_attempt_at": now,
                "items": records, "warning": "；".join(warnings), "available": any(responses.values())}

    @staticmethod
    def classify(item, day, basic, daily):
        # 北交所支持未核实；不能从来源缺席或当前 status 推断历史状态。
        if (market_symbol(item["code"]).startswith("bj") or not basic or basic.get("type") != "1"
                or basic.get("_ambiguous") or (daily and daily.get("_ambiguous"))):
            return "unknown", {}
        symbol = market_symbol(item['code'])
        qualified = symbol[:2] + '.' + symbol[2:]
        if basic.get('code') != qualified or (daily and daily.get('code') != qualified):
            return 'unknown', {}
        try:
            if security_name(basic["code_name"]) != security_name(item["name"]):
                return "unknown", {}
            ipo = date.fromisoformat(basic["ipoDate"])
            out = date.fromisoformat(basic["outDate"]) if basic.get("outDate") else None
            if out and out < ipo:
                return "unknown", {}
            dates = {"ipo_date": str(ipo), "out_date": str(out) if out else None}
            if ipo > day:
                return ("unknown", {}) if daily else ("not_listed", dates)
            if out and out <= day:
                return ("unknown", {}) if daily else ("delisted", dates)
            if (daily and security_name(daily["code_name"]) == security_name(basic["code_name"])
                    and daily.get("tradeStatus") in {"0", "1"}):
                return ("suspended" if daily["tradeStatus"] == "0" else "trading"), dates
            return "unknown", dates
        except (KeyError, TypeError, ValueError):
            return "unknown", {}
