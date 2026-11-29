---
name: "掌柜智脑"
description: "以 Tabler 纵向工作台语法组织个人投资资料与收盘行情。"
colors:
  primary: "#206bc4"
  primary-hover: "#185ba8"
  primary-active: "#164f91"
  primary-soft: "#edf4fc"
  primary-border: "#aecbeb"
  on-primary: "#ffffff"
  secondary: "#0891b2"
  bg: "#f6f8fb"
  surface: "#ffffff"
  surface-muted: "#f1f4f8"
  surface-sunken: "#e9eef5"
  overlay: "rgba(15, 23, 42, 0.48)"
  text: "#182433"
  text-muted: "#47566b"
  text-subtle: "#617086"
  border: "#dce3ec"
  border-strong: "#bdc9d8"
  divider: "#e9edf3"
  success: "#047857"
  success-solid: "#059669"
  success-soft: "#ecfdf5"
  success-border: "#a7f3d0"
  warning: "#b45309"
  warning-soft: "#fffbeb"
  warning-border: "#fde68a"
  danger: "#dc2626"
  danger-solid: "#dc2626"
  danger-solid-hover: "#b91c1c"
  on-danger: "#ffffff"
  danger-soft: "#fef2f2"
  danger-border: "#fecaca"
  ring: "rgba(37, 99, 235, 0.22)"
  sidebar-bg: "#182433"
  sidebar-text: "#c1cedd"
  sidebar-active: "#283e59"
  sidebar-border: "#34465b"
  market-up: "#c33948"
  market-down: "#087f5b"
  dark-bg: "#111b27"
  dark-surface: "#182433"
  dark-surface-muted: "#213146"
  dark-surface-sunken: "#14202e"
  dark-text: "#e7edf6"
  dark-text-muted: "#c0ccdb"
  dark-text-subtle: "#a0b1c5"
  dark-border: "#314357"
  dark-border-strong: "#61758c"
  dark-divider: "#2b3c50"
  dark-primary: "#83baff"
  dark-primary-hover: "#b3d4ff"
  dark-primary-active: "#649ded"
  dark-primary-soft: "#213c5c"
  dark-primary-border: "#496f9c"
  dark-on-primary: "#111b27"
  dark-success: "#77d5b6"
  dark-success-soft: "#203a35"
  dark-success-border: "#45665b"
  dark-danger: "#ff9399"
  dark-danger-soft: "#392b34"
  dark-danger-border: "#76505b"
  dark-warning: "#ebbf75"
  dark-warning-soft: "#342f27"
  dark-warning-border: "#776447"
  dark-market-up: "#ff9399"
  dark-market-down: "#6fd4b1"
  dark-sidebar-bg: "#101a27"
  sidebar-on-active: "#ffffff"
typography:
  headline:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", \"PingFang SC\", \"Microsoft YaHei\", system-ui, sans-serif"
    fontSize: "26px"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.02em"
  headline-chat:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", \"PingFang SC\", \"Microsoft YaHei\", system-ui, sans-serif"
    fontSize: "28px"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  title:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", \"PingFang SC\", \"Microsoft YaHei\", system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  body:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", \"PingFang SC\", \"Microsoft YaHei\", system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.6
  body-compact:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", \"PingFang SC\", \"Microsoft YaHei\", system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", \"PingFang SC\", \"Microsoft YaHei\", system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 600
    lineHeight: 1
  caption:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", \"PingFang SC\", \"Microsoft YaHei\", system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 400
    lineHeight: 1.6
  market:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", \"PingFang SC\", \"Microsoft YaHei\", system-ui, sans-serif"
    fontSize: "27px"
    fontWeight: 600
    lineHeight: 1.6
    letterSpacing: "-0.3px"
  code:
    fontFamily: "\"JetBrains Mono\", \"Cascadia Code\", \"SFMono-Regular\", Consolas, \"Liberation Mono\", monospace"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.65
rounded:
  xs: "4px"
  sm: "6px"
  md: "8px"
  lg: "8px"
  full: "999px"
