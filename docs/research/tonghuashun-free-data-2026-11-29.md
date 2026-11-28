# 同花顺与免费历史行情来源核验

核验日期：2026-11-29（Asia/Shanghai）。范围：本项目所需的个股、指定交易日、不复权 OHLC 与可追溯来源；本轮只研究官方文档和上游源代码，未安装 SDK、未申请账号、未调用需要凭证的行情接口、未改动应用代码。

## 结论

同花顺**可以作为需要账号权限的正式接入候选**：iFinD 官方 `THS_HQ` 支持个股历史 OHLC、日期区间及不复权参数。但本轮未核实到“任何人注册后即可长期免费使用”的正式历史行情套餐，不能把试用、终端附带额度或网页能查看等同于免费的生产 API。[1][2]

保持现有免费来源并先校准证券范围、停牌状态及目标交易日，比仅更换 SDK 更有依据。若还需要增加独立来源，新浪日线有可检查的开源适配实现；同花顺公开网页适配目前核验到的是板块指数，不能直接替代个股历史日线。BaoStock 新增的按日期批量日线接口值得小样本验证，但本轮没有实测其返回完整度和耗时。[3][4][5]

## 同花顺三条路径的区别

| 路径 | 本轮核验事实 | 对项目的含义 |
| --- | --- | --- |
| iFinD 历史行情 | `THS_HQ` 与 HTTP `cmd_history_quotation` 支持证券代码、起止日期、OHLC；`CPS=1` 表示不复权，日频为 `Interval=D`。[1] | 能满足接口形态；账号、北交所及具体字段权限、实际返回日期仍须验证。 |
| iFinD 中的问财 | 官方 `THS_WCQuery` / `smart_stock_picking` 做自然语言条件选股，HTTP 示例同样要求 `access_token`。[1] | 是选股查询功能；没有证据表明它是无需授权的完整个股历史 OHLC 替代接口。 |
| 同花顺公开网页、AKShare 同花顺适配 | 当前 AKShare 的 `stock_board_industry_index_ths`、`stock_board_concept_index_ths` 读取 `d.10jqka.com.cn/v4/line/bk_...`，标的是行业/概念板块。行业实现执行附带 JS、生成 `v` Cookie 后访问网页端接口。[3][6] | 有 OHLC 字段也不能当作个股。网页端协议与正式 iFinD API 是不同渠道，不能推定前者具有正式 API 的授权、额度或稳定性承诺。 |

iFinD 历史行情的默认缺失处理为 `Previous`。官方说明 `Fill=Omit` 时，没有交易的日期不返回记录。因此接入时须显式选择不延用旧价的处理方式，并核验响应证券代码和日期；不能只因请求日期是目标日就认定取得了该日真实交易。[1]

### 免费、试用、价格与限制

- 当前可访问的官方 FAQ 将“免费账号”解释为**购买 iFinD 终端后附带少量接口使用量**；试用账号与正式账号允许提取的数据量相同，但可取的历史年限不同；正式账号需购买开通。[2]
- FAQ 公布单函数 QPS 10（EDB 为 5）、账号合计 20；HTTP `access_token` 有效期 7 天，`refresh_token` 到期与账号到期关联，账号权限变化需重新获取。SDK 同时只支持一台设备登录；HTTP 可绑定 20 个 IP。[2]
- FAQ 所述行情数据每周 15000 万单元格、基础数据每周 500 万单元格，以及正式账号单次上限 200 万，**不能套用为免费账号额度**；文档同时提示不同账号、函数存在差别，应查账号权限和用量。[2]
- 本轮没有获得可核验的具体采购价格、独立注册免费额度或试用期限，不给出价格估算。曾拟核对的 `/help-center/permission.html` 和 `/permission.html` 均返回 HTTP 404，故没有采用“免费版 100 万单元格/月、近五年”等未经证实的说法；这不是两份已验证官方材料之间的冲突。
- 问财公开站 `www.iwencai.com/unifiedwap/home/index` 与 `/openapi` 本轮返回 HTTP 403，未验证网页登录权益、公开 API 套餐或调用额度。可以核实的问财 API 证据仅为上述 iFinD 官方手册。[1]

若未来评估账号是否够用，应按“证券数 × 交易日数 × 字段数”估算需求，再与账号实际剩余额度比较。例如假定 6000 只证券、20 个交易日、6 个数值字段为 72 万单元格；这只是容量计算，不代表已获得相应免费套餐，也未含其他请求消耗。

## 免费渠道的实际选择

