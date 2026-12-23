"""检查暂存区或指定提交的行数及中文标题。"""
import argparse
import re
import subprocess
from pathlib import Path


def git(*args):
    return subprocess.check_output(["git", *args]).decode("utf-8")


def validate(message, stats):
    if not re.search(r"[一-龥]", message.partition("\n")[0]):
        raise SystemExit("提交标题须包含中文描述")
    total = 0
    for line in stats.splitlines():
        added, removed, _ = line.split("\t", 2)
        if "-" in (added, removed):
            raise SystemExit("不能统计二进制文件，请移出暂存区")
        total += int(added) + int(removed)
    if total > 1000:
        raise SystemExit(f"本次变更 {total} 行，超过 1000 行，请按功能拆分")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--message", type=Path)
    parser.add_argument("--commit")
    args = parser.parse_args()
    if args.commit:
        validate(git("show", "-s", "--format=%s", args.commit),
                 git("diff-tree", "--root", "--no-commit-id", "-r", "--numstat",
                     "--no-renames", args.commit))
    else:
        validate(args.message.read_text(encoding="utf-8"),
                 git("diff", "--cached", "--numstat", "--no-renames"))
