"""Durable agent route. Each node commits its own revision before the next edge."""
import time
import uuid
from hashlib import sha256

from langgraph.graph import StateGraph, START, END

from .graphs import IMPORT, LISTING
from ..adapters.source import collect
from ..adapters.photos import prepare, draft_materials
from ..domain.copy import review
from ..adapters.publish import PUBLISH, form, approve, candidates
from ..domain.classify import classify
from ..domain.sale import split, draft, recover_estimates
from ..domain.item import confirm_item, item_id
from ..adapters.publish import IMAGES


# Production stops at local copy review. Only isolated offline tests patch this.
DRAFT_ONLY = True


def preview_hash(page):
    images=page.locator(IMAGES).evaluate_all("""els => els.filter(e=>
        e.offsetWidth>0 && e.naturalWidth>=60 && e.naturalHeight>=60).map(e=>e.currentSrc)""")
    return sha256(str(images).encode()).hexdigest()


def submit(page,browser,job):
    # The page may only be submitted from the same invocation that reserved it.
    button=page.get_by_role("button", name="发布",exact=True)
    if button.count()!=1 or not button.is_enabled():
        raise ValueError("未找到唯一可用的发布按钮")
    def click():
        if form(browser,job)!=page or preview_hash(page)!=job["preview"]:
            raise ValueError("表单已切换")
        approve(page,job["account"])
        button.click(timeout=6000)
    browser.action(click)


def needs_review(job,latest):
    old=job["snapshot"]
    if any(old.get(k)!=latest.get(k) for k in ("title","specs","offers","shop")):
        return True
    return latest.get("evidence")!=old.get("evidence") and not any(
        v.get("price") for v in old.get("offers",{}).values())


