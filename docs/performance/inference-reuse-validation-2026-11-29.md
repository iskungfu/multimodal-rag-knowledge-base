# CPU 重复推理修复与引用选择提速

日期：2026-11-29（Asia/Shanghai）。前置证据见 [延迟诊断](rag-latency-diagnosis-2026-11-29.md)。本轮执行用户确认的三个测试边界：向量客户端、重排客户端、真实 `/query`。

## 改动

- `AIClients` 在创建 CPU 客户端时接入 `knowledge/utils/clients/inference.py`。只复用同一次公开调用中首个成功试算与紧接着正式计算之间、全部张量及参数相同的结果；调用结束或异常退出时清空。没有跨请求缓存，没有改动模型权重、分词、512 token 上限、分数转换或检索规则。
- 保留 SDK 的批大小回退。未知 SDK 结构和非 CPU 设备沿用原客户端。训练模式或开启梯度时不复用。适配器委托原客户端的 tokenizer、维度及配置读取。
- 真实并发验收发现 Fast tokenizer 在调整截断/填充状态时抛出 `Already borrowed`。先以外部 tokenizer 独占约束复现，再为同一 CPU 客户端的完整调用加可重入锁。向量和重排各自一把锁；同一模型的并发请求排队。未承诺多用户吞吐提升。
- `EvidenceSelector` 仅对精确匹配的官方 Spark MaaS 主机与 `spark-x2.6` 添加 `thinking: {type: disabled}`。其他模型和提供商保留原请求。提示词、完整来源正文、最大输出预算、重试次数和来源校验均保留。
- SDK 文件与已运行服务没有现场打补丁。本次代码在隔离验收进程中实际执行；正在运行的旧服务需重启后才加载新代码。

## 测试与真实验收

TDD 的首条向量、重排预算测试均先在原实现失败，再通过适配器变绿。后续兼容性与 tokenizer 独占测试也先复现失败。共新增 29 项客户端回归，涵盖批量顺序、查询/文档/直接调用、缩批、参数变化、输入张量变化、异常恢复、请求隔离、并发、回退、非 CPU、元数据和梯度旁路。

新增 7 项真实 `/query` 路由的离线回归，HTTP 层使用外部模型响应夹具，向量/重排 SDK 和存储使用边界替身，保留应用的实际装配、检索、图及渲染。覆盖指定模型的思考预算、回退、不同模型/主机、伪造来源编号拒绝和其他用户资料拒绝。

实现阶段 `scripts/check.py` 返回 0：**804 项 Python 测试通过、24 项真实集成测试跳过；11 项浏览器测试通过**。Python lint、Git 空白及 JavaScript 语法检查均通过。日志：`.sandcastle/logs/performance-2026-11-29/reuse-final-check.log`。后续 PR 审查及最终离线检查见[审查记录](inference-reuse-review-2026-11-29.md)；GitHub CI 单独记录在 PR 中。

### 真实向量与重排

`scripts/verify_inference_reuse.py` 用真实工厂的回退路径构造原 SDK，再用生产适配器包装同一模型实例，对相同输入交替 A/B、B/A，各五组。计数器挂在适配器下方的 Transformer，避免把包装函数被调用的次数误认成模型执行次数。最后另外检查多批输入、公开调用方式、标准化分数和两个不同请求并发的输出。

最终数值见本轮 `embedding-final/report.json` 与 `rerank-final/report.json`；报告同时记录张量结果误差、分数顺序、底层实际执行次数及起止源码散列。最终向量五组对照：八片段中位数 **17.4982 → 9.2688 秒**，原始问题单条 **0.5224 → 0.3260 秒**。稠密/稀疏误差均为 0，稀疏键一致，底层执行次数均为 2 → 1。多批和并发输出同样完全一致。没有重导入全书，固定八片段的速度改善不能冒充整本书已测得的导入时间。

最终重排五组对照：六条固定候选中位数 **13.3433 → 6.6878 秒**，减少约 49.9%；底层执行次数为 2 → 1，分数最大误差 0、排序一致。多批、标准化开关和两个不同请求并发均通过。两轮最终模型报告与完整问答报告使用相同源码散列，均为 `source_unchanged=true`；模型测试顺序执行，未互相争用 CPU。

### 完整问答

问题、原书准备散列、六条检索候选和默认档案均与诊断基线相同。通过真实 FastAPI TestClient `/query`，实际连接本地模型、数据库与远端模型；不包含浏览器及 TCP 传输。先预热，五次顺序查询各用新会话；临时个人资料/复盘为空，公共集合只读借用，结束后所有本轮资源清理成功。

| 环节 | 诊断基线中位数（8 次，秒） | 本轮中位数（5 次，秒） |
| --- | ---: | ---: |
| 问题向量 | 0.702 | 0.432 |
| 六条候选重排 | 13.241 | 6.559 |
| 引用选择，含重试 | 14.641 | 2.608 |
| 完整请求 | 29.502 | 10.199 |

本轮完整请求：`8.916167, 10.004402, 10.198602, 10.630453, 10.264606` 秒。范围 **8.92–10.63 秒**，全部低于本次 15 秒诊断阈值。基线范围为 20.98–41.77 秒；两批并非同时随机对照，机器负载和远端服务会波动，不能归因为纯参数收益或宣称稳定 p95/SLA。

五次共五次模型调用，没有重试；普通 completion 均为 20 tokens。接口没有返回 reasoning token 明细，不能把缺失字段当作实测为零。部分后续调用报告 1664 个缓存输入 tokens，服务端缓存也是需要保留的测量条件。调用明确携带了经官方文档核对的关闭思考参数。

