from datetime import date, timedelta
from unittest.mock import Mock

import pytest

from knowledge.market.collection import CollectionStopped
from knowledge.market.overview import MarketOverview
from knowledge.market.security_status import BaoStockSecurityStatus

from knowledge.test.market.test_collection import DAY, NOW, item, quote, run, service_fixture


def evidence(items, states):
    return {"date": str(DAY), "source": "baostock", "checked_at": NOW,
            "warning": "", "items": [
                {**entry, "date": str(DAY), "status": state, "source": "baostock",
                 "checked_at": NOW, "reason": "已核实来源状态"}
                for entry, state in zip(items, states)]}


def test_verified_nontrading_is_separate_from_missing_and_unknown_is_retried():
    items = [item(), item("000003", "PT金田A"), item("600381", "*ST春天"), item("920305", "未知证券")]
    service, db, _, batch = service_fixture(items)
    service.security_status = Mock()
    service.security_status.fetch.return_value = evidence(items, ["trading", "delisted", "suspended", "unknown"])
    batch.fetch.return_value = ([quote()], {"920305": "没有快照"})
    result = run(service)
    assert result["failed"] == 1  # 不能把退市和停牌统计为采集失败。
    assert result["status_counts"] == {"collected": 1, "delisted": 1, "suspended": 1,
                                       "not_listed": 0, "unavailable": 0, "unknown": 1, "pending": 0}
    assert result["total"] == 4 and result["expected"] == 2
    assert batch.fetch_history.call_args.args[0] == [items[-1]]
    assert db.quotes.count_documents({}) == 1
    assert result["failures"][0]["code"] == "920305"


def basic(entry, **changes):
    symbol = entry['symbol']
    return {"code": symbol[:2] + "." + symbol[2:], "code_name": entry['name'],
            "type": "1", "ipoDate": "1991-01-01", "outDate": "", "status": "1", **changes}


def fetch_status(items, basics, daily, day=DAY):
    gateway = Mock()
    gateway.request.side_effect = [{"date": str(day), "rows": basics}, {"date": str(day), "rows": daily}]
    return BaoStockSecurityStatus(gateway).fetch(items, day, NOW)


def test_dates_determine_historical_listing_status_not_current_flag():
    entries = [item(), item("000003", "退市证券"), item("600381", "未上市证券")]
    result = fetch_status(entries, [basic(entries[0], status="0", outDate="2026-12-01"),
                                   basic(entries[1], outDate=str(DAY), status="0"),
                                   basic(entries[2], ipoDate="2026-12-01")],
                          [{"code": "sz.000001", "code_name": entries[0]['name'], "tradeStatus": "1"}])
    assert [r["status"] for r in result["items"]] == ["trading", "delisted", "not_listed"]
    assert result["items"][1]["out_date"] == str(DAY)


@pytest.mark.parametrize('mutation', [
    {"code": "sh.000001"}, {"type": "2"}, {"code_name": "其他名称"},
    {"ipoDate": "invalid"}, {"outDate": "1990-01-01"}, {"ipoDate": None},
])
def test_bad_or_wrong_market_basic_identity_never_excludes(mutation):
    entry = item()
    result = fetch_status([entry], [basic(entry, outDate="2025-01-01") | mutation],
                          [{"code": "sz.000001", "code_name": entry['name'], "tradeStatus": "0"}])
    assert result["items"][0]["status"] == "unknown"


@pytest.mark.parametrize('daily', [
    [{"code": "sh.000001", "code_name": "平安银行", "tradeStatus": "0"}],
    [{"code": "sz.000001", "code_name": "其他证券", "tradeStatus": "0"}],
    [{"code": "sz.000001", "code_name": "平安银行", "tradeStatus": "2"}],
    [{"code": "sz.000001", "code_name": "平安银行", "tradeStatus": "0"}] * 2,
    [],
])
def test_absence_ambiguity_or_wrong_daily_identity_remains_unknown(daily):
    assert fetch_status([item()], [basic(item())], daily)["items"][0]["status"] == "unknown"


def test_partial_endpoint_failure_retains_successful_basic_evidence():
    entry = item("000003", "退市证券")
    gateway = Mock()
    gateway.request.side_effect = [{"date": str(DAY), "rows": [basic(entry, outDate="2002-06-14")]}, RuntimeError('private-token')]
    result = BaoStockSecurityStatus(gateway).fetch([entry], DAY, NOW)
    assert result['items'][0]['status'] == 'delisted'
    assert result['warning'] and 'private' not in str(result)


