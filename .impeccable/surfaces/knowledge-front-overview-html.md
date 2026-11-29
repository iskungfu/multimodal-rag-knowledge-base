---
version: 1
slug: "knowledge-front-overview-html"
primary_target: "knowledge/front/overview.html"
related_targets: ["knowledge/front/chat.html","knowledge/front/import.html","knowledge/front/review.html","knowledge/front/summaries.html","knowledge/front/settings.html"]
---

# 全站界面统一

用户确认范围：投资总览、智能问答、交易复盘、每日摘要、策略与知识、设置。模式：Operate。保留接口、数据含义及全部既有操作，默认浅色并支持深色。

## 完整样板

选择 Tabler 的纵向导航仪表盘和配套组件页作为同一套参考：

- https://preview.tabler.io/layout-vertical.html
- https://preview.tabler.io/all-elements.html
- https://tabler.io/admin-template

采用其固定侧栏、细边框面板、紧凑工具栏、表单和表格的层级，不引入 Bootstrap 或整套模板运行时。以项目的原生 HTML/CSS/JS 实现，继续使用已有 SVG 图标库。UI/UX Pro Max 的 data dashboard 查询验证了 Data-Dense Dashboard 的适用性；查询中的企业营销页结构不适用，不采用。

## Direction contract

THESIS：用一套完整工作台语法统一六个真实业务页面。总览先读行情，表单页先找到主操作，数据说明可展开而缺失数量保持可见。

OWN-WORLD：Tabler 纵向工作台；深石板色导航、冷白内容底、蓝色操作、完整细边框，八像素面板圆角；中文系统字体和等宽数字。红涨绿跌仅表达市场含义。

STORY：选日期查看市场 → 读摘要或查看个股 → 带着证券身份提问；策略导入、复盘和设置有独立入口。所有业务写入仍须主动操作。

FIRST VIEWPORT：桌面为 232px 导航、64px 顶栏、32px 内容边距。总览显示四指数、精简数据覆盖行、主图与分布成交区。工作页采用标题、说明、主操作和有明确标题的工作区。手机保留原 DOM 阅读顺序，导航为原生模态抽屉。

FORM：用户委托“找好一个完整的样板，仿照这个来做”，本轮实施选择 Tabler；不以随机视觉候选替代完整样板的要求。concept-seed 已运行，参考 seed:de0bbba215d4f52d；采用用户所要求的既有产品样板路径。特征交互为可展开的数据覆盖说明、指数选择和对应走势图的联动。只对交互反馈使用短过渡，尊重减少动态效果偏好。

FINISH：unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Finish record

2026-11-29 已完成。独立复核指出的三项修改全部 resolved，最终针对修复项的 verdict 为 ship；无新增栅格素材。实际设计系统已记录在 DESIGN.md 与 .impeccable/design.json。验证范围和边界见 docs/design/ui-refresh-validation-2026-11-29.md。