spacing:
  "1": "4px"
  "2": "8px"
  "3": "12px"
  "4": "16px"
  "5": "20px"
  "6": "24px"
  "8": "32px"
  "10": "40px"
  "12": "48px"
  "16": "64px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    height: "40px"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text-muted}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    height: "40px"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.text-muted}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    height: "40px"
  button-primary-hover:
    backgroundColor: "{colors.primary-hover}"
    textColor: "{colors.on-primary}"
  button-primary-active:
    backgroundColor: "{colors.primary-active}"
    textColor: "{colors.on-primary}"
  button-secondary-hover:
    backgroundColor: "{colors.primary-soft}"
    textColor: "{colors.primary}"
  button-ghost-hover:
    backgroundColor: "{colors.surface-muted}"
    textColor: "{colors.text}"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.sm}"
    padding: "10px 12px"
    height: "44px"
  navigation:
    backgroundColor: "{colors.sidebar-bg}"
    textColor: "{colors.sidebar-text}"
    rounded: "{rounded.sm}"
    padding: "11px 14px"
    height: "46px"
  chip-success:
    backgroundColor: "{colors.success-soft}"
    textColor: "{colors.success}"
    rounded: "{rounded.full}"
    padding: "0 10px"
    height: "26px"
  panel:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.lg}"
    padding: "24px"
  index:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.lg}"
    padding: "17px 18px 14px"
  evidence:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text-muted}"
    rounded: "{rounded.md}"
    padding: "10px 16px"
    height: "48px"
  dropzone:
    backgroundColor: "{colors.primary-soft}"
    textColor: "{colors.text}"
    rounded: "{rounded.lg}"
    padding: "32px 20px"
    height: "205px"
  navigation-current:
    backgroundColor: "{colors.sidebar-active}"
    textColor: "{colors.sidebar-on-active}"
  index-selected:
    backgroundColor: "{colors.primary-soft}"
    textColor: "{colors.text}"
  button-danger:
    backgroundColor: "{colors.danger-solid}"
    textColor: "{colors.on-danger}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    height: "40px"
  button-danger-hover:
    backgroundColor: "{colors.danger-solid-hover}"
    textColor: "{colors.on-danger}"
---

# Design System: 掌柜智脑

## Overview

**Creative North Star: "Tabler 纵向工作台"**

以用户选定的 Tabler 纵向仪表盘为完整参考，六个页面共享深石板导航、冷白工作区、细边框面板和蓝色操作。界面密度服务于收盘后阅读、核对与记录；中文系统字体、稳定的表格数字和清晰的分组形成可长期使用的工作台。

默认浅色，深色通过根节点 data-theme 切换同一组语义变量。色彩承担操作、状态和行情含义，图表、正文与来源说明使用真实内容。保留既有 SVG 标识和线性图标；本轮系统没有新增栅格装饰图。

**Key Characteristics:**

- 固定纵向导航与稳定的页面标题层级。
- 蓝色操作、细边框分组和克制阴影。
- 中文阅读优先，行情数字使用等宽数字特性。
- 手机保持内容阅读顺序，导航收纳为原生模态抽屉。

规范值在前置 token 中；完整状态、阴影、断点及可渲染示例在 .impeccable/design.json。采集依据为 knowledge/front/assets/css/ 下的 tokens、base、components、workspace、overview、chat、import 样式及 assets/js/workspace.js。以各页面的加载顺序和覆盖后结果为准。

## Colors

冷白、深石板与清晰蓝色构成主层级；语义色服务于状态和行情识别。

### Primary

primary 为工作台蓝，负责主要操作、链接、焦点、选中轮廓和图表曲线。primary-hover 与 primary-active 区分按钮状态；primary-soft 和 primary-border 表达选中或相关上下文。on-primary 随主题同步改变，深色主按钮使用对应的深色文字角色。

### Secondary

secondary 为现有助手头像渐变的青色端点，仅用于该身份标识，不扩展为第二套操作色。

### Neutral

bg 承载页面，surface 承载内容，surface-muted 承载表头和弱分区，surface-sunken 用于进度轨道。text、text-muted、text-subtle 依次表示正文、次要内容和说明；后两者仍承担真实阅读。border 用于面板，border-strong 用于输入与次级按钮，divider 用于内部细分。

导航使用独立的 sidebar-* 角色。选中项同时改变背景、边框、字重和文字颜色；深色模式进一步压暗侧栏底色。dark-* token 是根节点主题覆盖对应的规范值，未列出的角色继承浅色定义。

