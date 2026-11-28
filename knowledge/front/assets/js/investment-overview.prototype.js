// THROWAWAY: three compositions of the agreed investment overview. No API calls or persistence.
const variants = { A: '全景仪表盘', B: '行情工作台', C: '每日市场手记' };
const params = new URLSearchParams(location.search);
const dates = ['2026-11-27', '2026-11-26', '2026-11-25'];
const pages = { overview: '投资总览', chat: '智能问答', knowledge: '策略与知识', review: '交易复盘', settings: '设置' };
const indices = [
  { name: '上证指数', code: '000001.SH', close: 3386.46, change: 0.82 },
  { name: '深证成指', code: '399001.SZ', close: 10982.38, change: 1.36 },
  { name: '创业板指', code: '399006.SZ', close: 2287.65, change: 1.92 },
  { name: '沪深300', code: '000300.SH', close: 3968.23, change: -0.24 },
];
// Synthetic fixture values attached to real security identities, never sourced market prices.
const stocks = [
  { name: '中芯国际', code: '688981.SH', price: 92.18, change: 8.36, amount: 86.2 },
  { name: '东方财富', code: '300059.SZ', price: 24.76, change: 6.42, amount: 103.5 },
  { name: '比亚迪', code: '002594.SZ', price: 286.54, change: 5.18, amount: 52.6 },
  { name: '宁德时代', code: '300750.SZ', price: 265.8, change: 4.26, amount: 78.4 },
  { name: '紫金矿业', code: '601899.SH', price: 18.52, change: 3.68, amount: 32.1 },
  { name: '中国神华', code: '601088.SH', price: 39.86, change: -3.26, amount: 21.8 },
  { name: '中国移动', code: '600941.SH', price: 108.56, change: -2.84, amount: 19.2 },
  { name: '长江电力', code: '600900.SH', price: 28.45, change: -2.16, amount: 15.6 },
  { name: '工商银行', code: '601398.SH', price: 6.28, change: -1.72, amount: 24.3 },
  { name: '贵州茅台', code: '600519.SH', price: 1526.8, change: -1.35, amount: 48.7 },
];
const state = {
  variant: Object.hasOwn(variants, params.get('variant')) ? params.get('variant') : 'A',
  page: Object.hasOwn(pages, params.get('page')) ? params.get('page') : 'overview',
  index: 0, range: 1, date: dates[0], theme: 'light', scenario: 'normal', rank: 'up',
  drawer: null, chatStock: null, draft: '', reviewDraft: '', reviews: [], sent: false,
  watched: [stocks[3].code, stocks[9].code, stocks[2].code], tools: false, menu: false, collecting: false,
};
let toastTimer;
let drawerTrigger;
const app = document.querySelector('#app');
const toolsRoot = document.querySelector('#prototype-tools');
const drawer = document.querySelector('#stock-drawer');
const nf = (value, digits = 2) => value.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
const signed = (value) => `${value > 0 ? '+' : ''}${nf(value)}`;
const direction = (value) => value < 0 ? 'down' : 'up';
const esc = (text) => String(text).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const icons = {
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  chat: '<path d="M21 14a3 3 0 0 1-3 3H8l-5 4V6a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3z"/><path d="M7 8h10M7 12h6"/>',
  book: '<path d="M12 5v16M3 3h5a4 4 0 0 1 4 3 4 4 0 0 1 4-3h5v16h-5a4 4 0 0 0-4 2 4 4 0 0 0-4-2H3z"/>',
  review: '<path d="M15 3H5v18h14V8M15 3v5h4M8 12h8M8 16h5"/><path d="m15 3 4 5"/>',
  settings: '<path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="3" fill="var(--surface)"/><circle cx="15" cy="17" r="3" fill="var(--surface)"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M19 5l-1.5 1.5M6.5 17.5 5 19"/>',
  moon: '<path d="M21 13a9 9 0 0 1-10-10A9 9 0 1 0 21 13z"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 11h18M7 15h3M14 15h3"/>',
  refresh: '<path d="M20 7a9 9 0 1 0 1 9M20 3v5h-5"/>',
  arrow: '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  left: '<path d="m15 5-7 7 7 7"/>',
  right: '<path d="m9 5 7 7-7 7"/>',
  rise: '<path d="m3 17 6-6 4 4 8-10M15 5h6v6"/>',
  fall: '<path d="m3 7 6 6 4-4 8 10M15 19h6v-6"/>',
  star: '<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9z"/>',
  close: '<path d="m6 6 12 12M6 18 18 6"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
};
const icon = (name) => `<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name] || icons.info}</svg>`;
const logo = '<span class="brand-logo"><svg viewBox="0 0 26 26" fill="none" aria-hidden="true"><path d="M5 18V11M11 18V6M17 18v-7M23 18V3" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg></span>';

