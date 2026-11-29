import {fetchOverview, fetchStockQuotes, fetchWatchlist, fetchLatestSummary, addWatch, deleteWatch} from './api.js?v=overview-1';
import {h, icon, peerPageUrl, errorMessage, formatSourceTime} from './ui.js?v=overview-2';

const $ = id => document.getElementById(id);
const state = {day: null, months: 1, symbol: 'sh000001', data: null, watches: []};
let overviewVersion = 0, watchVersion = 0, drawerVersion = 0, summaryVersion = 0;
let drawerTrigger = null;
const drawer = $('stockDetails');
const number = (value, digits = 2) => Number.isFinite(value)
    ? value.toLocaleString('en-US', {minimumFractionDigits: digits, maximumFractionDigits: digits}) : '—';
const change = value => Number.isFinite(value) ? `${value > 0 ? '+' : ''}${number(value)}%` : '—';
const changeClass = value => Number.isFinite(value) ? (value > 0 ? 'market-up' : value < 0 ? 'market-down' : 'market-flat') : 'market-muted';
const badge = text => h('span', {class: 'overview-badge', text});
const dateLabel = value => value || '尚无有效收盘日期';
function collectionUrl(day) {
    const url = new URL(peerPageUrl('settings.html'));
    if (day) url.searchParams.set('date', day);
    url.hash = 'marketCollectionPanel';
    return url.toString();
}
function stockButton(item, rank) {
    const button = h('button', {class: 'stock-link', type: 'button', 'aria-label': `查看${item.name}（${item.code}）详情`},
        rank ? h('span', {class: 'stock-rank', text: String(rank).padStart(2, '0')}) : null,
        h('span', {}, h('strong', {text: item.name}), h('small', {text: item.code})));
    button.addEventListener('click', () => openStock(item, button));
    return button;
}
function panel(title, body, trailing = null) {
    return h('section', {class: 'overview-panel'}, h('div', {class: 'overview-panel-head'}, h('h2', {text: title}), trailing), body);
}
function coverageText(c) {
    if (!c) return '尚无覆盖信息';
    if (!c.collected && c.expected === null) return '尚无个股样本 · 全市场范围未核实';
    return c.expected !== null
        ? `有效 ${number(c.valid, 0)} / 应核对 ${number(c.expected, 0)} · 待补行情或字段 ${number(c.missing, 0)}`
        : `有效 ${number(c.valid, 0)} / 已存样本 ${number(c.collected, 0)} · 字段缺失 ${number(c.missing, 0)} · 全市场范围未核实`;
}
function svgNode(tag, attrs = {}, text) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, String(value));
    if (text !== undefined) node.textContent = text;
    return node;
}
function plot(rows, label, {mini = false, compact = false} = {}) {
    const valid = rows.filter(r => Number.isFinite(r.close) && r.close > 0 && /^\d{4}-\d{2}-\d{2}$/.test(r.date));
    if (!valid.length) return h('p', {class: 'market-muted', text: '此区间尚无有效历史收盘记录。'});
    const width = mini ? 100 : compact || innerWidth < 600 ? 350 : 700;
    const height = mini ? 36 : 234, right = mini ? 98 : width - 67;
    const values = valid.map(r => r.close), low = Math.min(...values), high = Math.max(...values);
    const spread = high - low || low * .01;
    const min = low - spread * .12, max = high + spread * .12;
    const x = i => mini ? 2 + i / Math.max(1, valid.length - 1) * 96 : 10 + i / Math.max(1, valid.length - 1) * (right - 10);
    const y = v => mini ? 33 - (v - min) / (max - min) * 30 : 194 - (v - min) / (max - min) * 173;
    const svg = svgNode('svg', {viewBox: `0 0 ${width} ${height}`, role: 'img', 'aria-label': `${label}，${valid[0].date}至${valid.at(-1).date}，${valid.length}条收盘记录`});
    if (mini) {
        svg.setAttribute('class', 'spark'); svg.setAttribute('aria-hidden', 'true');
    } else {
        for (let i = 0; i < 4; i++) {
            const v = min + (max - min) * i / 3, pos = y(v);
            svg.append(svgNode('line', {x1: 10, x2: right + 4, y1: pos, y2: pos, class: 'grid'}),
                svgNode('text', {x: width - 5, y: pos + 4, 'text-anchor': 'end'}, number(v, high < 100 ? 2 : 0)));
        }
        const ticks = valid.length < 4 ? [...valid.keys()] : [0, Math.floor((valid.length - 1) / 3), Math.floor((valid.length - 1) * 2 / 3), valid.length - 1];
        for (const [n, i] of ticks.entries()) svg.append(svgNode('text', {x: x(i), y: 223,
            'text-anchor': n === 0 ? 'start' : n === ticks.length - 1 ? 'end' : 'middle'}, valid[i].date.slice(5).replace('-', '/')));
    }
    const d = valid.map((r, i) => `${i ? 'L' : 'M'}${x(i).toFixed(2)},${y(r.close).toFixed(2)}`).join(' ');
    svg.append(svgNode('path', {d, class: 'trend', fill: 'none', stroke: 'var(--color-primary)', 'stroke-width': mini ? 1.5 : 2.3}));
    svg.append(svgNode('circle', {cx: x(valid.length - 1), cy: y(valid.at(-1).close), r: mini ? 1.5 : 3.5, class: 'dot', fill: 'var(--color-primary)'}));
    if (mini) return svg;
    const tooltip = h('div', {class: 'chart-tooltip', hidden: true});
    const wrapper = h('div', {class: 'market-chart'}, svg, tooltip);
    wrapper.addEventListener('pointermove', event => {
        const rect = svg.getBoundingClientRect();
        const fraction = Math.max(0, Math.min(1, ((event.clientX - rect.left) / rect.width * width - 10) / (right - 10)));
        const row = valid[Math.round(fraction * (valid.length - 1))];
        tooltip.hidden = false; tooltip.textContent = `${row.date} · ${number(row.close)} · ${row.source || '来源未标记'}`;
    });
    wrapper.addEventListener('pointerleave', () => { tooltip.hidden = true; });
    return wrapper;
}
function renderIndices(data) {
    const cards = h('div', {class: 'overview-indices', 'aria-label': '选择指数'});
    for (const item of data.indices) {
        const q = item.latest;
        const button = h('button', {class: 'index-card', type: 'button', 'data-symbol': item.symbol,
            'aria-pressed': String(item.symbol === state.symbol)},
            h('span', {class: 'index-card-header'}, h('span', {text: item.name}), h('small', {text: item.symbol === state.symbol ? '● 当前' : item.symbol.toUpperCase()})),
            h('strong', {class: 'index-price market-number', text: number(q?.close)}),
            h('span', {class: `market-change market-number ${changeClass(q?.change_pct)}`, text: q ? change(q.change_pct) : '当日数据缺失'}),
            q && item.history.length ? plot(item.history.slice(-22), item.name, {mini: true}) : null);
        button.addEventListener('click', () => {
            state.symbol = item.symbol; renderMarket();
            document.querySelector(`[data-symbol="${item.symbol}"]`)?.focus({preventScroll: true});
        });
        cards.append(button);
    }
    return cards;
}
function renderChart(data) {
    const item = data.indices.find(i => i.symbol === state.symbol) || data.indices[0];
    const ranges = h('div', {class: 'overview-ranges', 'aria-label': '走势图范围'});
    for (const months of [1, 3, 6, 12]) {
        const button = h('button', {type: 'button', text: months === 12 ? '1年' : `${months}月`, 'data-months': String(months),
            'aria-label': `近${months}个月`, 'aria-pressed': String(state.months === months)});
        button.addEventListener('click', () => { state.months = months; loadOverview(false, months); });
        ranges.append(button);
    }
    const section = h('section', {class: 'overview-panel'}, h('div', {class: 'overview-panel-head'},
        h('div', {}, h('div', {class: 'overview-chart-title'}, h('h2', {text: item.name}), badge('收盘走势')),
            h('p', {class: 'overview-chart-sub', text: `${item.symbol.toUpperCase()} · ${dateLabel(data.date)}`})), ranges));
    if (!item.latest) {
        section.append(h('div', {class: 'chart-empty'}, h('strong', {text: '该日指数数据未核实'}),
            h('p', {text: '切换其他指数或采集当日数据，不使用其他日期点位代替。'}), h('a', {href: collectionUrl(data.date), text: '前往采集与进度 →'})));
    } else {
        section.append(h('div', {class: 'overview-chart-quote'}, h('strong', {class: 'market-number', text: number(item.latest.close)}),
            h('span', {class: changeClass(item.latest.change_pct), text: change(item.latest.change_pct)})),
            plot(item.history, item.name), h('p', {class: 'chart-caption', text: `${item.history.length} 条已存收盘记录 · 截至 ${data.date} · 单位：点 · 最新来源：${item.latest.source}`}));
    }
    return section;
}
function renderBreadth(market) {
    const breadth = market.breadth, has = breadth.coverage.valid > 0;
    const bar = h('div', {class: 'breadth-bar', 'aria-hidden': 'true'});
    for (const [key, color] of [['up', 'var(--market-up)'], ['flat', 'var(--color-border-strong)'], ['down', 'var(--market-down)']]) {
        if (breadth[key]) bar.append(h('span', {style: {flex: String(breadth[key]), background: color}}));
    }
    const legend = h('div', {class: 'breadth-legend'});
    for (const [key, label] of [['up', '↑ 上涨'], ['flat', '— 平盘'], ['down', '↓ 下跌']]) {
        legend.append(h('div', {class: `market-${key}`}, h('small', {text: label}), h('strong', {class: 'market-number', text: has ? number(breadth[key], 0) : '—'})));
    }
    return panel('涨跌分布', h('div', {class: 'overview-panel-body'},
        h('p', {class: 'breadth-stat'}, h('strong', {class: 'market-number', text: has ? number(breadth.up / breadth.coverage.valid * 100, 1) + '%' : '—'}), '个股上涨'),
        bar, legend, h('p', {class: 'coverage-note', text: coverageText(breadth.coverage)})), badge('已采集样本'));
}
function renderTurnover(market) {
    return panel('样本成交额', h('div', {class: 'overview-panel-body'},
        h('p', {class: 'turnover-stat market-number'}, number(market.turnover.amount === null ? null : market.turnover.amount / 1e8), h('small', {text: '亿元'})),
        h('p', {class: 'coverage-note', text: coverageText(market.turnover.coverage)})), badge(state.data.date));
}
function ranking(title, rows) {
    const tbody = h('tbody');
    for (const [i, row] of rows.entries()) tbody.append(h('tr', {}, h('td', {}, stockButton(row, i + 1)),
        h('td', {text: number(row.close)}), h('td', {class: changeClass(row.change_pct), text: change(row.change_pct)}),
        h('td', {class: 'overview-amount', text: row.amount === null ? '—' : number(row.amount / 1e8) + '亿'})));
    const table = h('table', {}, h('thead', {}, h('tr', {}, ...['证券名称 / 代码', '收盘价', '涨跌幅', '成交额'].map((label, i) => h('th', {scope: 'col', text: label, class: i === 3 ? 'overview-amount' : ''})))), tbody);
    return panel(title, rows.length ? table : h('p', {class: 'overview-panel-body market-muted', text: '当日有效样本中暂无可列出的证券。'}), badge('样本 TOP 5'));
}
function renderMarket() {
    const data = state.data;
    if (!data) return;
    const root = $('overviewMarket');
    const evidenceOpen = root.querySelector('.overview-evidence')?.open || false;
    root.replaceChildren(renderIndices(data));
    if (!data.date) {
        root.append(h('section', {class: 'overview-panel overview-empty'}, h('h2', {text: '从第一份收盘行情开始'}),
            h('p', {text: '尚无有效收盘行情。采集完成后，这里将展示指数、市场分布与涨跌排行。'}),
            h('a', {class: 'btn btn-primary', href: collectionUrl(null), text: '前往行情采集'})));
        return;
    }
    const m = data.market;
    if (m.status_counts) {
        const counts = m.status_counts;
        const checked = m.security_status?.checked_at;
        root.append(h('details', {class: 'overview-evidence', open: evidenceOpen},
            h('summary', {}, icon('info', {size: 17}),
                h('span', {text: `数据覆盖：有效收盘 ${number(counts.collected, 0)} / 原目录 ${number(m.directory_total, 0)} 只`}),
                h('span', {class: 'evidence-pending', text: `待核对 ${number(m.coverage.missing, 0)} 只`}),
                h('span', {class: 'evidence-toggle', text: '状态与来源'}), icon('chevron-down', {size: 16})),
            h('div', {class: 'evidence-body'},
            h('span', {text: `原目录 ${number(m.directory_total, 0)} 只 · 有效收盘 ${number(counts.collected, 0)} · 已核实停牌 ${number(counts.suspended, 0)} · 已退市 ${number(counts.delisted, 0)} · 尚未上市 ${number(counts.not_listed, 0)} · 采集未取得 ${number(counts.unavailable, 0)} · 状态未知且缺行情 ${number(counts.unknown, 0)}。${checked ? `状态来源 BaoStock，目标日 ${m.security_status.date}，核对于 ${formatSourceTime(checked)}。` : '证券状态尚未核对。'}未知项保留在应核对范围。${m.security_status?.warning || ''}`}),
            h('a', {href: collectionUrl(data.date), text: '查看状态与采集明细'}))));
    }
    if (!m.coverage.collected || m.coverage.missing || data.indices.some(i => !i.latest)) {
        root.append(h('div', {class: 'overview-notice'},
            h('span', {text: `${data.date} 的部分行情尚未采集或核实。${coverageText(m.coverage)}`}),
            h('a', {href: collectionUrl(data.date), text: '采集 / 补齐与进度'})));
    }
    root.append(h('div', {class: 'overview-market-grid'}, renderChart(data),
        h('aside', {class: 'overview-market-side', 'aria-label': '市场分布与成交'}, renderBreadth(m), renderTurnover(m))),
        h('div', {class: 'overview-section-title'}, h('h2', {text: '市场排行'}), h('small', {text: `${data.date} · ${coverageText(m.breadth.coverage)}`})),
        h('div', {class: 'overview-rankings'}, ranking('涨幅榜', m.gainers), ranking('跌幅榜', m.losers)));
}
async function loadOverview(auxiliary = true, focusMonths = null) {
    const version = ++overviewVersion;
    state.data = null;
    $('overviewMarket').setAttribute('aria-busy', 'true');
    $('overviewStatus').classList.remove('is-error');
    $('overviewStatus').textContent = '正在读取收盘行情…';
    // Clear the prior date immediately; a failed request must not leave a mislabeled chart.
    $('overviewMarket').replaceChildren();
    if (auxiliary) { ++watchVersion; $('overviewWatch').textContent = '正在读取关注列表…'; }
    try {
        const result = await fetchOverview(state.day, state.months);
        if (version !== overviewVersion) return;
        state.data = result;
        $('marketDate').value = result.date || '';
        $('marketDate').max = result.latest_allowed_date;
        $('marketDates').replaceChildren(...result.dates.map(day => h('option', {value: day})));
        $('overviewStatus').textContent = result.date
            ? `实际行情日期：${result.date} · ${state.day ? '历史日期' : '最近有效收盘'} · 刷新只读取已保存数据`
            : '尚无有效收盘日期。请选择已收盘的日期并前往采集。';
        renderMarket();
        if (focusMonths) document.querySelector(`[data-months="${focusMonths}"]`)?.focus({preventScroll: true});
        if (auxiliary) loadWatches();
    } catch (error) {
        if (version !== overviewVersion) return;
        state.data = null;
        $('overviewMarket').replaceChildren();
        $('overviewStatus').classList.add('is-error');
        $('overviewStatus').textContent = `${errorMessage(error)}。可点击刷新重试。`;
        if (auxiliary) $('overviewWatch').textContent = '总览日期尚未确定，行情读取后再展示关注报价。';
    } finally {
        if (version === overviewVersion) $('overviewMarket').setAttribute('aria-busy', 'false');
    }
    if (auxiliary) loadSummary();
}
async function loadSummary() {
    const version = ++summaryVersion;
    try {
        const data = await fetchLatestSummary();
        if (version !== summaryVersion) return;
        const record = data.latest_success;
        if (!record?.result) { $('overviewSummary').textContent = '尚无成功摘要。添加关注股票与策略后，可在收盘后生成。'; return; }
        $('overviewSummary').replaceChildren(badge(`摘要日期：${record.date}`),
            h('p', {class: 'overview-summary-text', text: record.result.answer}),
            h('a', {href: 'summaries.html', text: '查看完整摘要与来源 →'}));
    } catch (error) { if (version === summaryVersion) $('overviewSummary').textContent = `摘要读取失败：${errorMessage(error)}`; }
}
async function loadWatches() {
    const version = ++watchVersion, day = state.data?.date;
    try {
        const watches = await fetchWatchlist();
        if (version !== watchVersion) return;
        state.watches = watches.items;
        const quotes = await Promise.all(watches.items.map(async item => {
            if (!day) return {item, quote: null};
            try {
                const result = await fetchStockQuotes(item.code, day, day);
                return {item, quote: result.quotes.find(q => q.date === day)};
            } catch { return {item, quote: null, failed: true}; }
        }));
        if (version !== watchVersion) return;
        $('overviewWatch').replaceChildren(...quotes.map(({item, quote, failed}) => h('div', {class: 'overview-watch-row'},
            stockButton(item), h('div', {class: 'market-number'}, h('span', {text: number(quote?.close)}),
                h('p', {class: changeClass(quote?.change_pct), text: quote ? change(quote.change_pct) : failed ? '读取失败' : '当日未采集'})))));
        if (!quotes.length) $('overviewWatch').textContent = '尚未关注股票，可在个股详情或“管理关注”中添加。';
    } catch (error) { if (version === watchVersion) $('overviewWatch').textContent = `关注列表读取失败：${errorMessage(error)}`; }
}
async function openStock(item, trigger) {
    drawerTrigger = trigger;
    const version = ++drawerVersion, day = state.data?.date;
    const close = h('button', {type: 'button', class: 'btn btn-ghost', 'aria-label': '关闭个股详情'}, icon('x'));
    close.addEventListener('click', () => drawer.close());
    const content = h('div', {}, h('p', {class: 'drawer-note', text: '正在读取个股行情…'}));
    const actions = h('div', {class: 'drawer-actions'});
    const watch = h('button', {class: 'btn btn-ghost', type: 'button'});
    const watchStatus = h('p', {class: 'drawer-note', role: 'status'});
    const updateWatch = () => { watch.textContent = state.watches.some(w => w.code === item.code) ? '取消关注' : '加入关注'; };
    updateWatch();
    watch.addEventListener('click', async () => {
        watch.disabled = true; watchStatus.textContent = '';
        try {
            const result = state.watches.some(w => w.code === item.code) ? await deleteWatch(item.code) : await addWatch(item.code);
            state.watches = result.items;
            if (version === drawerVersion) { updateWatch(); watchStatus.textContent = '关注列表已更新。'; }
            loadWatches();
        } catch (error) { if (version === drawerVersion) watchStatus.textContent = errorMessage(error); }
        finally { watch.disabled = false; }
    });
    const chatUrl = new URL(peerPageUrl('chat.html'));
    chatUrl.searchParams.set('stock', item.code); chatUrl.searchParams.set('name', item.name);
    actions.append(watch, h('a', {class: 'btn btn-primary', href: chatUrl.toString(), text: '问问助手'}));
    drawer.replaceChildren(h('div', {class: 'drawer-head'}, h('h2', {id: 'stockTitle', text: item.name}), close),
        h('p', {class: 'drawer-note', text: `${item.code} · ${dateLabel(day)}`}), content, actions,
        h('p', {class: 'drawer-note', text: '携带股票进入问答后，可编辑问题，由你确认发送。'}), watchStatus);
    if (!drawer.open) drawer.showModal();
    close.focus();
    if (!day) { content.textContent = '尚无选定的有效行情日期。'; return; }
    const startDate = new Date(`${day}T12:00:00Z`); startDate.setUTCDate(startDate.getUTCDate() - 31);
    try {
        const result = await fetchStockQuotes(item.code, startDate.toISOString().slice(0, 10), day);
        if (version !== drawerVersion || !drawer.open) return;
        const quote = result.quotes.find(q => q.date === day);
        content.replaceChildren(h('p', {class: 'drawer-quote market-number', text: number(quote?.close)}),
            h('p', {class: changeClass(quote?.change_pct), text: quote ? change(quote.change_pct) : '所选日期暂无有效行情'}),
            plot(result.quotes, `${item.name}历史收盘价（元）`, {compact: true}),
            h('p', {class: 'drawer-note', text: '历史曲线仅显示已有记录；不会把较早行情当作所选日期报价。'}),
            h('dl', {}, ...[['成交额', quote?.amount == null ? '—' : number(quote.amount / 1e8) + ' 亿元'],
                ['行情日期', quote?.date || '—'], ['来源', quote?.source || '—'],
                ['采集时间', quote?.updated_at ? new Date(quote.updated_at).toLocaleString('zh-CN', {timeZone: 'Asia/Shanghai'}) : '—']].map(([key, value]) => h('div', {}, h('dt', {text: key}), h('dd', {text: value})))));
    } catch (error) {
        if (version === drawerVersion && drawer.open) content.replaceChildren(h('p', {class: 'drawer-note', text: `行情读取失败：${errorMessage(error)}。关闭后可重新打开重试。`}));
    }
}
drawer.addEventListener('close', () => { ++drawerVersion; if (drawerTrigger?.isConnected) drawerTrigger.focus({preventScroll: true}); });
drawer.addEventListener('click', event => { if (event.target === drawer && event.clientX < drawer.getBoundingClientRect().left) drawer.close(); });
$('marketDate').addEventListener('change', () => {
    if (!$('marketDate').reportValidity()) return;
    state.day = $('marketDate').value || null; loadOverview();
});
$('latestDate').addEventListener('click', () => { state.day = null; loadOverview(); });
$('refreshOverview').addEventListener('click', () => loadOverview());
matchMedia('(max-width: 600px)').addEventListener('change', () => renderMarket());
loadOverview();