### Semantic roles

成功、警告和错误均使用正文色、柔和底色与边框三个角色，反馈同时保留文字。success-solid 用于完成进度及状态点。market-up 与 market-down 专门表示行情涨跌，持平或缺失使用 text-subtle。

**The 市场语义 Rule.** 红涨绿跌只在行情上下文表达方向；成功、失败与警告使用各自语义变量和文字标签。

## Typography

**Body Font:** 前置 body.fontFamily 的中文系统无衬线字体栈。标题沿用同一字体，不加载远程字体。
**Label/Mono Font:** 按钮沿用正文字体；代码使用 code.fontFamily。

标题紧凑，正文舒展，表格与说明以较小字号保持密度。字体角色来自最终页面样式，不将未使用的字号变量提升为新层级。

| 角色 | 用途 |
| --- | --- |
| headline | 工作页标题；手机缩至 24px。 |
| headline-chat | 问答页标题；手机缩至 25px。 |
| title | 面板与分组标题。 |
| body | 基础正文；问答 Markdown 正文为 16px，行高 1.75。 |
| body-compact | 表单与工作页正文；长文说明可用 1.7–1.85 行高。 |
| label | 默认按钮标签；小按钮使用 13px。 |
| caption | 日期、来源、状态与辅助说明。 |
| market | 指数卡主数值；主图报价为 30px，抽屉报价为 34px。 |
| code | 代码块；等宽字体不用于全部行情正文。 |

**The 数字对齐 Rule.** 行情、表格、任务计时和计数使用 font-variant-numeric: tabular-nums；保留中文正文的系统字体。

## Layout

桌面壳层使用 232px 侧栏、64px 顶栏与 32px 内容水平边距。工作页容器上限 1480px，总览上限 1600px，问答线程上限 820px。一般工作页上边距 30px，下边距 52px；内容间距遵循前置 4px 基础刻度，并保留总览图表的局部紧凑间距。

工作页采用标题区、明确分组标题和表单主体；通用双列区域间距 24px。面板正文 24px，面板标题 20px 24px。总览四指数一行，主图与右侧统计为弹性主列加 286px 辅列；这属于该页面布局，不强制套用于表单页。

| 视口条件 | 已实现行为 |
| --- | --- |
| ≤1200px | 侧栏缩至 208px，普通内容边距 24px，隐藏账户摘要；摘要、设置、复盘改为单列。 |
| ≤1180px | 总览标题与日期工具换行，统计辅列缩至 255px。 |
| ≤760px | 隐藏固定侧栏，侧栏占位归零；顶栏仍为 64px；内容水平边距 16px；工作区单列，面板正文 20px。 |
| ≤760px | 总览指数保持两列，主图与排行改为单列；按钮和主要输入触控高度至少 44px。 |
| ≤520px | 总览右侧统计收为单列，表格压缩单元格间距。 |
| ≤480px | 设置内部网格收为单列，摘要工具允许进一步换行。 |

移动导航为宽度 min(290px, 88%)、高度 100dvh 的原生 dialog；打开使用 showModal()，关闭后焦点回到菜单按钮。切回桌面断点时关闭抽屉。问答保留独立滚动区和底部输入区域，底部内边距兼容安全区。

## Elevation & Depth

完整细边框与表面色差承担主要分层。工作面板与总览面板通常没有阴影；通用卡片、按钮和任务卡保留最轻一级阴影。输入组合框、提示与模态内容按用途增加深度。

### Shadow Vocabulary

阴影规范值保存在侧车 extensions.shadows，直接对应 tokens.css：

- shadow-xs：按钮、通用卡片及任务卡的细微接触阴影。
- shadow-sm：问答输入框、悬停任务卡和滚动到底部按钮。
- shadow-md：短暂提示。
- shadow-lg：确认模态框与图片灯箱。
- focus-ring：问答输入组合框、拖放区域与开关的三像素柔和焦点圈；普通可聚焦元素使用两像素外轮廓。

**The 边框优先 Rule.** 用表面色和一像素边框建立常规内容分组；较大阴影仅用于已有的短暂提示、模态与灯箱层级。

## Shapes

