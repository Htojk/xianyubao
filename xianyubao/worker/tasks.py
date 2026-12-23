import json
import os
import sys
from pathlib import Path

for key in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING"):
    os.environ[key] = "false"

from ..adapters.browser import Browser
from ..adapters.jobs import Jobs
from ..workflow.steps import advance


def main():
    jobs = Jobs(Path(os.environ["LOCALAPPDATA"]) / "XianhuoTai")
    browser = Browser(jobs.root)
    try:
        for line in sys.stdin.buffer:
            message = ""
            try:
                req = json.loads(line)
                jobs.sync()
                if req.get("action") == "login1688":
                    browser.login()
                    message = "已打开 1688 官方登录入口，可能跳转至淘宝。登录后点击「打开商品」重新载入，再核对商品。"
                elif req.get("action") == "loginGoofish":
                    browser.login_goofish()
                    message = "已打开闲鱼，请在专用窗口完成登录。若已登录，请核对当前账号。"
                elif "id" in req:
                    job = next((j for j in jobs.all() if j["id"] == req["id"]), None)
                    if not job or job["rev"] != req.get("rev"):
                        raise ValueError("请刷新任务")
                    advance(job, req, browser, jobs)
            except ValueError as exc:
                message = str(exc)
            except Exception as exc:
                message = f"{type(exc).__name__}：请检查浏览器、页面或数据目录，当前步骤未确认"
            print(json.dumps(dict(jobs=jobs.all(), message=message)), flush=True)
    finally:
        browser.close()
        jobs.db.close()


if __name__ == "__main__":
    main()
