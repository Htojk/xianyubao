import re
from datetime import datetime, timezone


def snapshot(title, text, images):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    specs = next((lines[i+1].split("、") for i,s in enumerate(lines[:-1])
                  if s=="规格" and "、" in lines[i+1]), [])
    lines = [s + lines[i+1] if s in ("¥","￥") and i+1<len(lines) else s
             for i,s in enumerate(lines)]
    return dict(specs=specs,title=title.split(" - ")[0], captured=datetime.now(timezone.utc).isoformat(),
                evidence=[s[:160] for s in lines if len(s)<90 and re.search(r"运费|库存|起批|包邮|¥|￥|元|件起|颜色|规格|店铺", s)][:80],
                photos=list(dict.fromkeys(images))[:40])


def collect(browser, url):
    browser.session(url, True)
    page = browser.pages[url]
    images = page.locator("img").evaluate_all("""els => els.filter(e=>
        e.naturalWidth>=300 && e.naturalHeight>=300 && e.currentSrc.startsWith('https://'))
        .map(e=>e.currentSrc)""")
    title = page.title()
    if not title or "登录" in title:
        raise ValueError("请完成登录，等待详情加载后再采集")
    return snapshot(title, browser.check(page, "1688.com"), images)
