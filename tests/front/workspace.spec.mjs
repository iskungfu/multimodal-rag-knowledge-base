import {fileURLToPath} from 'node:url';
import {resolve, sep} from 'node:path';
import {test, expect} from '@playwright/test';

const origin = 'http://workspace.test';
const front = fileURLToPath(new URL('../../knowledge/front/', import.meta.url));
const routes = [
    ['overview', '投资总览'], ['summaries', '每日摘要'], ['chat', '智能问答'],
    ['import', '策略与知识'], ['review', '交易复盘'], ['settings', '设置'],
];
const profile = {risk_preference: 'unspecified', horizon: 'unspecified', preferred_sectors: [], notes: ''};
const settings = {revision: 1, profile, modes: [], active_mode_id: null};
const latest = {today: '2026-11-29', current: null, latest_success: null};

// Real HTML and modules, synthetic HTTP responses. Undeclared traffic never reaches a service.
async function fixture(page, context, allowedOrigins = [origin]) {
    const unexpected = [], errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await context.route('**/*', async route => {
        const request = route.request(), url = new URL(request.url());
        if (allowedOrigins.includes(url.origin) && request.method() === 'GET') {
            if (url.pathname.startsWith('/front/')) {
                const asset = resolve(front, decodeURIComponent(url.pathname.slice(7)));
                if (asset.startsWith(resolve(front) + sep)) return route.fulfill({path: asset});
            }
            if (['/reviews', '/watchlist', '/daily-summaries', '/strategies', '/investor-settings/documents'].includes(url.pathname)
                || url.pathname.startsWith('/history/')) return route.fulfill({json: {items: []}});
            if (url.pathname === '/investor-settings') return route.fulfill({json: settings});
            if (url.pathname === '/daily-summaries/latest') return route.fulfill({json: latest});
            if (url.pathname.startsWith('/market/collection/')) return route.fulfill({json: {record: null}});
            if (url.pathname === '/market/overview') return route.fulfill({status: 503, json: {detail: '测试行情暂不可用'}});
            if (url.pathname === '/hello') return route.fulfill({json: {message: 'ok'}});
        }
        unexpected.push(`${request.method()} ${url.origin}${url.pathname}`);
        await route.abort('blockedbyclient');
    });
    return () => { expect(errors).toEqual([]); expect(unexpected).toEqual([]); };
}

test('六页导航、手机焦点、主题持久化与跨屏布局保持可用', async ({page, context}) => {
    const verify = await fixture(page, context);
    for (const [file, label] of routes) {
        await page.goto(`${origin}/front/${file}.html`);
        const navigation = page.locator('.workspace-sidebar').getByRole('navigation');
        await expect(navigation.getByRole('link', {name: label, exact: true})).toHaveAttribute('aria-current', 'page');
        await expect(navigation.getByRole('link')).toHaveCount(6);
        for (const width of [1440, 1024, 768, 375]) {
            await page.setViewportSize({width, height: 900});
            expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
        }
        const menu = page.getByRole('button', {name: '打开导航'});
        await menu.click();
        const drawer = page.getByRole('dialog', {name: '工作台导航'});
        await expect(drawer).toBeVisible();
        await expect(drawer.getByRole('link', {name: label, exact: true})).toHaveAttribute('aria-current', 'page');
        // Native dialogs may move focus to browser chrome (activeElement is body),
        // but no background page control can receive keyboard focus.
        for (const key of ['Shift+Tab', 'Tab', ...Array(10).fill('Tab')]) {
            await page.keyboard.press(key);
            expect(await drawer.evaluate(element => document.activeElement === document.body
                || element.contains(document.activeElement))).toBe(true);
        }
        await page.keyboard.press('Escape');
        await expect(drawer).not.toBeVisible();
        await expect(menu).toBeFocused();
        await page.setViewportSize({width: 1440, height: 1000});
    }
    await page.getByRole('button', {name: '切换为深色主题'}).click();
    await page.getByRole('navigation').getByRole('link', {name: '每日摘要', exact: true}).click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await expect(page.locator('#summaryDate')).toHaveValue(latest.today);
    await page.getByRole('button', {name: '切换为浅色主题'}).click();
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
    verify();
});