| 选择 | 已核验能力 | 尚未验证/限制 |
| --- | --- | --- |
| BaoStock 公共服务 | 官方声明免费、开源、无需注册；日线有日期、证券代码、OHLC、量额和交易状态，`adjustflag=3` 为不复权。[7][8] | 官方代码格式和证券列表文档限定沪深；本项目 ADR-0010 已记录北交所样本失败，不能外推沪深成功等于沪深京全覆盖。[8][9] |
| BaoStock 按日批量 | `query_daily_history_k_AStock(date=...)` 返回指定日股票日线，含 `adjustflag`、`tradestatus`、OHLC 等；需要完整迭代结果。官网版本记录将此功能列为 0.9.3、2026-07-10 新增。[5][7] | 本轮未调用行情 API；先验证目标日、证券类型、分页、量额单位、复权状态和超时，再判断能否减少逐股补采。它仍属于现有 BaoStock 来源。 |
| AKShare 的东方财富/腾讯封装 | 当前官方替代接口清单把 `stock_zh_a_hist_em`、`stock_zh_a_hist_sina`、`stock_zh_a_hist_tx` 放在同组；东方财富实现实际请求 `push2his.eastmoney.com/api/qt/stock/kline/get`。[4][10] | AKShare 是访问上游的代码层。换成它的东方财富/腾讯函数不会凭空增加一个独立数据供应方。 |
| AKShare 新浪日线 | `stock_zh_a_hist_sina` 支持日期区间，空 `adjust` 为不复权；上游代码明确提醒大量抓取可能封 IP。[4] | 代码存在不等于本机已成功取数；北交所、停牌、单位、日期完整性及当前可用性仍须实测。本轮未安装或调用。 |

BaoStock 官方平台介绍写明**当前交易日 17:30 完成日 K 入库**，因此把它用于 16:00 时的当天备用数据，可能发生来源尚未更新。其 `query_all_stock(day=...)` 文档也明确：当日 K 尚未更新、或给的是非交易日，可返回空集但 `error_code=0`。这是采集时点和来源状态问题，不能仅凭空集认定服务失效。[7][9]

缺失审计可使用 `query_stock_basic` 的 `type`、`status`、`ipoDate`、`outDate`，结合目标交易日 `query_all_stock` 的 `tradeStatus`；`status=0` 是退市，`tradeStatus=0` 是停牌，二者不是同一个概念。列表还可能含指数，须保留市场前缀及证券类型后再匹配。停牌日 OHLC 沿用前收且量额为零是 BaoStock 明示的数据语义，不能把这些数值解释为当日发生交易。[8][9][11]

本记录不改变 ADR-0009/0010 的来源顺序。通达信/Pytdx 未在本轮验证，故不列为已经可用的替换方案。349 项缺失的实际分类见[本轮缺失诊断记录](market-gap-status-2026-11-29.md)，本记录不凭来源文档推断具体股票状态。

## 来源与核验方式

网页搜索工具本轮连续返回空内容；随后直接读取官方站 HTML、官方 SPA 自己使用的只读文档端点，并通过 GitHub MCP 读取作者仓库。BaoStock 文档使用只读 `POST /helpdocs/api/markdown/<文件名>`、JSON `{}` 获取；下列链接为可打开的官方页面。API 手册的示例只作为接口规范，没有作为行情实测结果。

1. [同花顺 iFinD 官方产品手册](https://quantapi.10jqka.com.cn/gwstatic/static/ds_web/quantapi-web/help-center/manual.html)：`THS_HQ`、`THS_WCQuery`、HTTP 鉴权、复权与缺失处理。
2. [同花顺 iFinD 官方 FAQ](https://quantapi.10jqka.com.cn/gwstatic/static/ds_web/quantapi-web/help-center/faq.html)：账号定义、额度、频率、登录及 token 限制。
3. [AKShare 同花顺行业板块源码](https://github.com/akfamily/akshare/blob/2864afc111ae6ffdbfd64673f4ba649af5a96926/akshare/stock/board/stock_board_industry_ths.py)：核验到的 `bk_` 历史指数接口及网页请求机制。
4. [AKShare 新浪个股历史源码](https://github.com/akfamily/akshare/blob/2864afc111ae6ffdbfd64673f4ba649af5a96926/akshare/stock/quote/stock_zh_a_sina.py)：日线参数及批量访问提示。
5. [BaoStock 每日更新文档](https://www.baostock.com/mainContent?file=DailyUpdates.md)：`query_daily_history_k_AStock`。
6. [AKShare 同花顺概念板块源码](https://github.com/akfamily/akshare/blob/2864afc111ae6ffdbfd64673f4ba649af5a96926/akshare/stock/board/stock_board_concept_ths.py)：`stock_board_concept_index_ths`。
7. [BaoStock 官方平台介绍](https://www.baostock.com/mainContent?file=home.md)：免费范围、数据更新时点、版本记录。
8. [BaoStock A 股 K 线文档](https://www.baostock.com/mainContent?file=stockKData.md)：市场代码、字段、单位、复权与停牌语义。
9. [BaoStock 证券元信息](https://www.baostock.com/mainContent?file=StockBasicInfoAPI.md)：交易日、`query_all_stock` 范围与交易状态。
10. [AKShare 东方财富历史源码](https://github.com/akfamily/akshare/blob/2864afc111ae6ffdbfd64673f4ba649af5a96926/akshare/stock/quote/stock_hist_em.py)及[官方替代接口清单](https://github.com/akfamily/akshare/blob/2864afc111ae6ffdbfd64673f4ba649af5a96926/scripts/registry_alternatives.json)。
11. [BaoStock 证券基本资料](https://www.baostock.com/mainContent?file=stockBasic.md)：证券类型、上市/退市状态及日期。
