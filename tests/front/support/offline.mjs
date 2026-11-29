import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {realpath} from 'node:fs/promises';
import {resolve, sep} from 'node:path';

export const origin = 'http://workspace.test';
export const profile = {risk_preference: 'unspecified', horizon: 'unspecified', preferred_sectors: [], notes: ''};
export const settings = {revision: 1, profile, modes: [], active_mode_id: null};
export const latest = {today: '2026-11-29', current: null, latest_success: null};
const front = fileURLToPath(new URL('../../../knowledge/front/', import.meta.url));

// Install before navigation. Explicit test routes may fulfill responses; never continue to a service.
// Each caller must create its context with serviceWorkers: 'block'.
export async function installOfflineWorkspace(context, allowedOrigins = [origin]) {
    const unexpected = [], errors = [];
    const observe = page => page.on('pageerror', error => errors.push(error.message));
    context.pages().forEach(observe);
    context.on('page', observe);
    await context.routeWebSocket('**/*', async socket => {
        const url = new URL(socket.url());
        unexpected.push(`WS ${url.origin}${url.pathname}`);
        await socket.close();
    });
    const realFront = await realpath(front);
    await context.route('**/*', async route => {
        const request = route.request(), url = new URL(request.url());
        if (allowedOrigins.includes(url.origin) && request.method() === 'GET') {
            if (url.pathname.startsWith('/front/')) {
                try {
                    const asset = await realpath(resolve(front, decodeURIComponent(url.pathname.slice(7))));
                    if (asset.startsWith(realFront + sep)) return await route.fulfill({path: asset});
                } catch { /* Missing or escaped assets are undeclared requests. */ }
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
    return {
        unexpected,
        assertClean() {
            assert.deepEqual(errors, [], '页面脚本异常');
            assert.deepEqual(unexpected, [], '存在未声明请求；已阻止网络访问');
        },
    };
}
