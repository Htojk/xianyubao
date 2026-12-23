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
                    headless=False, no_viewport=True)
            except Exception as exc:
                self.close()
                raise ValueError("专用浏览器启动失败。请先退出其他版本的闲鱼宝，再检查浏览器文件是否完整。") from exc
        if (url in self.pages and not self.pages[url].is_closed()
                and "goofish.com/publish" in url and self.pages[url].url.split("?")[0].rstrip("/")==url):
            self.pages[url].bring_to_front()
            return self.pages[url]
        page = self.ctx.new_page()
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
        self.login_page = None
