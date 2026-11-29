"""列出固定基线及工作区各层改动，避免空提交 diff 掩盖未提交代码。"""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def collect_scope(root=ROOT, base="origin/main", *, exact=False):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.PIPE,
                                       timeout=15).decode("utf-8")

    def resolve(ref):
        return git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").strip()

    def diff(*args):
        fields = git("diff", "--name-status", "--no-renames", "-z", *args, "--").split("\0")[:-1]
        return [{"status": fields[i], "path": fields[i + 1]} for i in range(0, len(fields), 2)]

    head, target = resolve("HEAD"), resolve(base)
    baseline = target if exact else git("merge-base", head, target).strip()
    status_before = git("status", "--porcelain=v1", "-z", "--untracked-files=all")
    layers = {"committed": diff(baseline, head), "staged": diff("--cached", head),
              "unstaged": diff(),
              "untracked": [{"status": "?", "path": name} for name in
                            git("ls-files", "--others", "--exclude-standard", "-z").split("\0") if name]}
    if head != resolve("HEAD") or status_before != git("status", "--porcelain=v1", "-z", "--untracked-files=all"):
        raise ValueError("审查范围采集期间 HEAD 或工作区状态改变，请冻结改动后重试")
    dirty = any(layers[key] for key in ("staged", "unstaged", "untracked"))
    return {"schema_version": 1, "base_ref": base, "base_commit": target, "baseline": baseline,
            "baseline_mode": "exact" if exact else "merge-base", "head": head,
            "layers": layers, "has_changes": any(layers.values()), "dirty": dirty,
            "review_files": sorted({item["path"] for items in layers.values() for item in items}),
            "warnings": ["提交间 diff 为空，但工作区有改动，须审查工作区各层及新文件"]
            if dirty and not layers["committed"] else []}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="origin/main", help="目标分支或固定提交；调用前自行 fetch")
    parser.add_argument("--exact", action="store_true", help="直接以指定提交为基线，默认取 merge-base")
    parser.add_argument("--output", type=Path, help="另存为新的 JSON 文件；默认仅输出")
    args = parser.parse_args(argv)
    try:
        report = collect_scope(base=args.base, exact=args.exact)
        data = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(data)
        print(data, end="")
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"无法确认审查范围：{error}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
