# 开发与验收入口

在项目根目录执行命令。离线检查、真实服务验收分别使用适合的 Python 环境。

## 统一检查

Windows PowerShell 首次准备轻量环境：

```powershell
python -m venv .sandcastle/logs/check-venv
& '.sandcastle/logs/check-venv/Scripts/python.exe' -m pip install -r requirements-check.txt
npm ci
node node_modules/@playwright/test/cli.js install --only-shell chromium
& '.sandcastle/logs/check-venv/Scripts/python.exe' scripts/check.py
```

Python、Node 依赖和浏览器已准备好时直接执行最后一条；锁文件更新后重新安装依赖与对应浏览器。使用 Node.js 22 或兼容的本机版本。激活环境后也可执行 `npm run check`。

WSL/Linux 在 Linux 文件系统准备环境，避免 Windows 挂载盘的虚拟环境权限与链接问题：

```bash
python3 -m venv /tmp/shopkeeper-check-venv
/tmp/shopkeeper-check-venv/bin/python -m pip install -r requirements-check.txt
npm ci
node node_modules/@playwright/test/cli.js install --with-deps --only-shell chromium
/tmp/shopkeeper-check-venv/bin/python scripts/check.py
```

检查范围由 `scripts/check.py` 定义：Python 致命语法/名称问题、Git 空白错误、前端 JavaScript 语法、Chromium 页面行为，以及 Python 离线回归。首次失败即返回非零退出码。该入口关闭自动任务、禁用 dotenv 和真实集成开关，使用轻量依赖且禁用模型下载；测试服务仅在随机本机端口启动。真实集成用例默认跳过，不能计入通过数。

前端测试位于 `tests/front/`，单独运行 `npm run test:front`。它加载真实 HTML/模块，在 HTTP 边界提供固定响应；切换日期、跨屏宽和请求失败均通过页面操作验证，不连接真实行情、模型、数据库或 8001/8002 服务。所有未声明的请求被阻止，失败截图与 trace 保存到 `.sandcastle/logs/playwright/`。依赖及浏览器在准备阶段下载，检查阶段不自动安装或跳过缺失依赖。

`.github/workflows/check.yml` 在 push/PR 时使用同一入口。工作流本地检查通过与 GitHub 实际运行通过分别记录。新增离线测试目录时更新检查入口；验收脚本的来源记录接线由 `tests/tooling` 自动核对。

## 审查范围

开始代码审查或生成 PR 证据时，先更新目标分支引用，再记录范围：

```powershell
git fetch origin
& '.sandcastle/logs/check-venv/Scripts/python.exe' -X utf8 scripts/review_scope.py --base origin/main
```

清单记录目标提交、实际 merge-base、HEAD，以及 committed / staged / unstaged / untracked 四层文件。`--base <commit> --exact` 用于“从指定提交起”的审查；默认分支比较使用 merge-base，避免把目标分支的独立更新算入改动。工具本身不访问远端，分支引用新鲜度由前一步 fetch 保证；基线不存在或无法解析时返回失败。

以 `review_files` 为审查清单，分别读取 `git diff <baseline> HEAD`、`git diff --cached HEAD`、`git diff` 和未跟踪文件内容。提交 diff 为空且工作区有改动时工具会提示，不能据此给出“无改动”结论。重命名按旧路径删除、新路径新增列出，路径含空格或中文仍完整保存。范围清单只记录路径；检查期间保持工作区稳定，修改后重新生成。

## 前端验收与截图

页面动作探测在 `tests/front/support/offline.mjs` 的受控 browser context 中进行：导航前安装路由、关闭 service worker，明确声明的接口使用 `route.fulfill`，其他 HTTP 和 WebSocket 请求全部阻止；结束时调用 `assertClean()`，未声明请求会让验收失败。此约束仅作用于该 context，不等同于整台机器断网。已有浏览器回归与截图入口共用这套夹具，`isolation.spec.mjs` 通过本机临时接收端验证请求未到达服务。

真实数据预览仅做只读截图；会自动点击主按钮的工具（例如 Impeccable `first-viewport --action`）应使用上述隔离环境。工具若不能复用受控 context，改用项目内截图入口和 Playwright 行为用例。对动作做测试时新增明确的接口响应，不将请求转发到真实服务。

验收按此次改动涉及的状态选用例：

| 改动涉及 | 应观察的用户结果 |
| --- | --- |
| 折叠区、抽屉或反馈区域搬移 | 收起后触发失败，错误文字实际可见；关闭后焦点回到触发控件 |
| 提交、重试或刷新 | 失败保留用户输入；重试恢复可用；刷新不覆盖尚未保存的内容 |
| 异步数据与布局切换 | 过期请求不覆盖新状态；切换日期/屏宽后保留正确来源和展开状态 |

先复现缺陷再修复，断言可见性、输入和操作结果。复盘反馈回归见 `tests/front/workspace.spec.mjs` 的“折叠复盘输入区后”用例。审查结论说明覆盖的页面、状态与视口；静止截图及局部视觉复核不能扩展为全业务状态通过。

浏览器工具只做一次能力探测：`Get-Command agent-browser -ErrorAction SilentlyContinue`。可用时按技能加载匹配版本的用法；不可用时直接使用本项目锁定的 Playwright。浏览器缺失则按“统一检查”准备环境，不在验收中临时安装依赖。

## PR 证据

依赖就绪、代码修改完成后执行：

```powershell
& '.sandcastle/logs/check-venv/Scripts/python.exe' -X utf8 scripts/evidence.py --base origin/main --screenshots
```

