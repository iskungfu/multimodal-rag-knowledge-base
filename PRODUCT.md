# 掌柜智脑

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

面向个人投资者。电脑优先、手机兼容，主要用于收盘后查看市场、核对策略和记录交易判断。依据：docs/design/investment-overview.md 和 docs/personal-use-guide.md。

## Product Purpose

把已保存的 A 股收盘行情、个人策略、公共知识和交易复盘组织为可追溯的个人投资工作台。回答及摘要保留来源和日期，辅助用户独立判断。

## Capabilities and Constraints

- 本轮用户确认全站统一：首页、问答、复盘、摘要、导入和设置；用户委托选择完整样板并照此实施。
- 保留现有 FastAPI 服务、原生 HTML/CSS/JavaScript 模块和所有接口。六个页面共享导航、主题与控件规范。
- 默认浅色，支持深色；电脑优先并兼容手机，沿用已确认产品要求。
- 查询和导入使用各自服务；跨页面链接必须保留服务端口映射。
- 展示收盘行情，不宣称实时行情。缺失不补零，未知证券状态不得伪装成已核实。
- 关注股票不是持仓，没有资产收益、券商交易、多用户权限或自动交易功能。
- 修改界面不得自动执行生成摘要、补采、导入、保存偏好或发送问答。

## Evidence on Hand

- docs/design/investment-overview.md：已确认信息架构和行情边界。
- docs/personal-use-guide.md：个人使用流程。
- knowledge/front/：六个现有业务页面及功能。
- tests/front/overview.spec.mjs：日期切换、改变屏宽及请求失败的浏览器行为回归。

## Product Principles

1. 每个数值有日期和来源，缺失与已知状态清晰分开。
2. 浏览与执行分开，用户明确操作才触发业务写入。
3. 各页面使用一致的导航、输入、反馈与主题语义。
4. 实际行情、策略、复盘和摘要是内容；界面不增加虚构资产或收益。