五次均验证：六条检索候选与基线完整对象一致；最终两条引用 ID 及顺序一致；响应内引用标记与被选文档一致；完整原文在回答中；只有公共资料；个人和复盘路由为空。独立离线回归覆盖错误用户资料和伪造编号拒绝。

## 检索质量的实际限制

**结果一致，不等于问题已经答好。** 人工检查六条候选与最终两段原文后发现：

| 问题主题 | 本轮最终来源 | 判断 |
| --- | --- | --- |
| 顺势而为 | `470750792980908224`，第 17 章 | 包含确认方向后增仓及同板块涨跌行为；部分相关，保留原有条件 |
| 耐心等待 | 最终两段没有直接论述一般交易中的等待原则 | 覆盖不足；未入选的第 20 章片段含等待公众需求，但处于特定操作情境 |
| 及时止损 | 最终两段没有直接给出亏损退出规则 | 未覆盖 |

另一条最终来源 `470750792980908268` 来自第 20 章，讨论特定委托操作、上涨途中卖出及风险承受条件，不适合当作通用止损依据。该局限在基线已经存在，本次未更换检索/重排策略来掩盖。正文仍是英文，中文查询和三个主题合并检索的质量需要单独改进；下一步应加入逐主题、跨语言的标注召回样本，并核查书名/默认档案对排名的影响，再决定查询改写或混合检索调整。

## 来源与失败记录

基线 HEAD：`88d061a2308bfdd9b4bdef41f3eaa76d99aa9445`。最终代码含未提交改动，实际来源以整体源码散列为准：`0f8d86f0bdec08f9b31d70ff0a0b7daeb8ecd8921962f2ada66088b13f85bef2`。三个最终报告均 `source_unchanged=true`。该散列按项目规则不包含 `.env.example` 或文档，开关默认值和回退说明另外保存在这些文件中。

可直接审阅的[数据选集](evidence/inference-reuse-2026-11-29/README.md)保留各轮观测值、原始报告散列和来源记录。PR 审查随后将非 CPU / 回退测试的具体类型断言改为公开接口输出与外部计算预算断言；该测试改动使整体源码散列变化，以上真实性能证据仍归属于测量时的版本。生产实现和两个测量脚本的逐文件散列未变，未因纯测试调整重复运行真实模型。

证据根目录：`.sandcastle/logs/performance-2026-11-29/`，Git 忽略。保留早期失败，未覆盖为成功：

- `embedding-production/`：加锁前五组向量及两请求并发通过，仅代表当时源码。
- `rerank-production/`：五组分数等价且实际执行减少，但并发 tokenizer 失败，整体验收为 false。
- `rerank-concurrency-red.log`：独立复现并定位 tokenizer 占用错误，未保存原始网络异常。
- `embedding-final/`、`rerank-final/`：最终代码的模型等价、速度和并发报告。
- `query-production-fast/`：最终代码的五次真实问答、完整阶段计时与清理记录。
- `provider-chat.html`、`provider-x26.html`：2026-11-29 读取的官方接口/模型文档副本。Chat 页面散列 `f4f8c1416649f5fbbfde1b5cf6753d566d490c139291a8ca3c13960a0c4eda3c`。官方说明 `thinking.type` 可取 `enabled/disabled/auto`，默认 enabled；请求主机已与本地配置做布尔比对，不输出凭据或完整配置。

官方文档位置：

```text
https://maas.xfyun.cn/doc/guide/3、API 接口/3.1 星火模型 API/3.1.1 Chat.html
https://maas.xfyun.cn/doc/guide/2、模型介绍/2.1.1 Spark-X2.6.html
```

## 复现与回退

在项目根目录执行，输出目录必须不存在。使用已有模型环境，书籍与固定候选文件是本机验收夹具，不随 Git 分发；真实问答会产生模型 API 用量。

```powershell
& '.sandcastle/logs/host-check-venv/Scripts/python.exe' -X utf8 scripts/verify_inference_reuse.py --mode embedding --output .sandcastle/logs/reuse-embedding --repeats 5
& '.sandcastle/logs/host-check-venv/Scripts/python.exe' -X utf8 scripts/verify_inference_reuse.py --mode rerank --rerank-fixture .sandcastle/logs/performance-2026-11-29/query-stages-confirm/rerank-fixture.json --output .sandcastle/logs/reuse-rerank --repeats 5
& '.sandcastle/logs/host-check-venv/Scripts/python.exe' -X utf8 scripts/diagnose_rag_latency.py --mode query --expected-fixture .sandcastle/logs/performance-2026-11-29/query-stages-confirm/rerank-fixture.json --expected-ids 470750792980908268 470750792980908224 --output .sandcastle/logs/reuse-query --repeats 5 --budget-seconds 15
```

`BGE_REUSE_CPU_PROBE=0` 恢复原 SDK 路径（包含原来的 tokenizer 并发限制）；`EVIDENCE_SELECTOR_FAST=0` 恢复引用选择的提供商默认思考行为。通过环境配置设置后，按 `scripts/service.py` 的既有服务管理方式重启相关进程；单改环境不会替换已缓存的客户端。两项改动均不迁移数据、不重建向量、不更改已有引用。

本轮查询端口 8001 的实际状态为 `unmanaged_port_in_use`，不能由 `scripts/service.py stop` 管理；按开发文档，应使用其原启动方式停止，再重新启动。此次未终止该进程，报告中的速度来自隔离验收应用，不能视为当前 8001 服务已经更新。
