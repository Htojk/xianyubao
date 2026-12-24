"""N11–N13 side path from saved N10 drafts, with no edge to submission."""
from langgraph.graph import StateGraph, START, END
from ..adapters.seller import URL, fill, validate_files, check_page
from ..adapters.source import collect
from ..domain.seller import plan, recheck


def prepare_forms(agent,request):
    b=agent.browser
    jobs=[agent.find(k) for k in request["versions"]]
    if not jobs or len({j.get("parent") for j in jobs})!=1:
        raise ValueError("请选择同一条货源下的产品")
    stock=request["stock"]
    plans={}
    for job in jobs:
        key=job["id"]
        if job["rev"]!=request["versions"][key] or not job.get("auto"):
            raise ValueError("任务版本已变化，请刷新")
        if job.get("seller"):
            raise ValueError("已有填写记录，请先核对原表单，避免重复")
        try:
            plans[key]=plan(job,request.get("axes",{}).get(key,""),stock)
            validate_files(plans[key],agent.jobs.root)
        except ValueError as e:
            raise ValueError(f"{job['title']} · {e}") from e

    def validate(state):
        first=jobs[0]
        agent.progress(first["id"],11)
        page=b.open(first["url"])
        page.wait_for_timeout(2200)
        latest=collect(b,first["url"])
        for job in jobs:
            recheck(job,latest,stock)
        return state

    def write(state):
        job=agent.find(jobs[state["index"]]["id"])
        key=job["id"]
        if job["rev"]!=request["versions"][key]:
            raise ValueError("草稿已变化，请刷新")
        agent.progress(key,12)
        page=b.open(URL)
        page.wait_for_timeout(2600)
        check_page(b,page)
        b.pages["seller:"+key]=page
        data=plans[key]
        record=dict(status="需核对",axis=data["axis"],stock=stock)
        job=agent.save(job,10,seller=record)
        try:
            count=fill(b,page,data)
        except Exception as e:
            reason=str(e) if isinstance(e,ValueError) else "请检查登录、图片上传、规格控件和网络"
            raise ValueError(f"{job['title']} · {reason}。已暂停，请核对当前页面，未点击发布") from e
        return dict(index=state["index"],key=key,rev=job["rev"],count=count)

    def confirm(state):
        job=agent.find(state["key"])
        if job["rev"]!=state["rev"]:
            raise ValueError("版本已变化，请人工核对工作台")
        agent.save(job,10,seller=dict(job["seller"],status="已填写",count=state["count"]))
        agent.progress(job["id"],13)
        return dict(index=state["index"]+1)

    graph=StateGraph(dict)
    graph.add_node("revalidate_source",validate)
    graph.add_node("fill_form",write)
    graph.add_node("await_confirmation",confirm)
    graph.add_edge(START,"revalidate_source")
    graph.add_edge("revalidate_source","fill_form")
    graph.add_edge("fill_form","await_confirmation")
    graph.add_conditional_edges("await_confirmation",lambda s:
                                "fill_form" if s["index"]<len(jobs) else END)
    graph.compile().invoke(dict(index=0),dict(recursion_limit=5+2*len(jobs)))
