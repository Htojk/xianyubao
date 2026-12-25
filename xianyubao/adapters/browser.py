import os
import re
import time
from pathlib import Path
from urllib.parse import urlsplit


class Browser:
    def __init__(self, root, clock=time.monotonic, sleep=time.sleep):
        self.root, self.clock, self.sleep = root, clock, sleep
        self.last = clock()
        self.blocked = False
        self.ctx = self.driver = None
        self.pages = {}
        self.login_page = None
        self.window_ready = None

    def login(self):
        # A user-initiated navigation in the same persistent context as the offer.
        # Never treat loading this page as proof that authentication succeeded.
        page = self.login_page
        if self.blocked:
            raise ValueError("请先在原页面完成验证，回到商品页核对后再继续")
        if (not page or page.is_closed() or
                urlsplit(page.url).hostname not in {"login.taobao.com", "login.1688.com"}):
            page = self.open("https://login.1688.com/member/signin.htm")
            self.login_page = page
        page.bring_to_front()

    def login_goofish(self):
        url = "https://www.goofish.com/"
        page = self.pages.get(url)
        if not page or page.is_closed() or urlsplit(page.url).hostname != "www.goofish.com":
            page = self.open(url)
        page.bring_to_front()
        page.wait_for_timeout(1600)
        self.check(page, "goofish.com")
        if any(urlsplit(f.url).hostname in {"login.taobao.com","passport.goofish.com"}
               and f != page.main_frame and f.frame_element().is_visible()
               for f in page.frames):
            return
        entry = page.get_by_text("登录", exact=True).first
        if not entry.is_visible():
            entry = page.get_by_text("登录/注册", exact=True).first
        if entry.is_visible():
            self.action(lambda: entry.click(timeout=5000))
            page.wait_for_timeout(900)
            if urlsplit(page.url).hostname == "www.goofish.com":
                self.check(page,"goofish.com")

    def action(self, fn):
        if self.blocked:
            raise ValueError("已暂停，请先人工处理验证或限流")
        self.sleep(max(0, 3 - (self.clock() - self.last)))
        try:
            return fn()
        finally:
            self.last = self.clock()

    def open(self, url):
        if self.blocked:
            raise ValueError("已暂停，请在原页面处理后核实，勿重复打开")
        if self.driver and self.ctx and not self.ctx.pages:
            self.close()
        if not self.ctx:
            from playwright.sync_api import sync_playwright
            self.driver = sync_playwright().start()
            executable = os.getenv("XIANYUBAO_CHROMIUM")
            if not executable and not Path(self.driver.chromium.executable_path).exists():
                tested = Path(os.environ["LOCALAPPDATA"]) / "ms-playwright/chromium-1234/chrome-win64/chrome.exe"
                if not tested.exists():
                    self.close()
                    raise ValueError("未安装 Chromium，请按开发手册安装专用浏览器")
                executable = str(tested)
            try:
                self.ctx = self.driver.chromium.launch_persistent_context(
                    self.root / "profile", executable_path=executable,
                    headless=False, no_viewport=True,
                    args=["--window-position=-24000,-24000"] if self.window_ready else [])
            except Exception as exc:
                self.close()
                raise ValueError("专用浏览器启动失败。请先退出其他版本的闲鱼宝，再检查浏览器文件是否完整。") from exc
        if (url in self.pages and not self.pages[url].is_closed()
                and "goofish.com/publish" in url and self.pages[url].url.split("?")[0].rstrip("/")==url):
            self.pages[url].bring_to_front()
            return self.pages[url]
        if self.window_ready and not getattr(self,"attached",False):
            from ..native import identify
            page=next((p for p in self.ctx.pages if p.url=="about:blank"),None) or self.ctx.new_page()
            page.bring_to_front()
            handle=identify(page)
            if not handle:
                session=self.ctx.new_cdp_session(page)
                window=session.send("Browser.getWindowForTarget")
                session.send("Browser.setWindowBounds",dict(windowId=window["windowId"],bounds=dict(left=60,top=60)))
                session.detach()
            self.window_ready(handle)
            self.attached=True
        else:
            page = self.ctx.new_page()
        if urlsplit(url).hostname == "detail.1688.com":
            from .thumbnails import observe
            observe(page)
        self.pages[url] = page
        try:
            response = self.action(lambda: page.goto(url, wait_until="domcontentloaded", timeout=30000))
        except Exception as exc:
            code = re.search(r"net::ERR_[A-Z0-9_]+", str(exc))
            reason = code.group() if code else "页面超时或已关闭"
            raise ValueError(f"打开 {urlsplit(url).hostname} 失败（{reason}），请检查网络及专用窗口。") from exc
        if response and response.status in (403, 429):
            self.blocked = True
            raise ValueError("平台限制访问，已暂停。请稍后人工核实")
        return page

    def check(self, page, domain):
        host = urlsplit(page.url).hostname or ""
        if not (host == domain or host.endswith("." + domain)):
            raise ValueError("请完成登录并返回商品页面")
        text = page.locator("body").inner_text(timeout=5000)
        if "非法访问" in text or "请使用正常浏览器" in text:
            self.blocked = True
            raise ValueError("平台限制了专用浏览器访问，已暂停。请按平台提示处理，勿重复尝试。")
        if "验证码拦截" in page.title() or "/punish" in page.url or re.search("访问过于频繁|安全验证|滑动验证|请先登录|操作频繁|账号存在风险", text):
            self.blocked = True
            raise ValueError("请人工完成验证或等待限制解除")
        return text

    def session(self, url, confirmed):
        if not confirmed:
            self.open(url)
            return False
        page = self.pages.get(url)
        if not page or page.is_closed():
            raise ValueError("会话已关闭，请重新打开商品")
        text = self.check(page, "1688.com")
        if re.search(r"(?m)^\s*(登录|请登录|免费登录)\s*$", text):
            raise ValueError("商品页仍显示未登录，请在专用窗口登录后返回商品页")
        if urlsplit(page.url).path != urlsplit(url).path:
            raise ValueError("当前商品与任务不一致")
        self.blocked = False
        return True

    def close(self):
        if self.ctx:
            self.ctx.close()
        if self.driver:
            self.driver.stop()
        self.ctx = self.driver = None
        self.pages.clear()
        self.attached=False
        self.login_page = None
