import {h, icon, peerPageUrl} from './ui.js?v=overview-2';

const groups = [
    ['投资工作台', [
        ['overview', '投资总览', 'overview.html', 'chart'],
        ['summaries', '每日摘要', 'summaries.html', 'file-text'],
        ['chat', '智能问答', 'chat.html', 'message'],
    ]],
    ['我的资料', [
        ['import', '策略与知识', 'import.html', 'book'],
        ['review', '交易复盘', 'review.html', 'clock'],
    ]],
    ['管理', [['settings', '设置', 'settings.html', 'settings']]],
];
const page = document.body.dataset.page;
const current = groups.flatMap(([, links]) => links).find(([id]) => id === page);

function brand() {
    return h('a', {class: 'workspace-brand', href: peerPageUrl('overview.html')},
        h('img', {src: '/front/assets/img/logo.svg', alt: '', width: 36, height: 36}),
        h('span', {}, h('strong', {text: '掌柜智脑'}), h('small', {text: '个人投资助手'})));
}

function navigation() {
    const nav = h('nav', {'aria-label': '主导航'});
    for (const [title, links] of groups) {
        const section = h('div', {class: 'workspace-nav-group'}, h('p', {class: 'workspace-nav-label', text: title}));
        for (const [id, label, file, glyph] of links) {
            section.append(h('a', {href: peerPageUrl(file), 'aria-current': page === id ? 'page' : null, title: label},
                icon(glyph, {size: 20}), h('span', {text: label})));
        }
        nav.append(section);
    }
    return nav;
}

const sidebar = h('aside', {class: 'workspace-sidebar'}, brand(), navigation(),
    h('div', {class: 'workspace-note'}, icon('book', {size: 20}),
        h('div', {}, h('strong', {text: '记录判断，保持独立'}), h('small', {text: '让每一次投资思考有迹可循。'}))));
document.body.prepend(sidebar);
document.querySelector('.app-header .brand')?.remove();
document.querySelector('.app-header .nav')?.remove();

const top = document.querySelector('.header-inner');
const menu = h('button', {class: 'btn btn-ghost workspace-menu', type: 'button',
    'aria-label': '打开导航', 'aria-expanded': 'false', 'aria-controls': 'workspaceNavigation'}, icon('menu'));
const close = h('button', {class: 'btn btn-ghost', type: 'button', 'aria-label': '关闭导航'}, icon('x'));
const mobileNav = h('dialog', {class: 'workspace-mobile-nav', id: 'workspaceNavigation', 'aria-label': '工作台导航'},
    h('div', {class: 'workspace-mobile-head'}, brand(), close), navigation());
document.body.append(mobileNav);
menu.addEventListener('click', () => { mobileNav.showModal(); menu.setAttribute('aria-expanded', 'true'); });
close.addEventListener('click', () => mobileNav.close());
mobileNav.addEventListener('close', () => { menu.setAttribute('aria-expanded', 'false'); menu.focus({preventScroll: true}); });
mobileNav.addEventListener('click', event => {
    if (event.target === mobileNav && event.clientX > mobileNav.getBoundingClientRect().right) mobileNav.close();
});
matchMedia('(min-width: 761px)').addEventListener('change', event => { if (event.matches && mobileNav.open) mobileNav.close(); });
top?.prepend(menu, h('div', {class: 'workspace-breadcrumb'},
    h('a', {href: peerPageUrl('overview.html'), text: '个人工作台'}), icon('chevron-right', {size: 14}),
    h('span', {class: 'workspace-page-name', text: current?.[1] || '掌柜智脑'})));

let theme = 'light';
try { theme = localStorage.getItem('shopkeeper-theme') === 'dark' ? 'dark' : 'light'; } catch { /* Storage is optional. */ }
const themeButton = h('button', {class: 'btn btn-ghost workspace-theme', type: 'button'});
function applyTheme() {
    document.documentElement.dataset.theme = theme;
    const label = `切换为${theme === 'light' ? '深色' : '浅色'}主题`;
    themeButton.replaceChildren(icon(theme === 'light' ? 'moon' : 'sun'));
    themeButton.setAttribute('aria-label', label);
    themeButton.title = label;
}
themeButton.addEventListener('click', () => {
    theme = theme === 'light' ? 'dark' : 'light';
    applyTheme();
    try { localStorage.setItem('shopkeeper-theme', theme); } catch { /* Keep in memory. */ }
});
top?.append(themeButton, h('div', {class: 'workspace-account'}, h('span', {class: 'workspace-avatar', 'aria-hidden': 'true', text: '掌'}),
    h('span', {}, h('strong', {text: '个人空间'}), h('small', {text: '掌柜智脑'}))));
applyTheme();