function fixtureQuote(item) {
  const offset = dates.indexOf(state.date);
  return {
    ...item,
    close: (item.close || item.price) * (1 - offset * .007),
    change: item.change * (offset === 1 ? -.65 : offset === 2 ? .5 : 1),
    amount: item.amount === undefined ? undefined : item.amount * (1 - offset * .08),
  };
}
function indexMissing(i) { return state.scenario === 'empty' || (state.scenario === 'partial' && i === 2); }
function series(close, change, seed, months = state.range) {
  const count = ({ 1: 22, 3: 66, 6: 132, 12: 252 })[months];
  const end = new Date(`${state.date}T12:00:00Z`);
  const points = [];
  while (points.length < count) {
    if (end.getUTCDay() !== 0 && end.getUTCDay() !== 6) points.unshift({ date: end.toISOString().slice(0, 10) });
    end.setUTCDate(end.getUTCDate() - 1);
  }
  points.forEach((point, i) => {
    const age = count - 1 - i;
    point.value = close * (1 - age * .0006 + .012 * Math.sin(age * .65 + seed) + .005 * Math.sin(age * 1.9 + seed));
  });
  points.at(-1).value = close;
  points.at(-2).value = close / (1 + change / 100);
  return points;
}
function sparkline(q, seed = 0) {
  const values = series(q.close, q.change, seed, 1).map(p => p.value);
  const min = Math.min(...values), max = Math.max(...values);
  const d = values.map((v, i) => `${i ? 'L' : 'M'}${(i / (values.length - 1) * 100).toFixed(1)},${(32 - (v - min) / (max - min || 1) * 27).toFixed(1)}`).join(' ');
  return `<svg class="spark ${direction(q.change)}" viewBox="0 0 104 36" aria-hidden="true"><path d="${d}" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
}
function chartSvg(q, seed = 0, isDrawer = false) {
  const data = series(q.close, q.change, seed, isDrawer ? 1 : state.range);
  const values = data.map(p => p.value);
  const min = Math.min(...values) * .998, max = Math.max(...values) * 1.002;
  const width = isDrawer || innerWidth <= 520 ? 350 : 700;
  const chartRight = width - 70;
  const x = (i) => 10 + i / (data.length - 1) * (chartRight - 10);
  const y = (v) => 192 - (v - min) / (max - min) * 168;
  const path = data.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(' ');
  const id = isDrawer ? 'drawer-fill' : 'index-fill';
  const grid = [0, 1, 2, 3].map(i => {
    const value = min + (max - min) * i / 3, pos = y(value);
    return `<line class="grid-line" x1="10" y1="${pos}" x2="${chartRight + 5}" y2="${pos}"/><text class="axis" x="${width - 8}" y="${pos + 4}" text-anchor="end">${nf(value, 0)}</text>`;
  }).join('');
  const ticks = [0, Math.floor((data.length - 1) / 3), Math.floor((data.length - 1) * 2 / 3), data.length - 1].map((i, n) => `<text class="axis" x="${x(i)}" y="221" text-anchor="${n === 0 ? 'start' : n === 3 ? 'end' : 'middle'}">${data[i].date.slice(5).replace('-', '/')}</text>`).join('');
  return `<div class="plot" ${isDrawer ? '' : 'data-chart="index"'}><svg viewBox="0 0 ${width} 234" role="img" aria-label="${q.name}，${isDrawer ? 1 : state.range}个月示例收盘走势，${data[0].date}至${state.date}，末值${nf(q.close)}">
    <defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="var(--accent)" stop-opacity=".14"/><stop offset="100%" stop-color="var(--accent)" stop-opacity="0"/></linearGradient></defs>
    ${grid}<path d="${path} L${chartRight},193 L10,193 Z" fill="url(#${id})"/><path class="trend" d="${path}"/><circle class="end-dot" cx="${chartRight}" cy="${y(q.close)}" r="3.5"/>${ticks}
    </svg><div class="tooltip" hidden></div></div>`;
}
function heading() {
  return `<div class="page-heading"><div>${state.variant === 'C' ? '<div class="eyebrow">THE MARKET JOURNAL / 市场手记</div>' : ''}<h1>投资总览</h1><p>从市场全景出发，形成自己的投资判断。</p></div>
    <div class="date-actions"><label class="date-control">${icon('calendar')}<span class="small muted">行情日</span><select id="market-date" aria-label="行情日期" ${state.scenario === 'empty' ? 'disabled' : ''}>${state.scenario === 'empty' ? '<option>尚无有效行情</option>' : dates.map((d, i) => `<option value="${d}" ${d === state.date ? 'selected' : ''}>${d}${i === 0 ? ' · 最近收盘' : ''}</option>`).join('')}</select></label><button class="button" data-action="refresh" aria-label="刷新当前数据">${icon('refresh')}<span class="refresh-label">刷新</span></button></div></div>`;
}
function indexCards() {
  return `<div class="index-grid" aria-label="选择指数">${indices.map((item, i) => {
    const q = fixtureQuote(item), missing = indexMissing(i);
    return `<button class="index-card" data-index="${i}" aria-pressed="${state.index === i}" aria-label="${item.name}${missing ? '，当日数据缺失' : `，${nf(q.close)}点，${signed(q.change)}%`}"><div class="index-title"><span>${item.name}</span>${state.index === i ? '<span class="selected-mark">● 当前</span>' : `<small>${item.code}</small>`}</div><div class="quote number">${missing ? '—' : nf(q.close)}</div><span class="change number ${missing ? 'muted' : direction(q.change)}">${missing ? '当日数据缺失' : `${signed(q.change)}% <span class="small">${signed(q.close - q.close / (1 + q.change / 100))}</span>`}</span>${missing ? '' : sparkline(q, i)}</button>`;
  }).join('')}</div>`;
}
function chartPanel() {
  const q = fixtureQuote(indices[state.index]);
  const ranges = `<div class="segmented" aria-label="走势图时间范围">${[1, 3, 6, 12].map(n => `<button data-range="${n}" aria-label="近${n}个月" aria-pressed="${state.range === n}">${n === 12 ? '1年' : `${n}月`}</button>`).join('')}</div>`;
  return `<section class="panel chart-panel"><div class="panel-head"><div><div class="chart-heading"><h2>${q.name}</h2><span class="badge">收盘走势</span></div><p>${q.code} · ${state.date}</p></div>${ranges}</div>${indexMissing(state.index) ? '<div class="chart-empty"><strong>该日指数数据未采集</strong><span class="small">请切换指数或补齐当日数据</span></div>' : `<div class="chart-quote"><strong class="number">${nf(q.close)}</strong><span class="number ${direction(q.change)}">${signed(q.change)}%</span><small>当日涨跌幅</small></div>${chartSvg(q, state.index)}<div class="chart-foot"><span class="chart-legend">每日收盘点位</span><span>截至 ${state.date} · 单位：点 · 示例</span></div>`}</section>`;
}
function coverage() {
  const c = state.scenario === 'partial'
    ? { up: 2034, flat: 123, down: 1345, breadth: 3502, turnover: 3584, quotes: 3618, amount: 8236.18 }
    : { up: 3168, flat: 204, down: 1796, breadth: 5168, turnover: 5180, quotes: 5200, amount: 12863.52 };
  const offset = dates.indexOf(state.date);
  if (offset === 1) [c.up, c.down] = [c.down, c.up];
  if (offset === 2) { c.up -= 430; c.down += 430; }
  c.amount *= 1 - offset * .08;
  return c;
}
function breadthPanel() {
  const c = coverage();
  return `<section class="panel"><div class="panel-head"><h2>涨跌分布</h2><span class="badge">已采集样本</span></div><div class="breadth-body"><div class="breadth-total"><strong class="number">${nf(c.up / c.breadth * 100, 1)}<span class="small">%</span></strong>个股上涨</div><div class="breadth-bar" aria-hidden="true"><span class="rise" style="flex:${c.up}"></span><span class="flat" style="flex:${c.flat}"></span><span class="fall" style="flex:${c.down}"></span></div><div class="breadth-legend"><div class="up"><p>↑ 上涨</p><strong class="number">${nf(c.up, 0)}</strong></div><div class="muted"><p>— 平盘</p><strong class="number">${nf(c.flat, 0)}</strong></div><div class="down"><p>↓ 下跌</p><strong class="number">${nf(c.down, 0)}</strong></div></div><p class="coverage">有效 ${nf(c.breadth, 0)} / 5,200 · 缺失 ${nf(5200 - c.breadth, 0)}</p></div></section>`;
}
function turnoverPanel() {
  const c = coverage(), sh = c.amount * .421;
  return `<section class="panel"><div class="panel-head"><h2>样本成交额</h2><span class="small muted">${state.date.slice(5).replace('-', '/')}</span></div><div class="turnover-body"><div class="turnover-number number">${nf(c.amount)}<small>亿元</small></div><div class="turnover-breakdown"><span>沪市 <b class="number">${nf(sh)}</b></span><span>深京 <b class="number">${nf(c.amount - sh)}</b></span></div><p class="coverage">有效 ${nf(c.turnover, 0)} / 5,200 · 缺失 ${nf(5200 - c.turnover, 0)}</p></div></section>`;
}
function sortedStocks(kind) {
  const rows = stocks.map(fixtureQuote).filter(s => kind === 'up' ? s.change >= 0 : s.change < 0);
  return rows.sort((a, b) => kind === 'up' ? b.change - a.change : a.change - b.change).slice(0, 5);
}
function ranking(kind, tabbed = false) {
  const c = coverage();
  return `<section class="panel rank-card"><div class="panel-head">${tabbed ? `<div class="rank-tabs"><button data-rank="up" aria-pressed="${state.rank === 'up'}">涨幅榜</button><button data-rank="down" aria-pressed="${state.rank === 'down'}">跌幅榜</button></div>` : `<div class="rank-title ${kind}">${icon(kind === 'up' ? 'rise' : 'fall')}<h2>${kind === 'up' ? '涨幅榜' : '跌幅榜'}</h2></div>`}<span class="small muted">样本 TOP 5</span></div><table><thead><tr><th scope="col">证券名称 / 代码</th><th scope="col">收盘价</th><th scope="col">涨跌幅</th><th scope="col" class="amount-column">成交额</th></tr></thead><tbody>${sortedStocks(kind).map((s, i) => `<tr><td><button class="stock-button" data-stock="${s.code}" aria-label="查看${s.name}详情"><span class="rank-order">${String(i + 1).padStart(2, '0')}</span><span><span class="stock-name">${s.name}</span><span class="stock-code">${s.code}</span></span></button></td><td>${nf(s.close)}</td><td class="${direction(s.change)}">${signed(s.change)}%</td><td class="amount-column">${nf(s.amount, 1)}亿</td></tr>`).join('')}</tbody></table><div class="table-foot">${state.date} · 涨跌幅有效 ${nf(c.breadth, 0)} / 5,200 · 示例排行</div></section>`;
}
function summaryPanel() {
  const previous = state.scenario === 'partial';
  const previousDate = series(1, 0, 0, 1).at(-2).date;
  return `<section class="panel summary-card"><div class="panel-head"><div class="flex">${icon('review')}<h2>每日投资摘要</h2></div><span class="badge blue">${previous ? '上一期' : '阅读样例'}</span></div><div class="summary-body"><h3>${previous ? '当期摘要待生成，先回顾上一期' : '指数之外，也看看市场的宽度。'}</h3><p>将指数走势、样本涨跌分布与自己的策略放在一起核对。把值得继续研究的问题记下来，留给下一次复盘。</p><div class="summary-points"><span>摘要日期<strong>${previous ? previousDate : state.date}</strong></span><span>关注方向<strong>市场变化 · 策略纪律</strong></span></div><button class="text-button" data-action="summary-chat">带着问题去问答 ${icon('arrow')}</button><p class="small muted">示例文案，未经模型分析。正式摘要需基于实际行情生成。</p></div></section>`;
}
function watchPanel() {
  return `<section class="panel"><div class="panel-head"><h2>我的关注 <span class="small muted">${state.watched.length}</span></h2><span class="small muted">关注 ≠ 持仓</span></div><div class="watch-list">${state.watched.map(code => {
    const s = fixtureQuote(stocks.find(item => item.code === code));
    return `<button class="watch-item" data-stock="${s.code}" aria-label="查看${s.name}详情"><span><span class="stock-name">${s.name}</span><span class="stock-code">${s.code}</span></span>${state.scenario === 'empty' ? '' : sparkline(s, stocks.findIndex(item => item.code === code))}<span class="watch-quote number">${state.scenario === 'empty' ? '—' : nf(s.close)}<br><span class="${state.scenario === 'empty' ? 'muted' : direction(s.change)}">${state.scenario === 'empty' ? '尚无行情' : signed(s.change) + '%'}</span></span></button>`;
  }).join('') || '<p class="empty inline">点击排行中的股票，在详情中添加关注。</p>'}</div></section>`;
}
function notice() {
  if (state.scenario !== 'partial') return '';
  return `<div class="notice">${icon('info')}<span>当日行情尚未齐全：3,618 / 5,200，只展示已采集样本。创业板指缺失。</span><button class="text-button" data-action="collect" ${state.collecting ? 'disabled' : ''}>${state.collecting ? '演示补齐中…' : '补齐数据'} ${icon('arrow')}</button></div>`;
}
function emptyOverview() {
  return `${heading()}${indexCards()}<section class="panel empty">${icon('database')}<h2>从第一份收盘行情开始</h2><p>尚无有效收盘数据。采集完成后，这里会展示四指数走势、涨跌分布与样本排行。</p><button class="button primary" data-action="collect" ${state.collecting ? 'disabled' : ''}>${state.collecting ? '演示采集中…' : '演示首次采集'} ${icon('arrow')}</button><p class="small">原型内只切换示例状态，实际行情日尚未确定。</p></section><div class="lower-grid"><section class="panel empty inline"><h2>每日投资摘要</h2><p>有行情后再生成第一份摘要。</p></section>${watchPanel()}</div>`;
}
function VariantA() {
  return `${heading()}${notice()}${indexCards()}<div class="market-grid">${chartPanel()}<aside class="market-side" aria-label="市场分布与成交">${breadthPanel()}${turnoverPanel()}</aside></div><div class="section-heading"><h2>市场排行</h2><span class="small muted">从个股变化，进一步认识市场</span></div><div class="rank-grid">${ranking('up')}${ranking('down')}</div><div class="lower-grid">${summaryPanel()}${watchPanel()}</div>`;
}
function VariantB() {
  const c = coverage();
  return `${heading()}${notice()}${indexCards()}<div class="desk-grid"><div class="desk-left">${chartPanel()}${ranking(state.rank, true)}</div><aside class="desk-rail" aria-label="市场数据侧栏">${breadthPanel()}${turnoverPanel()}<div class="desk-status"><p>行情日期 <b>${state.date}</b></p><p>行情覆盖 ${nf(c.quotes, 0)} / 5,200</p><p>缺失记录 ${nf(5200 - c.quotes, 0)} 条</p><p>来源：交互原型示例数据</p><button class="text-button" data-action="tools">查看数据场景 ${icon('right')}</button></div></aside></div><div class="desk-lower">${watchPanel()}${summaryPanel()}</div>`;
}
function VariantC() {
  return `${heading()}${notice()}${indexCards()}<div class="journal-section-title"><span>01 /</span><h2>先看市场</h2></div><div class="journal-grid">${chartPanel()}<aside class="journal-margin" aria-label="市场分布与成交">${breadthPanel()}${turnoverPanel()}</aside></div><div class="journal-ranks">${ranking('up')}${ranking('down')}</div><div class="journal-section-title"><span>02 /</span><h2>再回到自己的观察</h2></div><div class="journal-lower">${summaryPanel()}${watchPanel()}</div>`;
}
function chatPage() {
  const s = stocks.find(s => s.code === state.chatStock);
  return `<div class="workspace-page"><div class="page-heading"><div><h1>智能问答</h1><p>把行情、策略与复盘，放在同一个问题里。</p></div></div><div class="assistant-welcome">${logo}<h2>今天，想弄明白什么？</h2><p class="intro">选一只关注股票，或从市场的变化开始。</p></div><div class="suggestions"><button class="button" data-prompt="如何结合指数走势与涨跌分布复盘市场？">理解市场变化</button><button class="button" data-prompt="帮我列一份收盘后的策略核对清单。">核对策略纪律</button></div>${state.sent ? '<div class="example-response"><span class="badge blue">发送交互演示</span><p>已确认发送。正式接入后，这里将展示结合行情、策略与复盘的回答及来源引用。</p><small>此次没有调用模型或发送网络请求。</small></div>' : ''}<div class="composer">${s ? `<div class="context-chip">${icon('star')}${s.name} ${s.code}<button data-action="clear-context" aria-label="移除股票上下文">×</button></div>` : ''}<label class="form-label" for="question">你的问题</label><textarea id="question" placeholder="例如：这只股票的变化，有哪些需要进一步核对？">${esc(state.draft)}</textarea><div class="spread"><small>原型：确认后演示发送，不调用模型。</small><button class="button primary" data-action="send">确认发送 ${icon('arrow')}</button></div></div></div>`;
}
function reviewPage() {
  return `<div class="workspace-page"><div class="page-heading"><div><h1>交易复盘</h1><p>先记录事实，再回看当时的判断。</p></div></div><section class="panel"><label class="form-label" for="review-draft">这次的观察与决策</label><textarea id="review-draft" placeholder="今天看到了什么？是否符合自己的策略？还有哪些疑问？">${esc(state.reviewDraft)}</textarea><div class="spread"><small>仅在当前原型内保留，刷新即清空。</small><button class="button primary" data-action="save-review">演示保存</button></div></section><section class="panel"><h2>本次演示记录</h2>${state.reviews.length ? state.reviews.map((text, i) => `<article class="review-entry"><small>记录 ${i + 1} · 当前会话</small><p>${esc(text)}</p></article>`).join('') : '<p class="intro">写下第一条复盘，查看保存后的呈现。</p>'}</section></div>`;
}
function knowledgePage() {
  return `<div class="workspace-page"><div class="page-heading"><div><h1>策略与知识</h1><p>整理判断的依据，形成自己的方法。</p></div></div><section class="panel"><span class="badge blue">功能入口预览</span><h2 style="margin-top:15px">个人策略与公共知识</h2><p class="intro">正式页面将在这里承接已有的策略文档导入、策略模式和公共知识管理。</p><div class="settings-row"><div><h3>个人策略</h3><small>你的投资原则、判断条件与复盘方法</small></div>${icon('book')}</div><div class="settings-row"><div><h3>公共知识</h3><small>作为问答依据的投资书籍与知识文档</small></div>${icon('book')}</div><button class="text-button" data-page="chat">去问答中使用这些依据 ${icon('arrow')}</button></section></div>`;
}
function settingsPage() {
  return `<div class="workspace-page"><div class="page-heading"><div><h1>设置</h1><p>适合自己的阅读方式。</p></div></div><section class="panel"><h2>外观与行情</h2><div class="settings-row"><div><h3>页面主题</h3><small>当前为${state.theme === 'light' ? '浅色' : '深色'}，仅当前原型有效</small></div><button class="button" data-action="theme">${icon(state.theme === 'light' ? 'moon' : 'sun')}切换主题</button></div><div class="settings-row"><div><h3>行情数据</h3><small>收盘数据 · 明确日期与覆盖数</small></div><span class="badge">示例来源</span></div><p class="intro">投资偏好、策略模式与实际采集配置沿用现有能力，布局选定后迁入此页。</p></section></div>`;
}
function navigationUrl(page) {
  const url = new URL(location.href);
  url.searchParams.set('variant', state.variant);
  url.searchParams.set('page', page);
  return url.pathname + url.search;
}
function render({ focusId } = {}) {
  document.body.dataset.theme = state.theme;
  document.body.dataset.variant = state.variant;
  const navIcons = { overview: 'grid', chat: 'chat', knowledge: 'book', review: 'review', settings: 'settings' };
  const body = state.page === 'overview'
    ? state.scenario === 'empty' ? emptyOverview() : ({ A: VariantA, B: VariantB, C: VariantC })[state.variant]()
    : ({ chat: chatPage, review: reviewPage, knowledge: knowledgePage, settings: settingsPage })[state.page]();
  app.innerHTML = `<aside class="sidebar ${state.menu ? 'mobile-open' : ''}"><a class="brand" href="${navigationUrl('overview')}" data-page="overview" aria-label="掌柜智脑投资总览">${logo}<span class="brand-copy"><span class="brand-name">掌柜智脑</span><span class="brand-sub" style="display:block">个人投资助手</span></span></a><p class="nav-label">工作空间</p><nav class="nav" aria-label="主导航">${Object.entries(pages).map(([key, name], i) => `<a href="${navigationUrl(key)}" data-page="${key}" ${state.page === key ? 'aria-current="page"' : ''} aria-label="${name}">${icon(navIcons[key])}<span class="nav-text">${name}</span><span class="nav-num">0${i + 1}</span></a>`).join('')}</nav><div class="sidebar-bottom"><div class="local-note">一个人的投资工作台<p>保持独立思考，记录每次判断。</p></div><div class="user"><span class="avatar">掌</span><span><span class="small">个人空间</span><br><small>本地交互原型</small></span></div></div></aside><div class="app-main"><div class="demo-banner"><span>交互原型 · 全部为示例数据，非真实行情</span><button data-action="tools">原型状态</button></div><header class="utility-header"><div class="breadcrumb">工作空间 ${icon('right')}<span>${pages[state.page]}</span></div><div class="mobile-brand"><button class="icon-button" data-action="menu" aria-label="打开导航" aria-expanded="${state.menu}">${icon('menu')}</button>掌柜智脑</div><div class="utility-actions"><span class="small muted">个人投资助手</span><button class="icon-button" data-action="theme" aria-label="切换为${state.theme === 'light' ? '深色' : '浅色'}主题">${icon(state.theme === 'light' ? 'moon' : 'sun')}</button></div></header><main class="content" id="main" tabindex="-1">${body}<footer class="page-foot">示例数据仅用于比较布局与交互 · 所有操作停留在本次预览中</footer></main></div>`;
  renderTools();
  if (focusId) document.getElementById(focusId)?.focus({ preventScroll: true });
  bindChart();
}
function renderTools() {
  // This flag is served only by scripts/prototype_overview.py, absent from the application server.
  if (!window.OVERVIEW_PROTOTYPE) { toolsRoot.innerHTML = ''; return; }
  const exposed = {
    版本: `${state.variant} ${variants[state.variant]}`, 页面: pages[state.page], 主题: state.theme,
    行情日期: state.scenario === 'empty' ? '无有效行情日' : state.date, 场景: state.scenario,
    指数: indices[state.index].name, 月数: state.range, 排行页签: state.rank,
    详情证券: state.drawer, 问答证券: state.chatStock, 草稿: state.draft,
    复盘草稿: state.reviewDraft, 复盘记录: state.reviews, 关注: state.watched,
    已演示发送: state.sent, 补采演示中: state.collecting,
  };
  toolsRoot.innerHTML = `<div class="prototype-switcher" aria-label="原型布局切换"><button data-variant-step="-1" aria-label="上一个版本">${icon('left')}</button><div class="switch-label" aria-live="polite"><strong>${state.variant} · ${variants[state.variant]}</strong><small>${Object.keys(variants).indexOf(state.variant) + 1} / 3 · ← → 切换布局</small></div><button data-variant-step="1" aria-label="下一个版本">${icon('right')}</button><button class="tools-button" data-action="tools" aria-label="原型状态与场景" aria-expanded="${state.tools}">${icon('settings')}</button></div>${state.tools ? `<section class="prototype-state" aria-label="原型状态"><div class="spread"><h2>原型状态</h2><button class="icon-button" data-action="tools" aria-label="关闭原型状态">${icon('close')}</button></div><p>问题：哪种布局最适合先看大盘，再看个股与复盘？</p><label for="scenario">数据场景<select id="scenario"><option value="normal" ${state.scenario === 'normal' ? 'selected' : ''}>行情已采集 · 部分字段缺失</option><option value="partial" ${state.scenario === 'partial' ? 'selected' : ''}>当日行情未齐 · 单指数缺失</option><option value="empty" ${state.scenario === 'empty' ? 'selected' : ''}>首次进入 · 尚无行情</option></select></label><pre>${esc(JSON.stringify(exposed, null, 2))}</pre><small>示例序列未模拟节假日。刷新清空会话状态，保留 URL 中的布局与页面。</small></section>` : ''}`;
  console.info('[Overview prototype]', exposed);
}
function updateUrl() {
  history.replaceState(null, '', navigationUrl(state.page));
}
function changeVariant(step) {
  const keys = Object.keys(variants);
  state.variant = keys[(keys.indexOf(state.variant) + step + keys.length) % keys.length];
  updateUrl();
  render();
  if (drawer.open) renderDrawer();
}
function goPage(page) {
  state.page = page; state.menu = false;
  updateUrl(); render(); window.scrollTo(0, 0);
  document.querySelector('#main').focus({ preventScroll: true });
}
function toast(text) {
  const node = document.querySelector('#toast');
  node.textContent = text; node.classList.add('visible');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => node.classList.remove('visible'), 3200);
}
function renderDrawer() {
  const item = stocks.find(s => s.code === state.drawer), s = fixtureQuote(item);
  const watched = state.watched.includes(s.code), missing = state.scenario === 'empty';
  drawer.innerHTML = `<div class="spread"><span class="badge blue">个股详情 · 示例</span><button class="icon-button" data-action="close-drawer" aria-label="关闭个股详情" autofocus>${icon('close')}</button></div><h2 id="drawer-title">${s.name}</h2><p class="muted small">${s.code} · ${missing ? '尚无有效收盘数据' : state.date + ' 收盘'}</p><div class="drawer-price number">${missing ? '—' : nf(s.close)}</div><p class="number ${missing ? 'muted' : direction(s.change)}">${missing ? '价格及历史走势待采集' : signed(s.change) + '% <span class="small">当日涨跌幅</span>'}</p>${missing ? '<div class="empty inline">尚无可展示的历史走势</div>' : chartSvg(s, stocks.indexOf(item), true)}<dl class="detail-metrics"><div><dt>成交额</dt><dd>${missing ? '—' : nf(s.amount, 1) + ' 亿元'}</dd></div><div><dt>行情日期</dt><dd>${missing ? '—' : state.date}</dd></div><div><dt>所属市场</dt><dd>${s.code.endsWith('SH') ? '上海' : '深圳'}</dd></div><div><dt>数据来源</dt><dd>原型示例</dd></div></dl><div class="drawer-actions"><button class="button" data-action="watch">${icon(watched ? 'check' : 'star')}${watched ? '已关注' : '加入关注'}</button><button class="button primary" data-action="ask-stock">${icon('chat')}问问助手</button></div><p class="drawer-note">将携带证券名称和代码进入问答页。问题可以先编辑，由你确认后发送。</p>`;
}
function bindChart() {
  const plot = document.querySelector('[data-chart="index"]');
  if (!plot) return;
  const q = fixtureQuote(indices[state.index]), data = series(q.close, q.change, state.index);
  const tooltip = plot.querySelector('.tooltip');
  plot.addEventListener('pointermove', event => {
    const rect = plot.querySelector('svg').getBoundingClientRect();
    const width = plot.querySelector('svg').viewBox.baseVal.width;
    const fraction = Math.max(0, Math.min(1, ((event.clientX - rect.left) / rect.width * width - 10) / (width - 80)));
    const p = data[Math.round(fraction * (data.length - 1))];
    tooltip.hidden = false; tooltip.textContent = `${p.date} · ${nf(p.value)} 点（示例）`;
    tooltip.style.left = `${Math.min(55, Math.max(0, fraction * 80))}%`;
  });
  plot.addEventListener('pointerleave', () => { tooltip.hidden = true; });
}
document.addEventListener('input', event => {
  if (event.target.id === 'question') { state.draft = event.target.value; state.sent = false; }
  if (event.target.id === 'review-draft') state.reviewDraft = event.target.value;
});
document.addEventListener('change', event => {
  if (event.target.id === 'market-date') { state.date = event.target.value; render({ focusId: 'market-date' }); }
  if (event.target.id === 'scenario') {
    state.scenario = event.target.value; state.collecting = false; state.page = 'overview';
    updateUrl(); render({ focusId: 'scenario' });
  }
});
document.addEventListener('click', event => {
  const target = event.target.closest('button, a[data-page]');
  if (!target || target.disabled) return;
  if (target.dataset.page) { event.preventDefault(); goPage(target.dataset.page); return; }
  if (target.dataset.variantStep) { changeVariant(Number(target.dataset.variantStep)); return; }
  if (target.dataset.index !== undefined) {
    state.index = Number(target.dataset.index); render();
    document.querySelector(`[data-index="${state.index}"]`).focus({ preventScroll: true }); return;
  }
  if (target.dataset.range) {
    state.range = Number(target.dataset.range); render();
    document.querySelector(`[data-range="${state.range}"]`).focus({ preventScroll: true }); return;
  }
  if (target.dataset.rank) { state.rank = target.dataset.rank; render(); document.querySelector(`[data-rank="${state.rank}"]`).focus({ preventScroll: true }); return; }
  if (target.dataset.stock) {
    drawerTrigger = target; state.drawer = target.dataset.stock; renderDrawer(); drawer.showModal(); renderTools(); return;
  }
  if (target.dataset.prompt) { state.draft = target.dataset.prompt; state.sent = false; render({ focusId: 'question' }); return; }
  switch (target.dataset.action) {
    case 'theme': state.theme = state.theme === 'light' ? 'dark' : 'light'; render(); break;
    case 'menu': state.menu = !state.menu; render(); break;
    case 'tools': state.tools = !state.tools; renderTools(); break;
    case 'refresh': toast('已重新读取当前示例状态；补齐数据需单独操作。'); break;
    case 'collect': {
      state.collecting = true; render();
      toast('正在演示采集进度…');
      setTimeout(() => {
        if (!state.collecting) return;
        state.collecting = false; state.scenario = 'normal'; render();
        toast('演示完成：已切换到行情齐全场景。没有运行真实采集。');
      }, 1400);
      break;
    }
    case 'close-drawer': drawer.close(); break;
    case 'watch': {
      if (state.watched.includes(state.drawer)) state.watched = state.watched.filter(c => c !== state.drawer);
      else state.watched.push(state.drawer);
      render(); renderDrawer(); drawer.querySelector('[data-action="watch"]').focus(); break;
    }
    case 'ask-stock': {
      const s = stocks.find(s => s.code === state.drawer);
      state.chatStock = s.code; state.draft = `请结合我的策略，帮我核对${s.name}（${s.code}）的行情变化与需要关注的问题。`;
      state.sent = false; drawer.close(); goPage('chat'); break;
    }
    case 'clear-context': state.chatStock = null; state.draft = ''; state.sent = false; render({ focusId: 'question' }); break;
    case 'summary-chat': state.chatStock = null; state.draft = '如何结合指数走势与涨跌分布，核对我的投资策略？'; state.sent = false; goPage('chat'); break;
    case 'send': if (state.draft.trim()) { state.sent = true; render(); toast('已演示确认发送；没有调用真实模型。'); } else { document.querySelector('#question').focus(); toast('先写下你想问的问题。'); } break;
    case 'save-review': if (state.reviewDraft.trim()) { state.reviews.unshift(state.reviewDraft.trim()); state.reviewDraft = ''; render(); toast('已保存到本次预览，刷新后清空。'); } else { document.querySelector('#review-draft').focus(); toast('先写下这次的观察。'); } break;
  }
});
drawer.addEventListener('close', () => { state.drawer = null; renderTools(); if (drawerTrigger?.isConnected) drawerTrigger.focus({ preventScroll: true }); });
drawer.addEventListener('click', event => { if (event.target === drawer && event.clientX < drawer.getBoundingClientRect().left) drawer.close(); });
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && !drawer.open) { state.tools = false; state.menu = false; render(); return; }
  if (!window.OVERVIEW_PROTOTYPE || drawer.open || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.defaultPrevented) return;
  if (event.target.closest('input, textarea, select, [contenteditable]:not([contenteditable="false"]), [role="slider"]')) return;
  if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') { event.preventDefault(); changeVariant(event.key === 'ArrowLeft' ? -1 : 1); }
});
window.addEventListener('popstate', () => {
  const next = new URLSearchParams(location.search);
  state.variant = Object.hasOwn(variants, next.get('variant')) ? next.get('variant') : 'A';
  state.page = Object.hasOwn(pages, next.get('page')) ? next.get('page') : 'overview'; render();
});
matchMedia('(max-width: 520px)').addEventListener('change', () => {
  render();
  if (drawer.open) renderDrawer();
});
render();