共享面板圆角为 md / lg，按钮、输入和导航项使用 sm；小状态块、代码片段与分段控件内部使用 xs。圆角胶囊保留给状态标签、计数和进度轨道，圆形保留给点状状态与少数图标控件。

局部已有形状包括日期框与区间外框的 7px、总览小标记的 5px，以及用户消息气泡的非对称圆角。这些是对应组件的局部表达，不增加公共圆角刻度。

## Components

### Buttons

默认按钮为 40px 最小高度、左右 16px 内边距、sm 圆角和半粗标签；小按钮为 36px 最小高度、左右 12px 内边距。手机均提升到 44px。

主要按钮使用 primary / on-primary，悬停与按下分别使用对应主色状态。次级按钮使用表面底与强边框，悬停转柔和主色底。幽灵按钮背景透明，悬停转弱表面。禁用按钮不透明度为 0.5，使用禁用指针。可见键盘焦点使用全局轮廓。危险确认按钮使用 danger-solid / on-danger，悬停使用 danger-solid-hover；这组实色不随主题变浅，错误提示文字仍使用随主题变化的 danger。

### Inputs / Fields

工作页字段有可见标签、44px 最小高度、10px 12px 内边距、强边框和 sm 圆角；占位文字使用 text-subtle，光标使用主色。多行字段可垂直调整，行高 1.8。普通字段沿用全局焦点轮廓；问答输入组合框在 focus-within 时改变边框并显示柔和焦点圈。源实现未定义普通字段的额外悬停动画。

### Navigation

深石板底配浅石板文字，链接最小高度 46px，图标与文字间隔 12px。当前页由 aria-current="page" 标识，使用活动背景、完整边框和半粗白字。悬停保持同一活动底色；导航键盘焦点使用浅蓝轮廓。主导航分组名称是信息架构标签。

### Chips / Status

状态标签高度 26px，左右内边距 10px，胶囊圆角，12px 半粗文字；状态点继承文字颜色。导入处理中、已完成与失败分别使用主色、成功和错误语义组合。标签本身是状态展示，不赋予按钮交互。

### Cards / Containers

工作面板和总览面板使用表面底、完整一像素边框和共享面板圆角。工作面板标题区有底部分隔线，正文另设内边距。普通容器不为悬停增加交互暗示；任务卡的悬停阴影只适用于现有任务列表。

### Index selector

指数卡是原生按钮，使用 aria-pressed 表达选中。悬停转弱表面，选中转柔和主色底和主色边框；主数值使用行情数字角色，涨跌颜色来自专用行情变量。选择指数时联动主走势图。

### Evidence disclosure

数据覆盖使用原生 details / summary，折叠时仍显示已取得数量和待核对数量。摘要行最小高度 48px，展开内容位于分隔线下方；箭头随 open 状态旋转。说明中的来源、日期与未知状态保留文字，不依赖颜色推断。

### Upload dropzone

上传区使用柔和主色底、虚线强边框和共享面板圆角。悬停改为主色边框；键盘焦点显示柔和焦点圈；拖入时边框转实线并缩放至 0.995。它具有可访问名称和键盘操作，保留文件类型与大小说明。

状态过渡以 120ms / 200ms 为主，任务插入沿用 320ms。减少动态效果偏好会关闭或极大缩短动画与过渡。侧车示例直接使用 CSS 变量并提供浅色回退值，可在独立 Shadow DOM 中渲染；示例文案仅演示形态，不代表实际行情。

## Do's and Don'ts

### Do:

- Do 使用前置 token 与现有 CSS 语义变量，并同步检查浅色、深色状态。
- Do 给表单保留可见标签；为键盘焦点、选中状态和禁用状态提供现有反馈。
- Do 在数值附近保留日期、来源和缺失说明，涨跌同时使用符号或文字。
- Do 使用既有 SVG 图标路径，图标按钮提供可访问名称。
- Do 在窄屏维持 DOM 阅读顺序，并让按钮和主要输入达到现有触控尺寸。

### Don't:

- Don't 将缺失行情显示成零，或用已确认状态的颜色掩盖未知状态；使用中性色和明确文字。
- Don't 用行情红绿替代主要操作蓝色；行情含义与业务反馈各用对应角色。
- Don't 为新页面单独引入字体、主色或导航结构；沿用本工作台系统。
- Don't 把局部遗留差异扩展成新组件规则。
