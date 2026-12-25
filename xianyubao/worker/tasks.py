import json
import os
import sys
from queue import Empty, Queue
from threading import Thread
from pathlib import Path

for key in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING"):
    os.environ[key] = "false"

from ..adapters.browser import Browser
from ..adapters.model import Model
from ..adapters.jobs import Jobs
from ..workflow.steps import advance
from ..workflow.agent import Agent


def commands(browser):
    # Only stdin may cross threads. Playwright's sync dispatcher belongs to
    # this thread and must keep draining events while a human browses.
    incoming=Queue()
    def read():
        try:
            for line in sys.stdin.buffer:
                incoming.put(line)
        finally:
            incoming.put(None)
    Thread(target=read,daemon=True).start()
    while True:
        if browser.ctx and browser.ctx.pages:
            from playwright.sync_api import Error
            try:
                line=incoming.get_nowait()
            except Empty:
                try:
                    browser.ctx.pages[0].wait_for_timeout(100)
                except Error:
                    if not browser.ctx.browser or not browser.ctx.browser.is_connected():
                        browser.close()
                continue
        else:
            line=incoming.get()
        if line is None:
            return
        yield line


def main():
    jobs = Jobs(Path(os.environ["LOCALAPPDATA"]) / "XianhuoTai")
    browser = Browser(jobs.root)
    if sys.platform=="win32" and os.getenv("XIANYUBAO_EMBED")=="1":
        browser.window_ready=lambda hwnd: print(json.dumps(dict(window=hwnd)),flush=True)
    model=Model(jobs.root)
    def progress(key,n):
        print(json.dumps(dict(progress=n,key=key,jobs=jobs.all())),flush=True)
    agent=Agent(jobs,browser,model,progress)
    try:
        for line in commands(browser):
            message = ""
            req = {}
            extra = {}
            try:
                req = json.loads(line)
                if req.get("action")=="seller_poll":
                    from ..workflow.reconcile import reconcile
                    try:
                        saved=reconcile(agent)
                        print(json.dumps(dict(poll=True,jobs=jobs.all() if saved else [])),flush=True)
                    except Exception as exc:
                        print(json.dumps(dict(poll=True,jobs=[],warning=str(exc) if isinstance(exc,ValueError)
                                              else "自动核验未完成，可在发布确认重试")),flush=True)
                    continue
                jobs.sync()
                if req.get("action") in ("save","test"):
                    extra["model_notice"]=True
                    model.configure(req)
                    extra["config"]=model.public()
                    message="已保存，密钥由 Windows 当前用户加密保护。"
                    if req["action"]=="test":
                        reply=model.ask('只返回 {"ok":true}',{})
                        if reply is None or reply.get("ok") is not True:
                            raise ValueError("设置已保存。请先启用模型并确认支持 JSON 输出")
                        message="设置已保存，模型连接测试通过。"
                elif not req:
                    extra["config"]=model.public()
                elif req.get("action")=="start_current":
                    from ..workflow.current_offer import import_current
                    key=import_current(agent,req.get("caption",""))
                    extra["focus"]=key
                    print(json.dumps(dict(offer_selected=key,jobs=jobs.all())),flush=True)
                    if agent.find(key)["step"]==2:
                        agent.run(key)
                    else:
                        extra["existing"]=True
                elif req.get("action") == "login1688":
                    browser.login()
                    message = "已打开 1688 官方登录入口，可能跳转至淘宝。登录后点击「打开商品」重新载入，再核对商品。"
                elif req.get("action")=="seller_login":
                    from ..adapters.seller import open_seller
                    open_seller(browser)
                    message="已进入闲鱼商品发布页，请核对卖家账号。"
                elif req.get("action")=="seller_verify":
                    from ..workflow.reconcile import reconcile
                    job=agent.find(req["id"])
                    if job["rev"]!=req["rev"]:
                        raise ValueError("请刷新任务")
                    if not reconcile(agent,job["id"]):
                        if job["step"]==10:
                            agent.run(job["id"],req)
                        message="未找到唯一匹配的在售商品，请核对工作台，稍后重试。"
                elif req.get("action")=="seller_description":
                    from ..adapters.seller import repair_description
                    job=agent.find(req["id"])
                    if job["rev"]!=req["rev"] or not job.get("seller") or job["step"]!=10:
                        raise ValueError("表单已变化，请刷新")
                    repair_description(browser,job)
                    message="宝贝描述已核对。请检查工作台其他必填项。"
                elif req.get("action")=="seller_focus":
                    page=browser.pages.get("seller:"+req["id"])
                    if not page or page.is_closed():
                        raise ValueError("原表单已关闭。如确定未发布，请解除填写记录后重新填写")
                    page.bring_to_front()
                elif req.get("action")=="seller_fill":
                    from ..workflow.seller import prepare_forms
                    prepare_forms(agent,req)
                elif req.get("action") == "loginGoofish":
                    browser.login_goofish()
                    message = "已打开闲鱼，请在专用窗口完成登录。若已登录，请核对当前账号。"
                elif req.get("action")=="remove":
                    jobs.remove(req["root"],req["versions"])
                elif req.get("action")=="start":
                    for key in req["ids"]:
                        if agent.find(key)["step"]==2:
                            agent.run(key)
                elif "id" in req:
                    job = next((j for j in jobs.all() if j["id"] == req["id"]), None)
                    if not job or job["rev"] != req.get("rev"):
                        raise ValueError("请刷新任务")
                    if 11<=job["step"]<=14 and req.get("action")!="local_draft":
                        raise ValueError("当前版本仅制作本地草稿，发布流程暂停")
                    if 11<=job["step"]<=15 and not job.get("auto"):
                        raise ValueError("旧任务已暂停发布")
                    if not job.get("auto") and job["step"]==10 and req.get("confirm"):
                        from ..domain.copy import review
                        jobs.save(dict(job,draft=review(job,req["text"])))
                    elif job.get("auto") or req.get("action")=="auto":
                        agent.run(job["id"],req)
                    else:
                        advance(job, req, browser, jobs)
            except ValueError as exc:
                message = str(exc)
            except Exception as exc:
                message = f"{type(exc).__name__}：请检查浏览器、页面或数据目录，当前步骤未确认"
            print(json.dumps(dict(jobs=jobs.all(), archived=jobs.archived(), message=message,**extra)), flush=True)
    finally:
        browser.close()
        jobs.db.close()


if __name__ == "__main__":
    main()
