"""Windows Chromium hosting smoke test with an isolated, offline profile."""
from tempfile import TemporaryDirectory
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from xianyubao.ui.shell import Desktop
from xianyubao.adapters.browser import Browser
from xianyubao.native import api,w,rect,c
from PySide6.QtCore import QProcess
import sys

get_parent=api("GetParent",w.HWND,w.HWND)
visible=api("IsWindowVisible",w.BOOL,w.HWND)


def check():
    app=QApplication([])
    from xianyubao.ui.style import STYLE
    app.setStyleSheet(STYLE)
    win=Desktop(load=False)
    win.show()
    panel=win.browser
    win.show_page(3)
    QTest.qWait(200)
    with TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        worker=QProcess()
        worker.setProcessChannelMode(QProcess.ForwardedErrorChannel)
        worker.start(sys.executable,["-m","tools.embed_check",temp])
        def read():
            for _ in range(400):
                if worker.canReadLine():
                    return bytes(worker.readLine()).strip()
                QTest.qWait(50)
            raise TimeoutError
        try:
            panel.attach(int(read()))
            assert read()==b"input"
            QTest.qWait(350)
            child=panel.child
            assert child and child.valid() and get_parent(child.hwnd)==int(panel.host.winId())
            assert visible(child.hwnd)
            win.resize(1010,700)
            QTest.qWait(350)
            bounds=w.RECT()
            rect(child.hwnd,c.byref(bounds))
            print("size",bounds.right,bounds.bottom,panel.host.width(),panel.host.height(),flush=True)
            assert abs(bounds.right-panel.host.width()*panel.devicePixelRatioF())<24
            win.show_page(1)
            QTest.qWait(150)
            assert not visible(child.hwnd)
            worker.write(b"tab\n")
            assert read()==b"second"
            win.show_page(3)
            QTest.qWait(150)
            assert visible(child.hwnd)
            panel.switch()
            assert not get_parent(child.hwnd)
            panel.switch()
            assert get_parent(child.hwnd)==int(panel.host.winId())
            win.raise_()
            worker.write(b"product\n")
            assert read()==b"embedded product", "product opened outside the embedded browser"
            print("OK: input, resize, navigation, second tab, release and reattach")
        finally:
            win.close()
            worker.closeWriteChannel()
            assert worker.waitForFinished(9000)


if __name__=="__main__" and len(sys.argv)>1:
    b=Browser(Path(sys.argv[1]),sleep=lambda _:None)
    b.window_ready=lambda h:print(h,flush=True)
    p=b.open("data:text/html,<input id='sku'>")
    p.locator("#sku").fill("ABC")
    assert p.locator("#sku").input_value()=="ABC"
    print("input",flush=True)
    for line in sys.stdin:
        if line.strip()=="product":
            def window_id(tab):
                session=b.ctx.new_cdp_session(tab)
                try:
                    return session.send("Browser.getWindowForTarget")["windowId"]
                finally:
                    session.detach()
            def fixture(route):
                route.fulfill(content_type="text/html",body="""<div data-offer-id="123456789" onclick="window.open('about:blank')">card</div>
                    <a href="https://detail.1688.com/offer/456.html?sku=1" target="_blank">detail</a>
                    <button onclick="window.open(
                    'https://detail.1688.com/offer/123.html','_blank','width=900,height=700')">item</button>""")
            b.ctx.route("**/*",fixture)
            p.goto("https://s.1688.com/selloffer/offer_search.htm")
            for tag,tail in (("div","123456789.html"),("a","456.html?sku=1")):
                count=len(b.ctx.pages)
                p.locator(tag).click()
                p.wait_for_url("https://detail.1688.com/offer/"+tail,timeout=5000)
                assert len(b.ctx.pages)==count
                p.go_back()
            p.locator("button").click()
            p.wait_for_url("https://detail.1688.com/offer/123.html",timeout=5000)
            p.go_back()
            with p.expect_popup(timeout=5000) as popup:
                p.locator("button").click(modifiers=["Control"])
            detail=popup.value
            detail.wait_for_load_state()
            assert detail.url=="https://detail.1688.com/offer/123.html"
            embedded=window_id(detail)==window_id(p) and detail.evaluate("!document.hidden")
            print("embedded product" if embedded else "external popup",flush=True)
            continue
        p=b.open("data:text/html,<h1>second</h1>")
        print(p.locator("h1").inner_text(),flush=True)
    b.close()
elif __name__=="__main__":
    check()
