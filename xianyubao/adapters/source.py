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


def details(page, snap):
    raw = page.evaluate("""() => {
        const visible = e => e.getClientRects().length && e.offsetHeight;
        const pick = (e,s) => Array.from(e.querySelectorAll(s)).find(visible)?.innerText?.trim() || '';
        const rows = [...document.querySelectorAll('[data-sku-id],.sku-table tr,[class*="skuItem"],[class*="sku-item"],[class*="sku-row"]')];
        return {shop:pick(document,'[class*="company-name"],[class*="companyName"],[class*="shop-name"],[class*="shopName"]'),
            rows:rows.filter(visible).map(e=>({
                sku:e.dataset.skuId||'',spec:pick(e,'[class*="name"],[class*="Name"],td:first-child'),
                price:pick(e,'[class*="price"],[class*="Price"]'),
                stock:pick(e,'[class*="stock"],[class*="Stock"],[class*="inventory"]')
            }))};
    }""")
    def exact(pattern, strings):
        matches={m[1] for s in strings if (m:=re.fullmatch(pattern,s))}
        return matches.pop() if len(matches)==1 else ""
    evidence=snap["evidence"]
    minimum=exact(r"(\d+)\s*件起批",evidence)
    shipping=exact(r"运费\s*[¥￥]?\s*(\d+(?:\.\d{1,2})?)元?",evidence)
    if not shipping and "包邮" in evidence:
        shipping="0"
    offers={}
    for row in raw["rows"]:
        name=row["spec"]
        if not name or len(name)>100 or "\n" in name:
            continue
        info=dict(sku=row["sku"],minimum=minimum,shipping=shipping,
                  price=exact(r"[￥¥]?\s*(\d+(?:\.\d{1,2})?)元?",[row["price"]]),
                  stock=exact(r"(?:库存)?\s*(\d+)件?",[row["stock"]]))
        if name in offers and offers[name]!=info:
            offers[name]={}
        else:
            offers[name]=info
    specs=list(dict.fromkeys(snap["specs"] or offers))
    if not specs:
        specs=[""]
    for spec in specs:
        offers.setdefault(spec,dict(minimum=minimum,shipping=shipping))
    return dict(snap,specs=specs,offers=offers,shop=raw["shop"][:100])


def collect(browser, url):
    browser.session(url, True)
    page = browser.pages[url]
    images = page.locator("img").evaluate_all("""els => els.filter(e=>
        e.naturalWidth>=300 && e.naturalHeight>=300 && e.currentSrc.startsWith('https://'))
        .map(e=>e.currentSrc)""")
    title = page.title()
    if not title or "登录" in title:
        raise ValueError("请完成登录，等待详情加载后再采集")
    return details(page,snapshot(title, browser.check(page, "1688.com"), images))
