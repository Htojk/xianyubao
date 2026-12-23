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
    snap = collect(b, url)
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
    print("OK: collection, thumbnails, price isolation, clipboard, legacy snapshot")


if __name__ == "__main__":
    app = QApplication([])
    with TemporaryDirectory() as tmp, sync_playwright() as pw, patch.dict(os.environ, LOCALAPPDATA=tmp):
        browser = pw.chromium.launch(executable_path=os.getenv("XIANYUBAO_CHROMIUM"))
        root = Path(tmp) / "XianhuoTai"
        root.mkdir()
        check(root, browser.new_context(service_workers="block"))
        browser.close()