test('本机预览在查询与导入服务间导航时保留查询端口', async ({page, context}) => {
    const queryOrigin = 'http://127.0.0.1:8002', importOrigin = 'http://127.0.0.1:8000';
    const verify = await fixture(page, context, [queryOrigin, importOrigin]);
    await page.goto(`${queryOrigin}/front/review.html`);
    const importLink = page.getByRole('navigation').getByRole('link', {name: '策略与知识'});
    await importLink.click();
    await expect(page).toHaveURL(`${importOrigin}/front/import.html?queryPort=8002`);
    await expect(page.locator('#connText')).toHaveText('服务正常');
    await page.getByRole('navigation').getByRole('link', {name: '智能问答'}).click();
    await expect(page).toHaveURL(`${queryOrigin}/front/chat.html?queryPort=8002`);
    verify();
});

test('复盘保存失败保留输入，重试后显示原文和状态', async ({page, context}) => {
    const verify = await fixture(page, context);
    const text = '测试复盘：今天只记录计划，没有实际成交。';
    const bodies = [];
    await page.route(`${origin}/reviews`, async route => {
        bodies.push(route.request().postDataJSON());
        if (bodies.length === 1) return route.fulfill({status: 503, json: {detail: '测试保存失败'}});
        return route.fulfill({json: {id: 'fixture-review', revision: 1, created_at: '2026-11-29T10:00:00Z',
            original_text: text, extraction_status: 'failed', index_status: 'completed'}});
    });
    await page.goto(`${origin}/front/review.html`);
    await expect(page.locator('#reviewList')).toContainText('还没有复盘记录');
    await page.getByLabel('交易经过、原因、教训或交易计划').fill(text);
    await page.getByRole('button', {name: '保存复盘', exact: true}).click();
    await expect(page.locator('#reviewStatus')).toContainText('测试保存失败');
    await expect(page.locator('#reviewText')).toHaveValue(text);
    await page.getByRole('button', {name: '保存复盘', exact: true}).click();
    await expect(page.locator('#reviewList')).toContainText(text);
    await expect(page.locator('#reviewText')).toBeEmpty();
    expect(bodies[0].text).toBe(text);
    expect(bodies[1].request_id).toBe(bodies[0].request_id);
    verify();
});

test('折叠复盘输入区后，刷新和索引失败提示仍然可见', async ({page, context}) => {
    const verify = await fixture(page, context);
    const review = {id: 'fixture-review', revision: 1, created_at: '2026-11-29T10:00:00Z',
        original_text: '测试复盘：只记录计划，没有实际成交。',
        extraction_status: 'failed', index_status: 'failed', disclaimer: '接口测试记录'};
    let failRefresh = false;
    await page.route(`${origin}/reviews?limit=20`, route => failRefresh
        ? route.fulfill({status: 503, json: {detail: '测试读取失败'}})
        : route.fulfill({json: {items: [review]}}));
    await page.route(`${origin}/reviews/fixture-review/index`, route =>
        route.fulfill({status: 503, json: {detail: '测试索引失败'}}));
    await page.goto(`${origin}/front/review.html`);
    await expect(page.locator('#reviewList')).toContainText(review.original_text);
    await page.locator('#reviewPanel > summary').click();
    await expect(page.locator('#reviewText')).not.toBeVisible();
    failRefresh = true;
    await page.getByRole('button', {name: '刷新记录'}).click();
    await expect(page.locator('#reviewStatus')).toContainText('暂时无法读取复盘');
    await expect(page.locator('#reviewStatus')).toBeVisible();
    await page.getByRole('button', {name: '重试索引', exact: true}).click();
    await expect(page.locator('#reviewStatus')).toContainText('测试索引失败');
    await expect(page.locator('#reviewStatus')).toBeVisible();
    await expect(page.locator('#reviewList')).toContainText(review.original_text);
    await expect(page.getByRole('button', {name: '重试索引', exact: true})).toBeEnabled();
    verify();
});

