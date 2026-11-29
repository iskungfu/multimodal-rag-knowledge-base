import {createServer} from 'node:http';
import {once} from 'node:events';
import {test, expect} from '@playwright/test';
import {installOfflineWorkspace, origin} from './support/offline.mjs';

test('动作探测的未声明 HTTP 与 WebSocket 请求不会到达服务', async ({page, context}) => {
    let received = 0;
    const sink = createServer((request, response) => { received++; response.end('unexpected'); });
    sink.on('upgrade', (request, socket) => { received++; socket.destroy(); });
    sink.listen(0, '127.0.0.1');
    await once(sink, 'listening');
    try {
        const sinkOrigin = `http://127.0.0.1:${sink.address().port}`;
        const guard = await installOfflineWorkspace(context);
        await page.goto(`${origin}/front/summaries.html`);
        await expect(page.locator('#summaryDate')).toHaveValue('2026-11-29');
        // Same button probed by visual tooling; with no declared mutation it must fail closed.
        await page.locator('#summaryGenerate').click();
        await expect(page.locator('#summaryGenerate')).toBeEnabled();
        expect(guard.unexpected).toContain(`POST ${origin}/daily-summaries/generate`);
        const blocked = await page.evaluate(async target => {
            const results = await Promise.all(['GET', 'POST', 'PUT', 'DELETE'].map(method =>
                fetch(`${target}/probe`, {method}).then(() => false, () => true)));
            await new Promise(resolve => {
                const socket = new WebSocket(`${target.replace('http:', 'ws:')}/socket`);
                socket.onclose = resolve;
                socket.onerror = resolve;
            });
            return results;
        }, sinkOrigin);
        expect(blocked).toEqual([true, true, true, true]);
        expect(guard.unexpected).toContain(`WS ${sinkOrigin.replace('http:', 'ws:')}/socket`);
        expect(received).toBe(0);
        expect(() => guard.assertClean()).toThrow(/未声明请求/);
    } finally {
        await new Promise((resolve, reject) => sink.close(error => error ? reject(error) : resolve()));
    }
});