def test_day_mismatch_cannot_prove_suspension_and_checkpoint_can_abort():
    gateway = Mock()
    gateway.request.side_effect = [{"date": str(DAY), "rows": [basic(item())]},
                                   {"date": "2026-11-26", "rows": [{"code": "sz.000001", "code_name": "平安银行", "tradeStatus": "0"}]}]
    assert BaoStockSecurityStatus(gateway).fetch([item()], DAY, NOW)['items'][0]['status'] == 'unknown'
    with pytest.raises(CollectionStopped):
        BaoStockSecurityStatus(gateway).fetch([item()], DAY, NOW, Mock(side_effect=CollectionStopped()))


def test_source_failure_keeps_unknowns_in_denominator_and_uses_fallback():
    entries = [item(), item("600519", "贵州茅台")]
    service, db, _, batch = service_fixture(entries)
    service.security_status = Mock()
    service.security_status.fetch.side_effect = RuntimeError('private-token')
    result = run(service)
    assert result['expected'] == result['total'] == 2
    assert result['failed'] == result['status_counts']['unknown'] == 1
    assert batch.fetch_history.call_count == 1 and 'private' not in str(result)


def test_verified_trading_with_missing_quote_is_unavailable_not_unknown():
    service, _, _, batch = service_fixture()
    service.security_status = Mock()
    service.security_status.fetch.return_value = evidence([item()], ['trading'])
    batch.fetch.return_value = ([], {})
    result = run(service)
    assert result['status_counts']['unavailable'] == 1 and result['status_counts']['unknown'] == 0
    assert result['failures'][0]['code'] == '000001'


def test_suspended_saved_quote_is_preserved_but_not_flat_or_turnover_sample():
    entries = [item(), item("600381", "停牌证券")]
    service, db, _, _ = service_fixture(entries)
    service.security_status = Mock()
    service.security_status.fetch.return_value = evidence(entries, ['trading', 'suspended'])
    service.quotes.save_missing([quote(), quote('600381', '停牌证券').model_copy(update={'volume': 0, 'amount': 0, 'change_pct': 0})])
    result = run(service)
    market = MarketOverview(db.quotes, db.indices, db.runs, now=lambda: NOW).read(DAY)['market']
    assert result['status'] == 'completed' and result['succeeded'] == 1 and result['failed'] == 0
    assert market['directory_total'] == 2 and market['coverage']['expected'] == 1
    assert market['breadth']['flat'] == 0 and market['coverage']['collected'] == 1
    assert market['status_counts']['suspended'] == 1
    assert db.quotes.count_documents({}) == 2


def test_recovery_does_not_turn_verified_exclusions_into_failures():
    entries = [item(), item('000003', '退市证券')]
    service, db, _, _ = service_fixture(entries)
    token = service.repository.claim(DAY, NOW)
    service.repository.save_progress(DAY, token, NOW, universe=entries, security_status=evidence(entries, ['unknown', 'delisted']))
    record = service.repository.get(DAY, NOW + timedelta(seconds=181))
    assert record['status'] == 'failed' and record['failed'] == 1
    assert record['status_counts']['delisted'] == 1 and record['status_counts']['unknown'] == 1


def test_previous_day_status_is_not_reused_for_selected_day():
    service, db, _, _ = service_fixture()
    saved = evidence([item()], ['suspended'])
    saved['date'] = '2026-11-26'
    service.quotes.save_missing([quote()])
    db.runs.insert_one({'date': str(DAY), 'universe': [item()], 'security_status': saved})
    market = MarketOverview(db.quotes, db.indices, db.runs, now=lambda: NOW).read(DAY)['market']
    assert market['coverage']['collected'] == 1 and market['status_counts']['suspended'] == 0


def test_failed_refresh_preserves_same_day_evidence_with_original_check_time():
    entries = [item(), item('000003', '退市证券')]
    service, db, _, batch = service_fixture(entries)
    previous = evidence(entries, ['trading', 'delisted'])
    db.runs.insert_one({'_id': str(DAY), 'date': str(DAY), 'token': 'previous', 'status': 'partial', 'security_status': previous})
    service.security_status = Mock()
    service.security_status.fetch.side_effect = RuntimeError('private-token')
    result = run(service)
    assert result['status_counts']['delisted'] == 1 and result['failed'] == 0
    assert result['security_status']['checked_at'] == NOW
    assert result['security_status']['cached'] and result['security_status']['warning']
    batch.fetch_history.assert_not_called()