test('设置表单保存原有字段，重新加载不覆盖未保存输入', async ({page, context}) => {
    const verify = await fixture(page, context);
    let saved;
    await page.route(`${origin}/investor-settings`, async route => {
        if (route.request().method() === 'GET') return route.fulfill({json: settings});
        saved = route.request().postDataJSON();
        return route.fulfill({json: {...saved, revision: 2}});
    });
    await page.goto(`${origin}/front/settings.html`);
    await expect(page.locator('#settingsFields')).toBeEnabled();
    await page.getByLabel('偏好板块').fill('消费、科技');
    await page.getByRole('button', {name: '重新加载已保存配置'}).click();
    await expect(page.locator('#settingsStatus')).toContainText('当前有未保存的输入');
    await expect(page.getByLabel('偏好板块')).toHaveValue('消费、科技');
    await page.getByRole('button', {name: '保存偏好并应用模式'}).click();
    await expect(page.locator('#settingsStatus')).toContainText('配置已保存');
    expect(saved).toEqual({...settings, profile: {...profile, preferred_sectors: ['消费', '科技']}});
    verify();
});

test('摘要页面关注表单与日期切换保留独立操作', async ({page, context}) => {
    const verify = await fixture(page, context);
    let added;
    await page.route(`${origin}/watchlist`, async route => {
        if (route.request().method() === 'GET') return route.fulfill({json: {items: []}});
        added = route.request().postDataJSON();
        return route.fulfill({json: {items: [{name: '测试证券', code: '000001'}]}});
    });
    await page.route(`${origin}/daily-summaries/2026-11-27`, route => route.fulfill({status: 404, json: {detail: '无记录'}}));
    await page.goto(`${origin}/front/summaries.html`);
    await expect(page.locator('#summaryDate')).toHaveValue(latest.today);
    await page.getByLabel('股票名称或代码').fill('000001');
    await page.getByRole('button', {name: '添加关注'}).click();
    await expect(page.locator('#watchList')).toContainText('测试证券');
    expect(added).toEqual({query: '000001'});
    await page.getByLabel('收盘日期').fill('2026-11-27');
    await page.getByLabel('收盘日期').press('Tab');
    await expect(page.locator('#summaryContent')).toContainText('2026-11-27 尚无摘要记录');
    verify();
});

test('策略正文仍通过导入队列呈现完成状态', async ({page, context}) => {
    const verify = await fixture(page, context);
    let payload;
    await page.route(`${origin}/strategies/text`, route => {
        payload = route.request().postDataJSON();
        return route.fulfill({json: {task_id: 'fixture-task'}});
    });
    await page.route(`${origin}/strategies/fixture-task`, route => route.fulfill({json: {status: 'completed'}}));
    await page.goto(`${origin}/front/import.html`);
    await page.getByLabel('标题', {exact: true}).fill('测试策略');
    await page.getByLabel('策略正文').fill('测试内容：先复盘，再作判断。');
    await page.getByRole('button', {name: '保存个人策略'}).click();
    await expect(page.locator('#taskList')).toContainText('已完成');
    await expect(page.locator('#queueCount')).toHaveText('1');
    expect(payload).toEqual({title: '测试策略', text: '测试内容：先复盘，再作判断。'});
    verify();
});

test('手机问答保留输入、发送和答案渲染', async ({page, context}) => {
    const verify = await fixture(page, context);
    let payload;
    await page.route(`${origin}/query`, route => {
        payload = route.request().postDataJSON();
        return route.fulfill({json: {answer: '这是接口测试回答，附带 **核对提醒**。'}});
    });
    await page.setViewportSize({width: 390, height: 844});
    await page.goto(`${origin}/front/chat.html`);
    await page.locator('.switch').click();
    await expect(page.getByRole('checkbox', {name: '流式输出'})).not.toBeChecked();
    await page.getByLabel('输入问题').fill('测试问题');
    await page.getByRole('button', {name: '发送问题'}).click();
    await expect(page.locator('#thread')).toContainText('核对提醒');
    await expect(page.locator('#statusLine')).toHaveText('回答完成');
    expect(payload).toMatchObject({query: '测试问题', is_stream: false});
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    verify();
});
