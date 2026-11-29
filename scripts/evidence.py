"""运行既有离线检查并保存日志、审查范围、源码来源及可选的隔离截图。"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

if __package__:
    from .acceptance_report import begin_report, finish_report
    from .review_scope import collect_scope
else:
    from acceptance_report import begin_report, finish_report
    from review_scope import collect_scope

ROOT = Path(__file__).resolve().parents[1]


def run_logged(command, root, log):
    environment = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    with log.open("x", encoding="utf-8") as output:
        output.write(json.dumps(command, ensure_ascii=False) + "\n")
        output.flush()
        with subprocess.Popen(command, cwd=root, env=environment, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace") as process:
            try:
                for line in process.stdout:
                    output.write(line)
                    output.flush()
                    print(line, end="", flush=True)
                return process.wait()
            except BaseException:
                process.terminate()
                process.wait()
                raise


def run_evidence(output, *, root=ROOT, base="origin/main", exact=False, screenshots=False):
    root, output = Path(root).resolve(), Path(output).resolve()
    # New directories keep earlier evidence intact and prevent a failed run reusing old screenshots.
    output.mkdir(parents=True, exist_ok=False)
    report = begin_report({"schema_version": 1, "passed": False, "scope": "local-offline",
                           "steps": [], "github_ci": "not_checked"}, root=root)
    try:
        scope = collect_scope(root, base, exact=exact)
        (output / "review-scope.json").write_text(json.dumps(scope, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if "error_code" in report["provenance"]["start"]:
            raise ValueError("无法记录起始源码版本")
        commands = [("check", [sys.executable, "-X", "utf8", str(root / "scripts/check.py")])]
        if screenshots:
            node = shutil.which("node")
            if node is None:
                raise ValueError("截图需要已安装的 Node.js 与 Playwright Chromium")
            commands.append(("screenshots", [node, str(root / "scripts/capture_front.mjs"),
                                             "--output", str(output / "screenshots")]))
        for name, command in commands:
            result = run_logged(command, root, output / f"{name}.log")
            report["steps"].append({"name": name, "command": command, "exit_code": result, "log": f"{name}.log"})
            if result:
                break
        else:
            if screenshots:
                report["screenshots"] = json.loads((output / "screenshots/manifest.json").read_text(encoding="utf-8"))
            report["passed"] = True
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        report["error"] = str(error)
    except KeyboardInterrupt:
        report["error"] = "interrupted"
    finally:
        finish_report(report, root=root)
        (output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".sandcastle/logs/evidence" /
                        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"), help="必须为尚不存在的目录")
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--exact", action="store_true")
    parser.add_argument("--screenshots", action="store_true", help="附六页桌面、手机、深色主题的离线夹具截图")
    args = parser.parse_args(argv)
    try:
        report = run_evidence(args.output, base=args.base, exact=args.exact, screenshots=args.screenshots)
    except OSError as error:
        print(f"无法创建证据目录：{error}", file=sys.stderr)
        return 2
    print(f"证据：{args.output.resolve() / 'report.json'}；本地通过：{report['passed']}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
