"""阶段零探针。全部状态保存在临时目录中。"""
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def child(mode, folder):
    db = sqlite3.connect(folder / "business.sqlite")
    if mode == "pause":
        from xianyubao.worker.demo import LISTING, SqliteSaver, config, demo_graph
        with SqliteSaver.from_conn_string(str(folder / "graph.sqlite")) as saver:
            result = demo_graph(LISTING, saver).invoke({"group_id": "A"}, config("A"))
            assert result["__interrupt__"]
        return
    if mode == "recover":
        assert db.execute("select count(*) from intent").fetchone()[0] == 1
        print("verify only")
        return
    db.execute("insert into intent values (1)")
    db.commit()
    if mode == "after":
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("PHASE0_BROWSER"))
            page = browser.new_page()
            page.set_content("<button>submit</button>")
            page.expose_function("record", lambda: (folder / "clicks").open("a").write("x"))
            page.eval_on_selector("button", "b=>{b.onclick=async()=>{await record();b.remove()}}")
            page.click("button")
            page.wait_for_selector("button", state="detached")
            browser.close()
    os._exit(37)


def exercise(folder):
    from xianyubao.worker.demo import LISTING, SqliteSaver, config, demo_graph, Command
    from PySide6.QtWidgets import QApplication, QListWidget
    app = QApplication([])
    view = QListWidget()
    db = sqlite3.connect(folder / "business.sqlite")
    db.executescript("""
        create table intent(id integer primary key);
        create table receipt(id text primary key);
        pragma user_version=1;
    """)

    def launch(mode, expected=0):
        proc = subprocess.run([sys.executable, __file__, mode, str(folder)], timeout=25)
        assert proc.returncode == expected
        view.addItem(mode)
        app.processEvents()

    launch("pause")
    with SqliteSaver.from_conn_string(str(folder / "graph.sqlite")) as saver:
        graph = demo_graph(LISTING, saver)

        def reply(key, version):
            if version != 1:
                return "stale"
            with db:
                if not db.execute("insert or ignore into receipt values (?)", (key,)).rowcount:
                    return "duplicate"
            return graph.invoke(Command(resume="ok"), config("A"))["trace"][-1]

        assert reply("old", 0) == "stale"
        assert reply("new", 1) == "save_mapping"
        assert reply("new", 1) == "duplicate"
    print("graph restart, stale, duplicate OK")
    clicks = folder / "clicks"
    clicks.touch()
    for mode, count in [("before", 0), ("after", 1)]:
        db.execute("delete from intent")
        db.commit()
        launch(mode, 37)
        launch("recover")
        assert clicks.read_text() == "x" * count
        print(mode, "total clicks", count)
    assert view.count() == 5
    db.close()
    print("Qt task list, worker exit, schema OK")


def browser_probe(folder):
    from playwright.sync_api import sync_playwright
    from PySide6.QtGui import QImage
    image = folder / "test.png"
    pixels = QImage(32, 32, QImage.Format.Format_RGB32)
    pixels.fill(0xff00ff)
    assert pixels.save(str(image))
    with sync_playwright() as pw:
        for visible in (False, True, False):
            ctx = pw.chromium.launch_persistent_context(folder / "profile", executable_path=os.getenv("PHASE0_BROWSER"), headless=not visible)
            try:
                page = ctx.pages[0]
                page.route("**/*", lambda route: route.fulfill(content_type="text/html; charset=utf-8", body="""
                    <input type=text><input type=file onchange="const r=new FileReader(); r.onload=()=>document.querySelector('img').src=r.result; r.readAsDataURL(this.files[0])"><img>
                    <table><tr><td>单规格</td><td>6</td><td>4</td><td>10</td></tr>
                    <tr><td>红/蓝</td><td>6/8</td><td>3</td><td>7/9</td></tr>
                    <tr><td>3件起</td><td>5</td><td>2</td><td>30</td></tr></table>"""))
                page.goto("https://fixture.test/")
                assert ["\t".join(row.locator("td").all_text_contents()) for row in page.locator("tr").all()] == [
                    "单规格\t6\t4\t10", "红/蓝\t6/8\t3\t7/9", "3件起\t5\t2\t30"]
                saved = page.evaluate("localStorage.getItem('mock')")
                if not saved:
                    assert not visible and not (folder / "seen").exists()
                    (folder / "seen").touch()
                    page.evaluate("localStorage.setItem('mock','session')")
                else:
                    assert saved == "session"
                if visible:
                    page.locator("[type=text]").fill("draft")
                    page.locator("[type=file]").set_input_files(image)
                    page.wait_for_function("document.querySelector('img').naturalWidth===32", timeout=3500, polling=100)
                    page.bring_to_front()
                    assert page.locator("[type=text]").input_value() == "draft"
                else:
                    assert not page.locator("[type=file]").input_value()
                print(ctx.browser.version, "visible", visible, "mock session", saved)
            finally:
                ctx.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        child(sys.argv[1], Path(sys.argv[2]))
    else:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            exercise(Path(tmp))
            browser_probe(Path(tmp))
