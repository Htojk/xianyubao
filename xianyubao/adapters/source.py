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
    raw = page.evaluate(r"""() => {
        const visible = e => e.getClientRects().length && e.offsetHeight && getComputedStyle(e).visibility==="visible";
        const pick = (e,s) => Array.from(e.querySelectorAll(s)).find(visible)?.innerText?.trim() || '';
        const native = '.module-od-sku-selection .expand-view-item';
        const fallback = '[data-sku-id],.sku-table tr,[class*="skuItem"],[class*="sku-item"],[class*="sku-row"]';
        const find = s => [...document.querySelectorAll(s)].filter(visible);
        const rows = find(native);
        function image(e) {
            const img = e.querySelector('img');
            const bg = e.querySelector('[style*="background-image"]');
            const src = bg && getComputedStyle(bg).backgroundImage.match(/^url\(["']?([^"']+)["']?\)$/)?.[1];
            for (const value of [img?.dataset.src, img?.dataset.lazySrc, img?.currentSrc, img?.getAttribute('src'), src]) {
                if (!value || !/^(https?:)?\/\//i.test(value)) continue;
                try {
                    const url = new URL(value, document.baseURI);
                    if (!url.username && !url.password) return url.href;
                } catch {}
            }
            return '';
        }
        return {native:rows.length>0,shop:pick(document,'[class*="company-name"],[class*="companyName"],[class*="shop-name"],[class*="shopName"]'),
            price:pick(document,'.module-od-main-price .price-comp') || pick(document,'.module-od-main-price .price-info'),
            rows:(rows.length ? rows : find(fallback)).map(e=>{
                const cells = [...e.querySelectorAll('.item-price-stock')].filter(visible);
                const values = cells.map(c=>c.innerText.trim());
                return {
                    sku:e.dataset.skuId||'', image:image(e),
                    spec:pick(e,'.item-label') || pick(e,'[class*="name" i],td:first-child'),
                    price:cells.length ? values.find(v=>/^[¥￥]/.test(v))||'' : pick(e,'[class*="price" i]'),
                    stock:cells.length ? values.find(v=>/^库存/.test(v))||'' : pick(e,'[class*="stock" i],[class*="inventory" i]')
                };
            })};
    }""")
    def exact(pattern, strings):
        matches={m[1] for s in strings if (m:=re.fullmatch(pattern,s))}
        return matches.pop() if len(matches)==1 else ""
    evidence=snap["evidence"]
    minimum=exact(r"(\d+)\s*(?:件|个|套|盒|包|双|只|组)起批",evidence)
    shipping=exact(r"运费\s*[¥￥]?\s*(\d+(?:\.\d{1,2})?)元?",evidence)
    if not shipping and "包邮" in evidence:
        shipping="0"
    offers={}
    images={}
    for row in raw["rows"]:
        name=row["spec"]
        if not name or len(name)>100 or "\n" in name:
            continue
        info=dict(sku=row["sku"],minimum=minimum,shipping=shipping,
                  price=exact(r"[￥¥]?\s*(\d+(?:\.\d{1,2})?)元?",[row["price"]]),
                  stock=exact(r"(?:库存)?\s*(\d+)\s*[件个套盒包双只组]?",[row["stock"]]))
        if name in offers and (offers[name]!=info or images.get(name,"")!=row["image"]):
            offers[name]={}
            images.pop(name,None)
        else:
            offers[name]=info
            if row["image"]:
                images[name]=row["image"]
    specs=list(offers) if raw["native"] and offers else list(dict.fromkeys([*offers,*snap["specs"]])) or [""]
    for spec in specs:
        offers.setdefault(spec,dict(minimum=minimum,shipping=shipping))
    price=re.sub(r"\s+", "", raw["price"]).removeprefix("价格")
    if not re.fullmatch(r"[¥￥]?\d+(?:\.\d{1,2})?(?:[~～-][¥￥]?\d+(?:\.\d{1,2})?)?起?",price):
        price=""
    return dict(snap,specs=specs,offers=offers,shop=raw["shop"][:100],
                spec_images=images,display_price=price)


def collect(browser, url):
    browser.session(url, True)
    page = browser.pages[url]
    # Allow the dynamic SKU table to mount after the session check.
    from playwright.sync_api import TimeoutError
    try:
        page.locator(".module-od-sku-selection .expand-view-item, [data-sku-id], .sku-table tr").first.wait_for(
            state="visible", timeout=2500)
    except TimeoutError:
        pass
    images = page.locator("img").evaluate_all("""els => els.filter(e=>
        e.naturalWidth>=300 && e.naturalHeight>=300 && e.currentSrc.startsWith('https://'))
        .map(e=>e.currentSrc)""")
    gallery = page.locator(".od-gallery-list img, .module-od-picture-gallery img.preview-img, [data-gallery] img, .product-gallery img, .main-images img").evaluate_all(
        """els => [...new Set(els.map(e=>e.currentSrc || e.src).filter(u=>u.startsWith('https://')))]""")
    title = page.title()
    if not title or "登录" in title:
        raise ValueError("请完成登录，等待详情加载后再采集")
    from .thumbnails import cache
    snap = details(page,snapshot(title, browser.check(page, "1688.com"), images))
    snap["gallery"] = gallery[:120]
    snap["gallery_cache"] = cache(page, snap["gallery"], browser.root, gallery=True)
    snap["thumbnails"] = cache(page, snap["spec_images"].values(), browser.root)
    return snap
