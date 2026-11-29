import {h, icon, peerPageUrl} from './ui.js?v=overview-1';

const links = [
    ['overview', '投资总览', 'overview.html', 'chart'],
    ['chat', '智能问答', 'chat.html', 'message'],
    ['import', '策略与知识', 'import.html', 'book'],
    ['review', '交易复盘', 'review.html', 'file-text'],
    ['settings', '设置', 'settings.html', 'settings'],
];
const page = document.body.dataset.page;
const sidebar = h('aside', {class: 'workspace-sidebar', id: 'workspaceNavigation'});
sidebar.append(h('a', {class: 'workspace-brand', href: peerPageUrl('overview.html')},
    h('span', {class: 'workspace-mark'}, icon('chart', {size: 24})),
    h('span', {}, h('strong', {text: '掌柜智脑'}), h('small', {text: '个人投资助手'}))));
const nav = h('nav', {'aria-label': '主导航'});
for (const [id, label, file, glyph] of links) {
    nav.append(h('a', {href: peerPageUrl(file), 'aria-current': page === id ? 'page' : null, title: label},
        icon(glyph), h('span', {text: label})));
}
sidebar.append(nav, h('div', {class: 'workspace-note'}, h('p', {text: '一个人的投资工作台'}), h('small', {text: '保持独立思考，记录每次判断。'})));
document.body.prepend(sidebar);
document.querySelector('.app-header .brand')?.remove();
document.querySelector('.app-header .nav')?.remove();
const top = document.querySelector('.header-inner');
const menu = h('button', {class: 'btn btn-ghost workspace-menu', type: 'button', 'aria-label': '打开导航', 'aria-expanded': 'false', 'aria-controls': 'workspaceNavigation'}, icon('menu'));
menu.addEventListener('click', () => {
    const open = sidebar.classList.toggle('is-open');
    menu.setAttribute('aria-expanded', String(open));
    if (open) sidebar.querySelector('nav a').focus();
});
top?.prepend(menu, h('span', {class: 'workspace-page-name', text: links.find(([id]) => id === page)?.[1] || '掌柜智脑'}));
let theme = 'light';
try { theme = localStorage.getItem('shopkeeper-theme') === 'dark' ? 'dark' : 'light'; } catch { /* Storage is optional. */ }
const themeButton = h('button', {class: 'btn btn-ghost workspace-theme', type: 'button'});
function applyTheme() {
    document.documentElement.dataset.theme = theme;
    themeButton.replaceChildren(icon(theme === 'light' ? 'moon' : 'sun'));
    themeButton.setAttribute('aria-label', `切换为${theme === 'light' ? '深色' : '浅色'}主题`);
}
themeButton.addEventListener('click', () => {
    theme = theme === 'light' ? 'dark' : 'light'; applyTheme();
    try { localStorage.setItem('shopkeeper-theme', theme); } catch { /* Keep in memory. */ }
});
top?.append(themeButton);
applyTheme();
document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && sidebar.classList.contains('is-open')) {
        sidebar.classList.remove('is-open'); menu.setAttribute('aria-expanded', 'false'); menu.focus();
    }
});
document.addEventListener('click', event => {
    if (!sidebar.contains(event.target) && !menu.contains(event.target)) {
        sidebar.classList.remove('is-open'); menu.setAttribute('aria-expanded', 'false');
    }
});
