import os
import re
import time
from urllib.parse import urlsplit


class Browser:
    def __init__(self, root, clock=time.monotonic, sleep=time.sleep):
        self.root, self.clock, self.sleep = root, clock, sleep
        self.last = clock()
        self.blocked = False
        self.ctx = self.driver = None
        self.pages = {}

    def action(self, fn):
        if self.blocked:
            raise ValueError("已暂停，请先人工处理验证或限流")
        self.sleep(max(0, 3 - (self.clock() - self.last)))
        try:
            return fn()
        finally:
            self.last = self.clock()

    def open(self, url):
        if not self.ctx:
            from playwright.sync_api import sync_playwright
            self.driver = sync_playwright().start()
            self.ctx = self.driver.chromium.launch_persistent_context(
                self.root / "profile", executable_path=os.getenv("XIANYUBAO_CHROMIUM"),
                headless=False, no_viewport=True)
        page = self.ctx.new_page()
        response = self.action(lambda: page.goto(url, wait_until="domcontentloaded", timeout=30000))
        self.pages[url] = page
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
        self.check(page, "1688.com")
        if urlsplit(page.url).path != urlsplit(url).path:
            raise ValueError("当前商品与任务不一致")
        self.blocked = False
        return True

    def close(self):
        if self.ctx:
            self.ctx.close()
        if self.driver:
            self.driver.stop()
