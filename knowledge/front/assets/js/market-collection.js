import {collectMarket, fetchMarketCollection} from './api.js?v=overview-1';
import {errorMessage, formatSourceTime} from './ui.js?v=overview-2';

const panel = document.getElementById('marketCollectionPanel');
const date = document.getElementById('marketCollectionDate');
const start = document.getElementById('marketCollectionStart');
const refresh = document.getElementById('marketCollectionRefresh');
const status = document.getElementById('marketCollectionStatus');
const error = document.getElementById('marketCollectionError');
const missing = document.getElementById('marketCollectionMissing');
let timer;
let revision = 0;

function render(record) {
    missing.replaceChildren();
    if (!record) {
        status.textContent = '此日期尚无采集记录。';
        return;
    }
    const labels = {running: '采集中', completed: '采集完成', partial: '部分完成', failed: '未完成'};
    const phases = {indices: '正在核对四指数历史收盘数据', security_status: '正在核对目标日证券状态', preparing: '正在核对证券名单'};
    status.textContent = record.status === 'running' && phases[record.phase]
        ? `${record.date}：${phases[record.phase]}，完成后开始保存个股行情。`
        : `${record.date}：${labels[record.status] || record.status}。原目录 ${record.total || 0} 只，有效收盘 ${record.succeeded || 0} 只，未解决 ${record.failed || 0} 只，待处理 ${record.pending || 0} 只。${record.warning || ''}`;
    const counts = record.status_counts;
    if (counts) status.textContent += ` 已核实停牌 ${counts.suspended} 只、目标日已退市 ${counts.delisted} 只、尚未上市 ${counts.not_listed} 只；采集未取得 ${counts.unavailable} 只，状态未知且缺行情 ${counts.unknown} 只。应核对 ${record.expected ?? record.total} 只，包含未知项。`;
    const evidence = record.security_status;
    if (evidence?.checked_at) status.textContent += ` 状态来源 BaoStock，目标日 ${evidence.date}，核对于 ${formatSourceTime(evidence.checked_at)}。`;
    if (evidence?.warning) status.textContent += ` ${evidence.warning}。`;
    if (record.excluded_codes?.length) status.textContent += ` 来源另含 ${record.excluded_codes.length} 个未识别代码，未计入股票行情。`;
    if (record.incomplete_fields) status.textContent += ` ${record.incomplete_fields} 只已保存行情缺少估值或其他可选字段。`;
    error.textContent = record.error || '';
    if (Array.isArray(record.indices)) {
        const completed = record.indices.filter(item => item.status === 'completed').length;
        status.textContent += ` 四指数目标日已核实 ${completed} / 4。`;
        const names = {sh000001: '上证指数', sz399001: '深证成指', sz399006: '创业板指', sh000300: '沪深300'};
        for (const item of record.indices) {
            if (item.status !== 'completed' || item.warnings?.length) {
                const row = document.createElement('li');
                row.textContent = `${names[item.symbol] || item.symbol}：${(item.warnings || ['目标日未核实']).join('；')}`;
                missing.append(row);
            }
        }
    }
    for (const item of (record.failures || []).slice(0, 20)) {
        const row = document.createElement('li');
        row.textContent = `${item.code}：${item.reason}`;
        missing.append(row);
    }
    if ((record.failures || []).length > 20) {
        const row = document.createElement('li');
        row.textContent = `另有 ${record.failures.length - 20} 只未列出；再次采集会重试缺失部分，能否补齐取决于来源。`;
        missing.append(row);
    }
    const stateLabels = {suspended: '已核实停牌', delisted: '目标日已退市', not_listed: '目标日尚未上市'};
    for (const [state, label] of Object.entries(stateLabels)) {
        const records = (evidence?.items || []).filter(item => item.status === state);
        if (!records.length) continue;
        const row = document.createElement('li');
        row.textContent = `${label} ${records.length} 只：${records.slice(0, 10).map(item => `${item.name}（${item.code}）`).join('、')}${records.length > 10 ? '等' : ''}。不计入行情采集失败。`;
        missing.append(row);
    }
    if (record.status === 'running' && panel.open) timer = setTimeout(() => load(), 3000);
}

async function load(latest = false) {
    clearTimeout(timer);
    const current = ++revision;
    error.textContent = '';
    try {
        const result = await fetchMarketCollection(latest ? '' : date.value);
        if (current !== revision) return;
        if (latest && result.record) date.value = result.record.date;
        render(result.record);
    } catch (failure) {
        if (current === revision) error.textContent = `${errorMessage(failure)}，可点击查看进度重试。`;
    }
}

start.addEventListener('click', async () => {
    if (!date.reportValidity()) return;
    clearTimeout(timer);
    const current = ++revision;
    start.disabled = true;
    error.textContent = '';
    try {
        const result = await collectMarket(date.value);
        if (current === revision) render(result.record);
    } catch (failure) {
        if (current === revision) error.textContent = `${errorMessage(failure)}，可查看进度后重试。`;
    } finally {
        start.disabled = false;
    }
});
refresh.addEventListener('click', () => date.reportValidity() && load());
date.addEventListener('change', () => load());
panel.addEventListener('toggle', () => {
    if (panel.open) load(!date.value);
    else clearTimeout(timer);
});
const initialDate = new URLSearchParams(location.search).get('date');
if (/^\d{4}-\d{2}-\d{2}$/.test(initialDate || '')) date.value = initialDate;
if (panel.open) load(!date.value);
