"""Windows Chromium hosting smoke test with an isolated, offline profile."""
from tempfile import TemporaryDirectory
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from xianyubao.ui.shell import Desktop
from xianyubao.adapters.browser import Browser
from xianyubao.native import api,w,rect,c
from PySide6.QtCore import QProcess, Qt
import sys

get_parent=api("GetParent",w.HWND,w.HWND)
visible=api("IsWindowVisible",w.BOOL,w.HWND)


def keyboard_check(win,child,worker,read):
    from xianyubao.native import u, foreground, get_focus, is_child
    win.raise_()
    win.activateWindow()
    QTest.qWait(500)
    point=w.POINT(250,280)
    old=w.POINT()
    u.GetCursorPos(c.byref(old))
    api("ClientToScreen",w.BOOL,w.HWND,c.POINTER(w.POINT))(child.hwnd,c.byref(point))
    at=api("WindowFromPoint",w.HWND,w.POINT)
    assert is_child(child.hwnd,at(point)),"test window obscured"
    try:
        u.SetCursorPos(point.x,point.y)
        QTest.qWait(100)
        now=w.POINT()
        u.GetCursorPos(c.byref(now))
        assert abs(now.x-point.x)<10 and abs(now.y-point.y)<10, (now.x-point.x,now.y-point.y)
        assert is_child(child.hwnd,at(now)) and foreground()==int(win.winId())
        u.mouse_event(2,0,0,0,0)
        u.mouse_event(4,0,0,0,0)
        QTest.qWait(350)
        for key in (0x31,0x32,0x33):
            assert foreground()==int(win.winId())
            assert get_focus()==child.hwnd or is_child(child.hwnd,get_focus())
            u.keybd_event(key,0,0,0)
            u.keybd_event(key,0,2,0)
            QTest.qWait(70)
        worker.write(b"keyboard\n")
        result=read()
        assert result==b"[True, 'sku', '123']",result
        print("OK: keyboard input in embedded Chromium",flush=True)
    finally:
        u.SetCursorPos(old.x,old.y)


def check():
    app=QApplication([])
    from xianyubao.ui.style import STYLE
    app.setStyleSheet(STYLE)
    win=Desktop(load=False)
    if "--keyboard" in sys.argv:
        win.setWindowFlag(Qt.WindowStaysOnTopHint)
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
            if "--keyboard" in sys.argv:
                keyboard_check(win,child,worker,read)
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


if __name__=="__main__" and len(sys.argv)>1 and sys.argv[1]!="--keyboard":
    b=Browser(Path(sys.argv[1]),sleep=lambda _:None)
    b.window_ready=lambda h:print(h,flush=True)
    p=b.open("data:text/html,<input id='sku' style='width:650px;height:320px'>")
    p.locator("#sku").fill("ABC")
    assert p.locator("#sku").input_value()=="ABC"
    p.locator("#sku").fill("")
    p.locator("#sku").blur()
    print("input",flush=True)
    for line in sys.stdin:
        if line.strip()=="keyboard":
            print(p.evaluate("[document.hasFocus(),document.activeElement.id,document.querySelector('input').value]"),flush=True)
            continue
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
