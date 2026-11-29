import {defineConfig} from '@playwright/test';

export default defineConfig({
    testDir: './tests/front',
    outputDir: './.sandcastle/logs/playwright',
    fullyParallel: false,
    forbidOnly: !!process.env.CI,
    retries: 0,
    workers: 1,
    timeout: 20000,
    reporter: 'list',
    use: {
        browserName: 'chromium',
        viewport: {width: 1440, height: 1000},
        serviceWorkers: 'block',
        trace: 'retain-on-failure',
        screenshot: 'only-on-failure',
    },
});
