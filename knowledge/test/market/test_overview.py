from datetime import date, datetime, timedelta
from unittest.mock import Mock

import mongomock
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from knowledge.api.overview_api import get_overview, router
from knowledge.market.models import SHANGHAI, MarketUnavailable
from knowledge.market.overview import MarketOverview
from knowledge.summary.indices import INDICES, OVERVIEW_INDICES, EastmoneyIndexAdapter, IndexQuote, IndexRepository, IndexService
from knowledge.test.market.test_collection import service_fixture, run

DAY = date(2026, 11, 27)
NOW = datetime(2026, 11, 29, 12, tzinfo=SHANGHAI)


def stock(code='000001', day=DAY, **changes):
    return dict(code=code, name='证券' + code, date=day.isoformat(), close=12, open=11, high=13, low=10,
                source='verified', updated_at=NOW, volume=100, amount=1200, change_pct=2, **changes)


def index(symbol='sh000001', day=DAY):
    return IndexQuote(symbol=symbol, name=OVERVIEW_INDICES[symbol][1], date=day, close=3000,
                      change_pct=1, volume=100, amount=10000, source='verified', updated_at=NOW, raw={})


@pytest.fixture
def env():
    db = mongomock.MongoClient(tz_aware=True).overview_test
    service = MarketOverview(db.stocks, db.indices, db.runs, now=lambda: NOW)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_overview] = lambda: service
    return db, service, TestClient(app)


def test_empty_get_is_read_only_and_contains_four_missing_indices(env):
    db, service, client = env
    result = client.get('/market/overview').json()
    assert result['date'] is None and result['market'] is None
    assert len(result['indices']) == 4
    assert all(i['latest'] is None and i['history'] == [] for i in result['indices'])
    assert db.list_collection_names() == []


def test_default_uses_latest_valid_actual_close_and_never_mixes_index_dates(env):
    db, service, client = env
    db.stocks.insert_one(stock())
    db.stocks.insert_one({**stock(day=date(2026, 11, 28)), 'close': 0})
    db.stocks.insert_one(stock(day=date(2026, 11, 30)))
    repo = IndexRepository(db.indices)
    repo.save([index(day=DAY - timedelta(days=1)), index('sz399006')])
    result = client.get('/market/overview').json()
    assert result['date'] == str(DAY)
    assert result['indices'][0]['latest'] is None
    assert result['indices'][0]['history'][0]['date'] == '2026-11-26'
    assert result['indices'][2]['latest']['date'] == str(DAY)
    assert result['market']['coverage']['collected'] == 1
    assert 'raw' not in str(result) and '_id' not in str(result)


def test_breadth_and_turnover_have_independent_denominators_and_no_null_zero(env):
    db, service, _ = env
    rows = [stock('000001'), {**stock('000002'), 'change_pct': None, 'amount': 0},
            {**stock('000003'), 'change_pct': -2, 'amount': None},
            {**stock('600001'), 'change_pct': 0}, {**stock('600002'), 'change_pct': float('nan')}]
    db.stocks.insert_many(rows)
    db.runs.insert_one({'date': str(DAY), 'universe_complete': False, 'universe': [
        {'code': row['code'], 'name': row['name']} for row in rows] + [{'code': '600003', 'name': '缺失证券'}]})
    market = service.read()['market']
    assert market['coverage'] == {'valid': 4, 'collected': 4, 'expected': 6, 'missing': 2}
    assert market['breadth']['up'] == market['breadth']['down'] == market['breadth']['flat'] == 1
    assert market['breadth']['coverage']['valid'] == 3
    assert market['turnover']['amount'] == 2400
    assert market['turnover']['coverage']['valid'] == 3
    assert market['gainers'][0]['code'] == '000001'
    assert market['losers'][0]['code'] == '000003'
    assert market['scope'] == '已采集样本' and not market['universe_complete']


def test_unknown_universe_remains_unknown_and_missing_amount_stays_null(env):
    db, service, _ = env
    db.stocks.insert_one({**stock(), 'change_pct': None, 'amount': None})
    market = service.read()['market']
    assert market['coverage']['expected'] is None
    assert market['turnover']['amount'] is None
    assert market['breadth']['coverage']['valid'] == 0
    assert market['gainers'] == market['losers'] == []


def test_wrong_catalog_identity_does_not_enter_rankings(env):
    db, service, _ = env
    db.stocks.insert_one(stock())
    db.runs.insert_one({'date': str(DAY), 'universe': [{'code': '000001', 'name': '其他证券'}]})
    assert service.read()['date'] is None
    assert service.read(DAY)['market']['coverage']['valid'] == 0


def test_history_ranges_filter_dates_and_validate_user_input(env):
    db, service, client = env
    IndexRepository(db.indices).save([index(day=DAY - timedelta(days=90)), index()])
    assert len(service.read(months=1)['indices'][0]['history']) == 1
    assert len(service.read(months=3)['indices'][0]['history']) == 2
    for query in ('months=2', 'day=2026-11-30', 'day=2020-01-01', 'day=invalid'):
        assert client.get('/market/overview?' + query).status_code == 422
    selected = service.read(DAY - timedelta(days=1))
    assert selected['date'] == '2026-11-26' and selected['indices'][0]['latest'] is None


def test_read_failure_is_a_fixed_public_error(env):
    _, service, client = env
    service.read = Mock(side_effect=RuntimeError('private connection string'))
    response = client.get('/market/overview')
    assert response.status_code == 503 and 'private' not in response.text


def test_four_indices_are_collected_without_expanding_summary_risk_scope():
    service, db, _, _ = service_fixture()
    service.indices = Mock()
    def fetch(symbol, *args):
        if symbol == 'sz399006':
            raise MarketUnavailable('not available')
        return [index(symbol).model_dump()], []
    service.indices.fetch.side_effect = fetch
    result = run(service)
    assert len(result['indices']) == 4 and result['status'] == 'completed'
    assert result['indices'][2]['status'] == 'unavailable'
    assert set(INDICES) == {'sh000001', 'sz399001'}
    assert service.indices.fetch.call_args_list[0].args[1] == DAY - timedelta(days=366)


def test_index_identity_checked_before_persisting_new_symbols():
    repository, adapter = Mock(), Mock()
    adapter.fetch_daily.return_value = [index('sh000001')]
    repository.read.return_value = []
    service = IndexService(repository, [adapter])
    with pytest.raises(MarketUnavailable):
        service.fetch('sz399006', DAY, DAY, NOW)
    repository.save.assert_not_called()


@pytest.mark.parametrize('symbol', list(OVERVIEW_INDICES))
def test_all_four_index_adapters_send_correct_market_identity(symbol):
    import json
    secid, name = OVERVIEW_INDICES[symbol]
    http = Mock()
    http.get.return_value = json.dumps({'rc': 0, 'data': {
        'code': symbol[2:], 'market': int(secid[0]), 'name': name,
        'klines': ['2026-11-27,2990,3000,3010,2980,100,300000,1,0.33,10,0'],
    }}).encode()
    result = EastmoneyIndexAdapter(http).fetch_daily(symbol, DAY, DAY, NOW)
    assert result[0].symbol == symbol and result[0].name == name
    assert http.get.call_args.args[1]['secid'] == secid


def test_index_storage_failure_does_not_block_stock_collection_or_leak_error():
    service, _, _, _ = service_fixture()
    service.indices = Mock()
    service.indices.fetch.side_effect = RuntimeError('private connection data')
    result = run(service)
    assert result['status'] == 'completed' and result['succeeded'] == 1
    assert len(result['indices']) == 4
    assert 'private' not in str(result)