该入口调用既有 `scripts/check.py`，通过后才截图。默认新建 `.sandcastle/logs/evidence/<UTC时间>/`；`--output <新目录>` 指定位置，已有目录会被拒绝以保留旧证据。省略 `--screenshots` 可用于无 UI 改动的交付。

- `review-scope.json`：本轮审查范围。
- `check.log` 与 `report.json`：实际退出码、起止源码散列与 `source_unchanged`；本地检查失败或源码改变均返回非零。
- `screenshots/manifest.json` 与 PNG：六页桌面、手机、深色静止状态，记录视口、主题、文件 SHA256；数据来源标为 `synthetic-http-fixtures`。加载状态确认完成后才截图，不触发业务按钮。

报告通过后还需人工检查截图，选择与改动有关的页面/状态作为 PR 附图。报告仅证明本地离线检查，`github_ci` 保持 `not_checked`。PR 正文说明变化、测试通过/跳过数、证据对应提交与源码散列、回退方式；截图选集连同来源说明提交到 `docs/design/screenshots/<本轮目录>/`，发布后核对图片可访问。截图来源及范围的既有例子见 [UI 改版验收](../design/ui-refresh-validation-2026-11-29.md) 与 [截图证据](../design/screenshots/ui-refresh-2026-11-29/README.md)。设计规则见 [DESIGN.md](../../DESIGN.md)。

已授权推送/创建 PR 时，交付完成还要求实际 GitHub CI 对应当前提交：

```powershell
git rev-parse HEAD
gh pr view <PR号> --json headRefOid,baseRefName,statusCheckRollup
gh run list --commit <HEAD完整SHA> --json databaseId,event,headSha,status,conclusion,url
gh run view <run-id> --json headSha,event,status,conclusion,jobs,url
```

对比本地 HEAD、PR headRefOid 和 run 的 headSha；核对实际工作流及 job 结论，尚未结束则继续查看，失败则修复后核对新提交。没有运行、旧提交通过或仅本地通过均不能表述为远端 CI 通过；测试计数依据该次运行日志。功能证据与发布状态分别记录，后续改动使旧证据只代表旧版本。

## 真实验收与来源记录

本机已配置模型的环境是 `.sandcastle/logs/host-check-venv/Scripts/python.exe`，配置保留在 `knowledge/.env`。轻量环境不包含完整向量模型。WSL 使用自己的环境；若提供 `AFK_STORAGE_PYTHON`，该环境仅用于既有存储探针，不向其中安装依赖。真实验收使用独立 `AFK_TEST_DB_NAME` 和本轮随机集合，确认 worker 停止后再清理。恢复验收及实际交易日观察见 [自动任务验证](../scheduled-operations-validation.md)。

所有 `scripts/verify_*.py` 在验收开始/结束采集 `provenance`：HEAD、Python 版本、逐文件 SHA256、整体 SHA256、起止时间和 `source_unchanged`。范围是 Git 可见的 `knowledge/`、`scripts/`、`tests/`、`.github/` 及根目录依赖/检查配置，包含未提交和未忽略的新文件；排除 `.env`、`.env.*`、字节码、日志和结果文档。报告只保存文件名与散列。

验收期间冻结代码。起止代码或 HEAD 不同、Git 信息不可读，均取消整体验收通过标志，并保留已执行检查与 `changed_files`。允许稳定的未提交工作区；报告须同时引用 commit 与整体散列。此记录不锁定环境变量、模型、数据库内容或全部传递依赖，也不能检测改动后又恢复的中间状态。结束后继续修改代码，旧报告仅代表原散列对应版本。

## 本机服务管理

在安装了应用依赖（包含 psutil）的环境执行：

```powershell
& '.sandcastle/logs/host-check-venv/Scripts/python.exe' scripts/service.py start query
& '.sandcastle/logs/host-check-venv/Scripts/python.exe' scripts/service.py status query
& '.sandcastle/logs/host-check-venv/Scripts/python.exe' scripts/service.py stop query
```

将 `query` 换成 `import` 管理导入服务。默认查询端口 8001、导入端口 8000；`--port` 指定其他端口，`start ... --no-schedules` 用于显式禁用自动任务。已运行实例的 `start` 返回其状态，改变启动参数需要先停止再启动。

状态包含当前 PID、任务下次运行时间、端口与源码是否变化。`running` 代表服务启动完成，不代表模型或存储可用。日志与状态放在被 Git 忽略的 `.sandcastle/logs/services/`；停止后仍保留日志和清理结果，清理失败返回非零退出码。

工具核对进程启动时间、命令和控制接口，只管理由它启动的实例。已有前台 uvicorn 或其他监听者显示 `unmanaged_port_in_use`；保持原启动方式停止它，端口空闲后才可切换。`stop` 请求正常关闭，30 秒仍未退出时返回失败并保留现场，可继续查看状态与日志。脚本不配置开机自启、不阻止睡眠。实际使用步骤见 [个人使用指南](../personal-use-guide.md)。

## 搜索与局部读取

先定位文件和命中位置，再读需要的片段；文件类型交给 rg 的 `-g`，避免将 `docs/*` 作为 Windows 字面路径：

```powershell
rg --files docs scripts knowledge
rg -n 'RuntimeConfig|QueryRuntime' knowledge scripts -g '*.py'
rg -n '验收|调度' docs -g '*.md'
Get-Content -LiteralPath 'scripts/service.py' | Select-Object -Skip 60 -First 50
```

独立搜索可同批执行；根据结果选择下次读取范围。输出截断时缩小目录、匹配条件或行数，再读取缺失片段。
