"""Frozen desktop and QProcess entry points."""
import multiprocessing
import os
from pathlib import Path
import sys


def main():
    multiprocessing.freeze_support()
    root = Path(sys._MEIPASS)
    os.environ["XIANYUBAO_CHROMIUM"] = str(root / "chromium" / "chrome.exe")
    if sys.argv[1:2] in (["--ingest"], ["--tasks"]):
        if sys.stdin is None:
            sys.stdin = open(0, encoding="utf-8", closefd=False)
        if sys.stdout is None:
            sys.stdout = open(1, "w", encoding="utf-8", closefd=False)
        if sys.stderr is None:
            sys.stderr = open(2, "w", encoding="utf-8", closefd=False)
        role = sys.argv.pop(1)
        if role == "--ingest":
            from xianyubao.worker.ingest import main as start
        else:
            from xianyubao.worker.tasks import main as start
    else:
        from xianyubao.ui.import_window import main as start
    start()


if __name__ == "__main__":
    main()
