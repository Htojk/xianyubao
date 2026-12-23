"""仅用临时库和拦截的本地 HTML，绝不访问平台或提交。"""
import os
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

for key in ("LANGSMITH_TRACING","LANGCHAIN_TRACING","LANGCHAIN_TRACING_V2"):
    os.environ[key]="false"
os.environ["QT_QPA_PLATFORM"]="offscreen"

from PIL import Image
from playwright.sync_api import sync_playwright
from PySide6.QtWidgets import QApplication
from xianyubao.ui.tasks import Tasks
from xianyubao.adapters.jobs import Jobs
from xianyubao.adapters.browser import Browser
from xianyubao.adapters.imports import persist
from xianyubao.workflow.ingest import build_import
from xianyubao.workflow.steps import advance

SOURCE = "https://detail.1688.com/offer/123.html"
FORM = """<body>测试卖家<input placeholder="标题"><textarea placeholder="描述"></textarea>
<input placeholder="价格"><input type="file" onchange="const r=new FileReader();r.onload=()=>document.querySelector('img').src=r.result;r.readAsDataURL(this.files[0])">
<div class="upload"><img></div><button onclick="throw Error()">发布</button></body>"""


def fixture(route):
    html = "<title>青花印泥</title><body>规格<br>青花、粉青<br>库存10<br>运费3</body>"
    if "publish" in route.request.url:
        html = FORM
    elif "/item?" in route.request.url:
        html = "测试卖家 青花印泥 青花"
    route.fulfill(content_type="text/html; charset=utf-8",body=html)


def check(root, ctx):
    ctx.route("**/*",fixture)
    b = Browser(root,sleep=lambda _:None)
    b.ctx = ctx
    photo = root/"image.png"
    Image.new("RGB",(300,300),"red").save(photo)
    build_import(partial(persist,root/"data.sqlite")).invoke(dict(lines=SOURCE,batch="a"))
    jobs = Jobs(root)
    window = Tasks()

    def run(n,text=None,confirm=True):
        j = next(j for j in jobs.all() if j["step"]==n and j.get("variant","青花")=="青花")
        window.jobs=[j]
        if not window.listing.count():
            window.listing.addItem("id")
            window.listing.setCurrentRow(0)
        window.render()
        advance(j,dict(text=window.editor.toPlainText() if text is None else text,
                       confirm=confirm),b,jobs)
        print(n, end=" ",flush=True)

    try:
        run(2,confirm=False)
        run(2)
        run(3)
        run(4,"青花印泥\n文具店\n青花|01\n粉青|02")
        run(5)
        run(6,str(photo))
        run(7,"成都 1 10\n1 6 3 0")
        for i in range(8,12):
            run(i)
        run(11,"已核对")
        run(12,confirm=False)
        run(12)
        run(13,"测试卖家")
        for i in range(14,17):
            run(i)
        run(17,"12345",False)
        run(17,"12345")
        run(18)
        window.jobs=jobs.all()
        window.listing.clear()
        for j in window.jobs:
            window.listing.addItem(j["id"])
        window.search.setText("https://www.goofish.com/item?id=12345")
        window.lookup()
        assert SOURCE in window.editor.toPlainText()
        assert any(j["step"]==6 and j["variant"]=="粉青" for j in jobs.all())
        print("OK")
    finally:
        jobs.db.close()
        window.close()


if __name__=="__main__":
    app=QApplication([])
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chromium",executable_path=os.getenv("XIANYUBAO_CHROMIUM"))
        check(Path(tmp),browser.new_context(service_workers="block"))
        browser.close()
