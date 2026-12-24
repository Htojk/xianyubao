"""N11–N13 side path from saved N10 drafts, with no edge to submission."""
from langgraph.graph import StateGraph, START, END
from ..adapters.seller import open_seller, fill, validate_files
from ..adapters.photos import cached_job
from ..domain.seller import DEFAULT_STOCK, plan


def prepare_forms(agent,request):
    b=agent.browser
    jobs=[agent.find(k) for k in request["versions"]]
    if not jobs or len({j.get("parent") for j in jobs})!=1:
        raise ValueError("请选择同一条货源下的产品")
    stock=request.get("stock",DEFAULT_STOCK)
    plans={}
    def validate(state):
        agent.progress(jobs[0]["id"],11)
        for job in jobs:
            key=job["id"]
            if job["rev"]!=request["versions"][key] or not job.get("auto"):
                raise ValueError("任务版本已变化，请刷新")
            if job.get("seller"):
                raise ValueError("已有填写记录，请先核对原表单，避免重复")
            try:
                plans[key]=plan(cached_job(job,agent.jobs.root),request.get("axes",{}).get(key,""),stock)
                price=plans[key]["rows"][0]["price"] if plans[key].get("missing") else None
                if "singles" in request and request["singles"].get(key)!=price:
                    raise ValueError("规格图状态已变化，请刷新后核对填写方式")
                validate_files(plans[key],agent.jobs.root)
            except ValueError as e:
                raise ValueError(f"{job['title']} · {e}") from e
        return state

    def write(state):
        job=agent.find(jobs[state["index"]]["id"])
        key=job["id"]
        if job["rev"]!=request["versions"][key]:
            raise ValueError("草稿已变化，请刷新")
        agent.progress(key,12)
        page=open_seller(b)
        b.pages["seller:"+key]=page
        data=plans[key]
        from datetime import datetime, timezone, timedelta
        record=dict(status="需核对",axis=data["axis"],stock=stock,
                    opened=datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S"))
        if not (data.get("location") or {}).get("province"):
            record["location_pending"] = True
        if data.get("missing"):
            record.update(missing=True,price=data["rows"][0]["price"])
        job=agent.save(job,10,seller=record)
        try:
            count=fill(b,page,data)
        except Exception as e:
            reason=str(e) if isinstance(e,ValueError) else "请检查登录、图片上传、规格控件和网络"
            reason=f"{getattr(page,'seller_stage','填写表单')} · {reason}"
            agent.save(job,10,seller=dict(record,reason=reason))
            raise ValueError(f"{job['title']} · {reason}。已暂停，请核对当前页面，未点击发布") from e
        return dict(index=state["index"],key=key,rev=job["rev"],count=count,
                    location=getattr(page,"seller_location_status","未选择"))

    def confirm(state):
        job=agent.find(state["key"])
        if job["rev"]!=state["rev"]:
            raise ValueError("版本已变化，请人工核对工作台")
        agent.save(job,10,seller=dict(job["seller"],status="已填写",count=state["count"],
                                      location=state.get("location","未选择")))
        agent.progress(job["id"],13)
        return dict(index=state["index"]+1)

    graph=StateGraph(dict)
    graph.add_node("validate_snapshot",validate)
    graph.add_node("fill_form",write)
    graph.add_node("await_confirmation",confirm)
    graph.add_edge(START,"validate_snapshot")
    graph.add_edge("validate_snapshot","fill_form")
    graph.add_edge("fill_form","await_confirmation")
    graph.add_conditional_edges("await_confirmation",lambda s:
                                "fill_form" if s["index"]<len(jobs) else END)
    graph.compile().invoke(dict(index=0),dict(recursion_limit=5+2*len(jobs)))
