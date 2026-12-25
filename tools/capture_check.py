"""Offline N03 browser fixture with visible and unavailable offer prices."""
import os
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image
from playwright.sync_api import sync_playwright
from PySide6.QtWidgets import QApplication

from xianyubao.adapters.browser import Browser
from xianyubao.adapters.source import collect
from xianyubao.ui.capture import CaptureView


def check(root, ctx):
    url = "https://detail.1688.com/offer/123456789.html"
    html = """<title>竹制智力玩具 - 阿里巴巴</title>
        <div class="module-od-main-price"><div class="price-comp">¥2.50 ~ ¥5.00</div>15个起批</div>
        <div>运费¥6起</div><div class="module-od-sku-selection">颜色"""
    rows = [("圆球锁4.5cm", "5", "31884"), ("八角球4.5cm", "3.5", "29385"),
            ("三通4.5cm", "2.5", "38784"), ("未报价", "", "0")]
    for i, (name, price, stock) in enumerate(rows):
        hidden = "" if price else 'style="display:none"'
        html += f"""<div class="expand-view-item">
            <img src="//img.example.org/{i}.png"><span class="item-label">{name}</span>
            <span class="item-price-stock" {hidden}>¥{price or '99'}</span>
            <span class="item-price-stock"><od-text>库存{stock}个</od-text></span></div>"""
    image = BytesIO()
    Image.new("RGB", (40, 40), "red").save(image, "PNG")
    requests = []

    def route(r):
        requests.append(r.request.url)
        if r.request.url == url:
            r.fulfill(content_type="text/html; charset=utf-8", body=html+"</div>")
        else:
            r.fulfill(content_type="image/png", body=image.getvalue())

    ctx.route("**/*", route)
    b = Browser(root, sleep=lambda _: None)
    b.ctx = ctx
    b.open(url).wait_for_load_state("load")
    assert len(requests)==5
    requests.clear()  # N02 performs its own page reload and image capture.
    from xianyubao.adapters.jobs import Jobs
    from xianyubao.workflow.agent import Agent
    from xianyubao.workflow.current_offer import import_current
    store=Jobs(root)
    agent=Agent(store,b,None)
    other=ctx.new_page()
    other.set_content("<title>1688 买家工作台</title>")
    try:
        import_current(agent,"1688 买家工作台 - Google Chrome for Testing")
    except ValueError:
        assert not store.all()
    else:
        raise AssertionError("background offer imported")
    b.pages[url].bring_to_front()
    caption="竹制智力玩具 - 阿里巴巴 - Google Chrome for Testing"
    key=import_current(agent,caption)
    agent.run(key)
    assert agent.find(key)["step"]==5,agent.find(key).get("error")
    assert import_current(agent,caption)==key and len(store.all())==1
    assert len(agent.find(key)["snapshot"]["thumbnails"])==4
    store.db.close()
    other.close()
    print("OK: current offer to split, duplicate and non-offer guards")
    snap = collect(b, url)
    assert snap["layout"]=="单层列表"
    assert snap["title"] == "竹制智力玩具"
    assert snap["display_price"] == "¥2.50~¥5.00"
    assert len(snap["thumbnails"]) == 4
    for i, (name, price, stock) in enumerate(rows):
        offer = snap["offers"][name]
        assert offer["price"] == price and offer["stock"] == stock
        assert offer["minimum"] == "15" and offer["shipping"] == ""
        assert snap["spec_images"][name] == f"https://img.example.org/{i}.png"
    view = CaptureView()
    view.load(dict(snapshot=snap))
    assert not view.preview.pixmap().isNull()
    assert view.table.item(1, 1).text() == "¥3.50"
    assert view.table.item(3, 1).text() == "待核实"
    with patch("xianyubao.ui.capture.QApplication") as app:
        view.table.cellClicked.emit(2, 3)
        app.clipboard().setText.assert_called_once_with("https://img.example.org/2.png")
    view.load(dict(snapshot=dict(title="旧任务", specs=["红"])))
    assert view.table.item(0, 3).text() == "—"
    assert len(requests) == 5
    page = b.pages[url]
    page.set_content("""<title>木器修补膏</title><div>1瓶起批</div><div>运费¥3.5起</div>
    <div class="module-od-sku-selection">
      <div class="feature-item"><div class="feature-item-label">颜色</div><div class="transverse-filter">
        <button class="sku-filter-button active"><img src="https://img.example.org/white.png">
          <span class="label-name">白色</span></button>
        <button class="sku-filter-button"><img src="https://img.example.org/teak.png">
          <span class="label-name">柚木</span></button>
      </div></div>
      <div class="expand-view-item"><span class="item-label">25g/支</span>
        <span class="item-price-stock">¥4.5</span><span class="item-price-stock">库存10000瓶</span></div>
    </div>
    <script>
    document.querySelectorAll('button')[1].onclick = function(){
      document.querySelector('.active').classList.remove('active')
      this.classList.add('active')
      setTimeout(()=>{
        const row=document.querySelector('.expand-view-item')
        row.children[1].innerText='¥5'
        row.children[2].innerText='库存9984瓶'
        const extra=row.cloneNode(true)
        extra.children[0].innerText='50g/支'
        extra.children[1].innerText='¥8'
        row.after(extra)
      },750)
    }
    </script>""")
    dual=collect(b,url)
    assert dual["dimensions"]["白色 / 25g/支"][0]==["颜色","白色"]
    assert dual["freight"]=="3.5起"
    view.load(dict(snapshot=dual))
    assert "运费 ¥3.5起" in view.meta.text()
    assert dual["layout"]=="双层联动"
    assert dual["specs"]==["白色 / 25g/支","柚木 / 25g/支","柚木 / 50g/支"]
    assert [v["price"] for v in dual["offers"].values()]==["4.5","5","8"]
    assert dual["offers"]["柚木 / 25g/支"]["stock"]=="9984"
    assert all(v["minimum"]=="1" and not v["shipping"] for v in dual["offers"].values())
    assert dual["spec_images"]["白色 / 25g/支"].endswith("white.png")
    assert dual["spec_images"]["柚木 / 50g/支"].endswith("teak.png")
    from xianyubao.adapters.source import details, snapshot
    def parse(html):
        page.set_content(html)
        return details(page, snapshot("测试",page.inner_text("body"),[]),b,url)
    generic=parse("""<table class="sku-table"><tr data-sku-id="123">
        <td>大号</td><td class="price">¥12</td></tr></table>""")
    assert generic["layout"]=="通用规格表" and generic["offers"]["大号"]["price"]=="12"
    options=parse("""<div class="module-od-sku-selection"><div class="transverse-filter">
        <button class="sku-filter-button"><span class="label-name">蓝色</span></button>
        <button class="sku-filter-button"><span class="label-name">黄色</span></button>
        </div></div>""")
    assert options["layout"]=="规格按钮" and options["specs"]==["蓝色","黄色"]
    assert not options["offers"]["蓝色"]["price"]
    plain=parse("<div>规格</div><div>大号、迷你</div>")
    assert plain["layout"]=="规格文本" and plain["specs"]==["大号","迷你"]
    try:
        parse("<div>陌生页面</div>")
    except ValueError as exc:
        assert "未识别" in str(exc)
    else:
        raise AssertionError("unknown layout reported as successful")
    print("OK: generic table, options, text, unknown layout")
    print("OK: color and packaging, asynchronous rows, bottle units")
    print("OK: collection, thumbnails, price isolation, clipboard, legacy snapshot")


if __name__ == "__main__":
    app = QApplication([])
    with TemporaryDirectory() as tmp, sync_playwright() as pw, patch.dict(os.environ, LOCALAPPDATA=tmp):
        browser = pw.chromium.launch(executable_path=os.getenv("XIANYUBAO_CHROMIUM"))
        root = Path(tmp) / "XianhuoTai"
        root.mkdir()
        check(root, browser.new_context(service_workers="block"))
        browser.close()
