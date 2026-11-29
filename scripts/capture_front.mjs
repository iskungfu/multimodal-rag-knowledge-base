// Run through evidence.py so screenshots share the check's before/after source provenance.
import {createHash} from 'node:crypto';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {parseArgs} from 'node:util';
import {chromium, expect} from '@playwright/test';
import {installOfflineWorkspace, origin} from '../tests/front/support/offline.mjs';
import {overview} from '../tests/front/support/market.mjs';

const {values} = parseArgs({options: {output: {type: 'string'}}});
if (!values.output) throw new Error('需要 --output <新目录>；推荐通过 scripts/evidence.py --screenshots 调用');
const output = resolve(values.output);
await mkdir(output, {recursive: false});
const variants = [
    {name: 'desktop', theme: 'light', viewport: {width: 1440, height: 1000}},
    {name: 'mobile', theme: 'light', viewport: {width: 390, height: 844}},
    {name: 'dark', theme: 'dark', viewport: {width: 1440, height: 1000}},
];
const ready = {
    overview: ['#overviewStatus', '实际行情日期：2026-11-27'],
    summaries: ['#summaryStatus', '今日尚无摘要'],
    review: ['#reviewList', '还没有复盘记录'],
    settings: ['#settingsStatus', '配置已加载'],
    import: ['#connText', '服务正常'],
    chat: ['#statusLine', ''],
};
const captures = [];
const browser = await chromium.launch();
try {
    for (const variant of variants) {
        const context = await browser.newContext({viewport: variant.viewport, colorScheme: variant.theme,
            serviceWorkers: 'block', locale: 'zh-CN', timezoneId: 'Asia/Shanghai'});
        try {
            const guard = await installOfflineWorkspace(context);
            await context.route(url => url.origin === origin && url.pathname === '/market/overview',
                route => route.fulfill({json: overview}));
            await context.addInitScript(({theme, origin}) => {
                if (location.origin === origin) localStorage.setItem('shopkeeper-theme', theme);
            }, {theme: variant.theme, origin});
            for (const [name, [selector, text]] of Object.entries(ready)) {
                const page = await context.newPage();
                // Await the history request before checking the chat's initially-empty status line.
                const history = name === 'chat' ? page.waitForResponse(response =>
                    new URL(response.url()).pathname.startsWith('/history/')) : Promise.resolve();
                await page.goto(`${origin}/front/${name}.html`);
                await history;
                if (text) await expect(page.locator(selector)).toContainText(text);
                else await expect(page.locator(selector)).toHaveText('');
                await expect(page.locator('html')).toHaveAttribute('data-theme', variant.theme);
                await page.evaluate(() => document.fonts.ready);
                const filename = `${name}-${variant.name}.png`;
                await page.screenshot({path: resolve(output, filename), fullPage: true, animations: 'disabled'});
                guard.assertClean();
                captures.push({file: filename, page: name, theme: variant.theme, viewport: variant.viewport,
                    full_page: true, sha256: createHash('sha256').update(await readFile(resolve(output, filename))).digest('hex')});
                await page.close();
            }
        } finally { await context.close(); }
    }
} finally { await browser.close(); }
await writeFile(resolve(output, 'manifest.json'), JSON.stringify({schema_version: 1, data: 'synthetic-http-fixtures',
    business_actions: 'none', scope: 'six-pages-resting-state-only', browser: 'chromium', captures}, null, 2) + '\n');
console.log(`已保存 ${captures.length} 张离线截图；仅覆盖静止页面，业务异常状态由浏览器回归验证。`);
