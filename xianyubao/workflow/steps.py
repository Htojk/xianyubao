from langgraph.graph import StateGraph, START, END
from .graphs import IMPORT, LISTING


def advance(job, data, browser, jobs):
    n = job["step"]
    names = IMPORT + LISTING
    if not 2 <= n <= len(names):
        raise ValueError("已完成任务不能重复执行")

    def run(state):
        current = state.copy()
        if n == 3 and not data["confirm"]:
            browser.open(current["url"])
            return current
        if n == 2:
            if not browser.session(current["url"], data.get("confirm")):
                return current
        elif n == 3:
            from ..adapters.source import collect
            current["snapshot"] = collect(browser, current["url"])
        elif n == 4:
            from ..domain.variants import group
            current.update(group(data["text"]))
        elif n == 5:
            if not data["confirm"]:
                return dict(current, step=4)
            return dict(current, step=0)
        elif n == 6:
            from ..adapters.photos import prepare
            current["images"] = prepare(data["text"], browser, jobs.root / "images")
        elif n == 7:
            from ..domain.cost import costs
            current["costs"] = costs(data["text"])
            current["terms"] = data["text"]
        elif n == 8:
            from ..domain.quotes import quote
            if not data["confirm"]:
                return dict(current, step=7)
            current["prices"] = quote(current["costs"],data["text"])
        elif n == 9:
            from ..domain.copy import compose
            current["draft"] = compose(current)
            old = current.get("previous","").strip().split("\n\n")
            if len(old)==4:
                old[2] = current["draft"].split("\n\n")[2]
                current["draft"] = "\n\n".join(old)
        elif n == 10:
            from ..domain.copy import review
            if not data["confirm"]:
                return dict(current,step=6,previous=data["text"])
            current["draft"] = review(current,data["text"])
        elif n == 11:
            from ..adapters.source import collect
            if not data["confirm"]:
                return dict(current,step=10)
            url = current["url"]
            if not browser.pages.get(url) or browser.pages[url].is_closed() or not current.get("recheck"):
                browser.open(url)
                return dict(current,recheck=True)
            latest = collect(browser,url)
            if latest["evidence"] != current["snapshot"]["evidence"] or latest["title"] != current["snapshot"]["title"]:
                return dict(current,step=7,snapshot=latest,recheck=False,previous=current["draft"])
            if data["text"].strip() != "已核对":
                raise ValueError("请对照页面核实规格、库存、运费与价格后输入 已核对")
            current["recheck"] = False
        elif n == 12:
            from ..adapters.publish import form
            if any(j["step"] in (15,16,17) for j in jobs.all()):
                raise ValueError("请先核验上一条发布结果，再准备新表单")
            url = "https://www.goofish.com/publish"
            page = browser.pages.get(url)
            if (page and not page.is_closed() and page.url.split("?")[0].rstrip("/")==url
                    and getattr(browser,"owner",None)!=current["id"]):
                raise ValueError("另一任务仍在编辑，请先处理或关闭原发布页")
            if not data["confirm"]:
                browser.open(url)
                browser.owner = current["id"]
                return current
            form(browser,current,True)
        elif n == 13:
            from ..adapters.publish import form, approve
            if not data["confirm"]:
                return dict(current,step=12)
            page = form(browser,current)
            current.update(approve(page,data["text"]))
        elif n == 14:
            from ..adapters.publish import form, approve
            import time, uuid
            if not data["confirm"] or time.time()-current["approved_at"]>300:
                return dict(current,step=12)
            approve(form(browser,current),current["account"])
            current["attempt"] = uuid.uuid4().hex
        elif n == 15:
            if not current.get("attempt"):
                raise ValueError("缺少发布意图")
            current["outcome"]="unknown"
        elif n == 16:
            from ..adapters.publish import candidates
            current["candidates"] = candidates(browser,current)
        elif n == 17:
            from ..domain.item import item_id, confirm_item
            item = item_id(data["text"])
            url = "https://www.goofish.com/item?id="+item
            if not data["confirm"]:
                browser.open(url)
                return current
            page = browser.pages.get(url)
            if not page or page.is_closed() or item_id(page.url)!=item:
                raise ValueError("请先打开对应详情核对")
            confirm_item(current,browser.check(page,"goofish.com"))
            current.update(item=item,listing=url,outcome="confirmed")
        elif n == 18:
            if current.get("outcome")!="confirmed":
                raise ValueError("尚未核实")
        else:
            raise ValueError("此节点尚未开放")
        current["step"] += 1
        return current

    graph = StateGraph(dict)
    # Each UI command authorizes one business step. The revision is committed
    # before returning to the desktop, including conditional returns for edits.
    def checkpoint(result):
        if result != job:
            jobs.save(result)
        return result

    graph.add_node("persist_step", checkpoint)
    graph.add_edge("persist_step", END)
    routes = {}
    for step in (range(2, 6) if n < 6 else range(6, 19)):
        name = names[step - 1]
        routes[step] = name
        graph.add_node(name, run)
        graph.add_edge(name, "persist_step")
    graph.add_conditional_edges(START, lambda state: state["step"], routes)
    graph.compile().invoke(job)