class Agent:
    def __init__(self,jobs,browser,model,progress=lambda *_:None):
        self.jobs,self.browser,self.model,self.progress=jobs,browser,model,progress

    def find(self,key):
        return next(j for j in self.jobs.all() if j["id"]==key)

    def save(self,j,step,**values):
        updated=dict(j,step=step,auto=True,error="",**values)
        self.jobs.save(updated)
        updated["rev"]+=1
        return updated

    def run(self,key,req=None):
        job=self.find(key)
        req=req or {}
        if req and req.get("rev")!=job["rev"]:
            raise ValueError("任务已经变化，请刷新")
        if req.get("action") in ("save_photos","match_photos"):
            if job["step"]!=10 or job.get("seller") or not job.get("members"):
                raise ValueError("仅可修改未填写闲鱼表单的商品草稿")
            from ..adapters.photo_edit import edited
            values=(edited(job,self.jobs.root,req["selection"]) if req["action"]=="save_photos"
                    else draft_materials(job,self.jobs.root))
            self.save(job,10,**values)
            return
        if DRAFT_ONLY and job.get("seller"):
            if job["step"]==10 and req.get("action")=="seller_verify":
                from ..domain.item import seller_matches
                ids=set()
                for page in self.browser.ctx.pages if self.browser.ctx else []:
                    try:
                        item=item_id(page.url)
                    except ValueError:
                        continue
                    if seller_matches(job,self.browser.check(page,"goofish.com")):
                        ids.add(item)
                self.save(job,17,candidates=sorted(ids),account="",outcome="unknown")
                return
            if job["step"]==17 and req.get("action")=="seller_back":
                self.save(job,10)
                return
        if DRAFT_ONLY and job["step"]==10:
            if req.get("action")=="seller_reset":
                page=self.browser.pages.get("seller:"+key)
                if page and not page.is_closed():
                    page.bring_to_front()
                    raise ValueError("请核对并关闭原表单，再解除填写记录")
                # Refresh old automatic single-photo drafts only after the user
                # confirms the previous form is closed and unpublished.
                updates={}
                if job.get("material_note","").startswith("仅使用 1 张图片，不补充不确定的附图"):
                    from ..domain.materials import whole_offer
                    if whole_offer(job["snapshot"],job["members"]):
                        fresh=draft_materials(job,self.jobs.root)
                        if len(fresh["images"])>1:
                            updates=fresh
                self.save(job,10,seller=None,**updates)
                return
            if job.get("seller") and req.get("action") in ("save_draft","rewrite"):
                raise ValueError("已有工作台表单，请先在发布确认中解除填写记录")
            if req.get("action")=="save_draft":
                self.save(job,10,draft=review(job,req["text"]),writer="已手动保存")
                return
            elif req.get("action")=="rewrite":
                job=self.save(recover_estimates(job),9)
            else:
                return
        if DRAFT_ONLY and 11<=job["step"]<=14:
            if job["step"]<=13 and req.get("action")=="local_draft" and job.get("members"):
                self.save(job,10,**draft_materials(job,self.jobs.root))
            return
        if job["step"]==7:
            original=[r["spec"] for r in job["members"]]
            if [r["spec"] for r in req["rows"]]!=original:
                raise ValueError("原规格已变化，请重新核对")
            latest=job["latest"]
            if latest["specs"] and not set(original)<=set(latest["specs"]):
                raise ValueError("原规格已下架，不能发布")
            revised=split(dict(job,snapshot=dict(latest,specs=original)),req["rows"],job["shop"])
            if list(revised["products"])!=[job["title"]]:
                raise ValueError("复核时不能更改分组")
            job=self.save(job,9,snapshot=latest,**revised["products"][job["title"]])
        recapture = req.get("action")=="recapture"
        if recapture:
            if job["step"]!=5 or job.get("parent"):
                raise ValueError("仅待拆分的货源可重新采集")
            job=dict(job,step=2)
        if job["step"]==5:
            if req.get("action")=="regroup":
                rows=req["rows"]
                specs=job["snapshot"]["specs"]
                if [r["spec"] for r in rows[:len(specs)]]!=specs:
                    raise ValueError("原规格已变化，请刷新后重试")
                result=classify(job["snapshot"],self.model)
                updated=[dict(r) for r in rows]
                for row,proposal in zip(updated,result["proposal"]):
                    row["group"]=proposal["group"]
                result.update(proposal=updated,shop=req["shop"])
                self.save(job,5,**result)
                return
            if req.get("action")!="split":
                return
            accepted=split(job,req["rows"],req["shop"],draft_only=DRAFT_ONLY)
            self.jobs.save(accepted)
            keys=[j["id"] for j in self.jobs.all() if j.get("parent")==key]
            for child in reversed(keys):
                self.run(child)
            return
        if job["step"]==14:
            self.save(job,13)
            return
        if job["step"]==13 and req.get("action")!="publish":
            if req.get("action")!="refill":
                return
            job=self.save(job,11)
        if job["step"] in (0,19):
            return
        b=self.browser
        ticket=None
        # Call-scoped ticket cannot be reconstructed from a checkpoint.
        def node(j):
            nonlocal ticket
            n=j["step"]
            self.progress(j["id"],n)
            if n==2:
                p=b.pages.get(j["url"])
                if not p or p.is_closed() or (not b.blocked and p.url.split("?")[0]!=j["url"]):
                    p=b.open(j["url"])
                else:
                    p.bring_to_front()
                    if not b.blocked:
                        b.action(lambda:p.reload(wait_until="domcontentloaded"))
                p.wait_for_timeout(2000)
                b.session(j["url"],True)
                return dict(j,step=3) if recapture else self.save(j,3)
            if n==3:
                snap=collect(b,j["url"])
                if recapture:
                    if not any(snap["specs"]):
                        raise ValueError("未识别到规格，保留原采集结果")
                    return dict(j,step=4,snapshot=snap)
                return self.save(j,4,snapshot=snap)
            if n==4:
                return self.save(j,5,**classify(j["snapshot"],self.model))
            if n==6:
                if DRAFT_ONLY:
                    return self.save(j,9,**draft_materials(j,self.jobs.root))
                photos=j["snapshot"]["photos"]
                text=req.get("images") or "\n".join(photos[2:11] or photos[:2])
                paths=prepare(text,b,self.jobs.root/"images")
                return self.save(j,9,images=paths)
            if n==9:
                text,how=draft(j,self.model)
                saved=self.save(j,10 if DRAFT_ONLY else 11,draft=text,writer=how)
                if DRAFT_ONLY:
                    self.progress(saved["id"],10)
                return saved
            if n==11:
                p=b.open(j["url"])
                p.wait_for_timeout(2000)
                latest=collect(b,j["url"])
                if needs_review(j,latest):
                    return self.save(j,7,latest=latest)
                return self.save(j,12)
            if n==12:
                if any(x["id"]!=j["id"] and x["step"] in range(13,18)
                       for x in self.jobs.all()):
                    return j
                page=b.pages.get(PUBLISH)
                if getattr(b,"owner",None)!=key or not page or page.is_closed():
                    if page and not page.is_closed() and page.url.split("?")[0].rstrip("/")==PUBLISH:
                        raise ValueError("请关闭其他商品的旧表单再继续")
                    b.open(PUBLISH)
                    b.owner=key
                    b.pages[PUBLISH].wait_for_timeout(2000)
                page=form(b,j,True)
                return self.save(j,13,preview=preview_hash(page),prepared_at=time.time())
            if n==13:
                if req.get("action")!="publish" or req.get("confirm") is not True:
                    raise ValueError("缺少本次发布授权")
                page=form(b,j)
                if time.time()-j.get("prepared_at",0)>600 or preview_hash(page)!=j.get("preview"):
                    raise ValueError("图片已变化或预览已过期，请重建表单后重新确认")
                auth=approve(page,req["account"])
                if page.get_by_role("button",name="发布",exact=True).count()!=1:
                    raise ValueError("请核实发布页按钮及必填项，未提交")
                return self.save(j,14,**auth)
            if n==14:
                if req.get("action")!="publish" or time.time()-j["approved_at"]>120:
                    return self.save(j,13)
                page=form(b,j)
                approve(page,j["account"])
                known=candidates(b,j)
                ticket=uuid.uuid4().hex
                return self.save(j,15,attempt=ticket,known=known)
            if n==15:
                if ticket and j["attempt"]==ticket:
                    ticket=None
                    try:
                        page=form(b,j)
                        submit(page,b,j)
                        page.wait_for_timeout(4000)
                    except Exception:
                        # A timeout is never permission to click again.
                        pass
                return self.save(j,16,outcome="unknown")
            if n==16:
                ids=sorted(set(candidates(b,j))-set(j.get("known",[])))
                for page in b.ctx.pages if b.ctx and len(ids)==1 else []:
                    try:
                        if item_id(page.url)!=ids[0]:
                            continue
                        confirm_item(j,b.check(page,"goofish.com"))
                        if page==b.pages.get(PUBLISH) or page.opener==b.pages.get(PUBLISH):
                            return self.save(j,18,item=ids[0],listing="https://www.goofish.com/item?id="+ids[0],outcome="confirmed")
                    except ValueError:
                        continue
                return self.save(j,17,candidates=ids)
            if n==17:
                if j.get("seller"):
                    account=req.get("account","").strip()
                    if not account:
                        raise ValueError("请填写闲鱼详情页显示的本人卖家昵称")
                    j=dict(j,account=account)
                item=item_id(req["text"])
                if j.get("seller") and self.jobs.is_bound(item):
                    raise ValueError("该闲鱼商品已绑定，请核对本组链接")
                url="https://www.goofish.com/item?id="+item
                page=b.open(url)
                page.wait_for_timeout(1800)
                if item_id(page.url)!=item:
                    raise ValueError("商品链接已变化")
                if j.get("seller"):
                    from playwright.sync_api import TimeoutError
                    try:
                        page.get_by_text(j["account"],exact=True).first.wait_for(timeout=6000)
                    except TimeoutError:
                        pass
                confirm_item(j,b.check(page,"goofish.com"))
                return self.save(j,18,item=item,listing=url,outcome="confirmed")
            if n==18 and j.get("outcome")=="confirmed":
                return self.save(j,19)
            raise ValueError("请在任务页处理异常")

        graph=StateGraph(dict)
        names=IMPORT+LISTING
        routes={i:names[i-1] for i in (2,3,4,6,9,11,12,13,14,15,16,17,18)}
        for i,name in routes.items():
            graph.add_node(name,node)
            graph.add_conditional_edges(name,lambda state,src=i:
                END if state["step"] in (0,5,7,10,13,17,19,src) else routes[state["step"]])
        graph.add_conditional_edges(START,lambda state:routes[state["step"]])
        try:
            graph.compile().invoke(job)
        except Exception as exc:
            current=self.find(key)
            if current["step"] in (0,19):
                return
            message=str(exc) if isinstance(exc,ValueError) else f"{type(exc).__name__}，请检查页面后继续"
            if recapture:
                raise ValueError(message) from exc
            current.update(auto=True,error=message)
            if current["step"]==3:
                current["step"]=2
            if current["step"]==15:
                current["step"]=16
            if current["step"]==14:
                current["step"]=13
            self.jobs.save(current)