@pytest.mark.parametrize('field', ['basic', 'daily'])
def test_duplicate_status_evidence_cannot_be_treated_as_absence(field):
    entry = item()
    basics = [basic(entry, outDate='2020-01-01')]
    daily = [{'code': 'sz.000001', 'code_name': entry['name'], 'tradeStatus': '1'}]
    if field == 'basic':
        basics *= 2
    else:
        daily *= 2
    assert fetch_status([entry], basics, daily)['items'][0]['status'] == 'unknown'


def test_latest_date_with_only_suspended_records_is_not_valid_close():
    service, db, _, _ = service_fixture()
    previous = DAY - timedelta(days=1)
    service.quotes.save_missing([quote(day=previous), quote().model_copy(update={'volume': 0, 'amount': 0, 'change_pct': 0})])
    db.runs.insert_one({'date': str(DAY), 'universe': [item()], 'security_status': evidence([item()], ['suspended'])})
    assert MarketOverview(db.quotes, db.indices, db.runs, now=lambda: NOW).read()['date'] == str(previous)


def test_partial_status_source_failure_preserves_suspension_without_counting_flat():
    entry = item()
    prior = fetch_status([entry], [basic(entry)], [{'code': 'sz.000001', 'code_name': entry['name'], 'tradeStatus': '0'}])
    service, db, _, batch = service_fixture()
    service.quotes.save_missing([quote().model_copy(update={'volume': 0, 'amount': 0, 'change_pct': 0})])
    db.runs.insert_one({'_id': str(DAY), 'date': str(DAY), 'status': 'partial', 'token': 'old', 'security_status': prior})
    gateway = Mock()
    gateway.request.side_effect = [{'date': str(DAY), 'rows': [basic(entry)]}, RuntimeError('private')]
    service.security_status = BaoStockSecurityStatus(gateway)
    result = run(service)
    market = MarketOverview(db.quotes, db.indices, db.runs, now=lambda: NOW).read(DAY)['market']
    assert result['status_counts']['suspended'] == 1 and result['succeeded'] == result['failed'] == 0
    assert result['security_status']['cached'] and result['security_status']['checked_at'] == NOW
    assert market['breadth']['flat'] == 0
    batch.fetch.assert_not_called()


def test_interruption_during_status_refresh_preserves_previous_counts_and_evidence():
    service, db, _, _ = service_fixture()
    prior = evidence([item()], ['suspended'])
    db.runs.insert_one({'_id': str(DAY), 'date': str(DAY), 'status': 'partial', 'token': 'old', 'security_status': prior})
    service.security_status = Mock()
    service.security_status.fetch.side_effect = CollectionStopped('采集已停止')
    result = run(service)
    assert result['status'] == 'failed' and result['expected'] == result['failed'] == 0
    assert result['status_counts']['suspended'] == 1
    assert result['security_status']['items'][0]['status'] == 'suspended'


def test_new_conflicting_identity_does_not_reuse_old_suspension_on_partial_failure():
    entry = item()
    prior = fetch_status([entry], [basic(entry)], [{'code': 'sz.000001', 'code_name': entry['name'], 'tradeStatus': '0'}])
    gateway = Mock()
    gateway.request.side_effect = [{'date': str(DAY), 'rows': [basic(entry, code_name='不同证券')]}, RuntimeError('private')]
    result = BaoStockSecurityStatus(gateway).fetch([entry], DAY, NOW, previous=prior)
    assert result['items'][0]['status'] == 'unknown'


def test_interruption_as_directory_returns_keeps_status_snapshot_consistent():
    service, db, universe, _ = service_fixture()
    prior = evidence([item()], ['suspended'])
    db.runs.insert_one({'_id': str(DAY), 'date': str(DAY), 'status': 'partial', 'token': 'old', 'security_status': prior, 'expected': 0})
    def fetch(*args):
        service.stop.set()
        return {'items': [item()], 'source': 'eastmoney', 'complete': True}
    universe.fetch.side_effect = fetch
    result = run(service)
    assert result['status'] == 'failed' and result['expected'] == result['failed'] == 0
    assert result['status_counts']['suspended'] == 1
