import {fileURLToPath} from 'node:url';
import {resolve, sep} from 'node:path';
import {test, expect} from '@playwright/test';

const origin = 'http://overview.test';
const front = fileURLToPath(new URL('../../knowledge/front/', import.meta.url));
const selectedDay = '2026-11-26';
// Synthetic API response: no market source, model or business database is used.
const quote = {date: '2026-11-27', close: 3200, change_pct: 1, source: 'test-fixture'};
const coverage = {valid: 0, collected: 0, expected: 0, missing: 0};
const overview = {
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

test('切换行情日期期间改变屏宽，请求失败后不显示旧日期图表', async ({page, context}) => {
    const unexpectedRequests = [], pageErrors = [];
    page.on('pageerror', error => pageErrors.push(error.message));
    // Serve the real page/modules at the HTTP boundary; all other traffic is blocked.
    await context.route('**/*', async route => {
        const url = new URL(route.request().url());
        if (url.origin === origin && route.request().method() === 'GET') {
            if (url.pathname.startsWith('/front/')) {
                const asset = resolve(front, decodeURIComponent(url.pathname.slice('/front/'.length)));
                if (asset.startsWith(resolve(front) + sep)) return route.fulfill({path: asset});
            }
            if (url.pathname === '/watchlist') return route.fulfill({json: {items: []}});
            if (url.pathname === '/daily-summaries/latest') return route.fulfill({json: {latest_success: null}});
        }
        unexpectedRequests.push(`${route.request().method()} ${url.origin}${url.pathname}`);
        await route.abort('blockedbyclient');
    });

    let receivePending;
    const pending = new Promise(resolveRequest => { receivePending = resolveRequest; });
    await page.route(`${origin}/market/overview?*`, async route => {
        const day = new URL(route.request().url()).searchParams.get('day');
        if (day === null) return route.fulfill({json: overview});
        if (day === selectedDay) {
            receivePending(route);
            return; // The test releases this request only after the viewport changes.
        }
        unexpectedRequests.push(`unexpected overview day: ${day}`);
        await route.abort();
    });

    await page.goto(`${origin}/front/overview.html`);
    const date = page.getByLabel('行情日期');
    const market = page.locator('#overviewMarket');
    const status = page.locator('#overviewStatus');
    await expect(date).toHaveValue('2026-11-27');
    await expect(market.getByRole('img', {name: /上证指数，2026-11-26至2026-11-27/})).toBeVisible();
    await expect(status).toContainText('实际行情日期：2026-11-27');

    await date.fill(selectedDay);
    await date.press('Tab');
    const failedRequest = await pending;
    await expect(status).toContainText('正在读取收盘行情');
    await resize(page, 375);
    await expect.soft(market).toBeEmpty();

    await failedRequest.fulfill({status: 503, json: {detail: '测试行情暂不可用'}});
    await expect(status).toHaveText('测试行情暂不可用。可点击刷新重试。');
    await expect(date).toHaveValue(selectedDay);
    await expect(market).toBeEmpty();
    await resize(page, 1440);
    await expect(market).toBeEmpty();
    await expect(status).not.toContainText('2026-11-27');
    expect(pageErrors).toEqual([]);
    expect(unexpectedRequests).toEqual([]);
});

async function resize(page, width) {
    await page.setViewportSize({width, height: 1000});
    // Let native media-query change handlers and rendering complete before asserting absence.
    await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
}

test('展开的数据来源说明在指数选择和手机重绘后仍可阅读', async ({page, context}) => {
    const unexpected = [];
    await context.route('**/*', async route => {
        const url = new URL(route.request().url());
        if (url.origin === origin && route.request().method() === 'GET') {
            if (url.pathname.startsWith('/front/')) {
                const asset = resolve(front, decodeURIComponent(url.pathname.slice(7)));
                if (asset.startsWith(resolve(front) + sep)) return route.fulfill({path: asset});
            }
            if (url.pathname === '/market/overview') return route.fulfill({json: {
                ...overview, market: {...overview.market, directory_total: 1,
                    status_counts: {collected: 0, suspended: 0, delisted: 0, not_listed: 0, unavailable: 0, unknown: 1}},
            }});
            if (url.pathname === '/watchlist') return route.fulfill({json: {items: []}});
            if (url.pathname === '/daily-summaries/latest') return route.fulfill({json: {latest_success: null}});
        }
        unexpected.push(route.request().url());
        await route.abort('blockedbyclient');
    });
    await page.goto(`${origin}/front/overview.html`);
    await page.locator('.overview-evidence summary').click();
    await expect(page.locator('.evidence-body')).toBeVisible();
    await page.getByRole('button', {name: /深证成指/}).click();
    await expect(page.locator('.evidence-body')).toBeVisible();
    await resize(page, 375);
    await expect(page.locator('.evidence-body')).toBeVisible();
    await expect(page.locator('.evidence-body')).toContainText('状态未知且缺行情 1');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    expect(unexpected).toEqual([]);
});
