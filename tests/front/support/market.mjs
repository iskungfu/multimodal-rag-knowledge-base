// Synthetic API data shared by behavioral tests and offline screenshots.
export const selectedDay = '2026-11-26';
const quote = {date: '2026-11-27', close: 3200, change_pct: 1, source: 'test-fixture'};
const coverage = {valid: 0, collected: 0, expected: 0, missing: 0};
export const overview = {
    date: '2026-11-27', latest_allowed_date: '2026-11-27',
    dates: ['2026-11-27', selectedDay],
    indices: [
        {symbol: 'sh000001', name: '上证指数', latest: quote,
            history: [{...quote, date: selectedDay, close: 3100}, quote]},
        {symbol: 'sz399001', name: '深证成指', latest: null, history: []},
        {symbol: 'sz399006', name: '创业板指', latest: null, history: []},
        {symbol: 'sh000300', name: '沪深300', latest: null, history: []},
    ],
    market: {
        coverage, breadth: {up: 0, flat: 0, down: 0, coverage},
        turnover: {amount: null, coverage}, gainers: [], losers: [],
    },
};
