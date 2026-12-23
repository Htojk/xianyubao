"""Offline graph rehearsal. Browser network is intercepted; no platform requests."""
from tools.mvp_check import *
from xianyubao.workflow.agent import Agent
from xianyubao.adapters.model import Model
from xianyubao.adapters.publish import PUBLISH
from xianyubao.ui.shell import Desktop
from xianyubao.ui.style import STYLE
from unittest.mock import patch


@patch("xianyubao.workflow.agent.DRAFT_ONLY",False)
def test(root,ctx):
    hits=[]
    def route(r):
        if r.request.url==PUBLISH:
            html=FORM.replace("throw Error()", "location.href='/item?id=12345'")
        elif "/item?" in r.request.url:
            hits.append(1)
            html="测试卖家 青花印泥 青花 粉青"
        else:
            html="""<title>青花印泥</title><body>规格<br>青花、粉青<br>1件起批<br>运费3<br>
                <div data-sku-id="11"><span class="name">青花</span><span class="price">6</span><span class="stock">10</span></div>
                <div data-sku-id="12"><span class="name">粉青</span><span class="price">7</span><span class="stock">8</span></div></body>"""
        r.fulfill(content_type="text/html; charset=utf-8",body=html)
    ctx.route("**/*",route)
    b=Browser(root,sleep=lambda _:None)
    b.ctx=ctx
    result=build_import(partial(persist,root/"data.sqlite")).invoke(dict(lines=SOURCE,batch="a"))
    key=result["rows"][0]["task"]
    jobs=Jobs(root)
    agent=Agent(jobs,b,Model(root))
    photo=root/"photo.png"
    Image.new("RGB",(300,300),"green").save(photo)
    try:
        agent.run(key)
        j=agent.find(key)
        assert j["step"]==5,j
        window=Desktop(load=False)
        t=window.tasks
        t.jobs=[j]
        t.listing.addItem("demo")
        t.listing.setCurrentRow(0)
        assert len(t.split_review.values())==2
        with patch("xianyubao.workflow.agent.prepare",return_value=[str(photo)]):
            agent.run(key,dict(action="split",rev=j["rev"],rows=t.split_review.values(),shop="示例"))
        child=agent.find(key+"-0")
        assert child["step"]==13,child
        assert not hits
        agent.run(child["id"],dict(action="publish",rev=child["rev"],account="测试卖家",confirm=True))
        final=agent.find(child["id"])
        assert final["step"]==19,final
        assert hits==[1]
        print("OK: 2 approvals, 1 offline submit, 1 verified mapping")
        window.close()
    finally:
        jobs.db.close()


if __name__=="__main__":
    app=QApplication([])
    app.setStyleSheet(STYLE)
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chromium",executable_path=os.getenv("XIANYUBAO_CHROMIUM"))
        test(Path(tmp),browser.new_context(service_workers="block"))
        browser.close()
