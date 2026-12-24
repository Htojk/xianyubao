import re
from datetime import datetime, timezone

from ..domain.freight import freight, estimate
from ..domain.location import from_text as location_from_text, label as location_label
from .sku_layouts import read_layout


def snapshot(title, text, images):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    specs = next((lines[i+1].split("、") for i,s in enumerate(lines[:-1])
                  if s=="规格" and "、" in lines[i+1]), [])
    # Freight widgets sometimes render label, currency and amount on separate lines.
    for i, line in enumerate(lines):
        if re.fullmatch(r"(?:运费|快递费|邮费)\s*[:：]?\s*[¥￥]?",line):
            for end in range(min(i+4,len(lines)-1),i,-1):
                parts=lines[i:end+1]
                if any(a[-1:].isdigit() and b[:1].isdigit() for a,b in zip(parts,parts[1:])):
                    continue
                value="".join(parts)
                if freight([value]):
                    lines[i:end+1]=[value]+[""]*(end-i)
                    break
        elif i+1<len(lines) and lines[i+1] in ("起","元起") and freight([line+"起"]):
            lines[i]+=lines[i+1]
            lines[i+1]=""
    lines = [s + lines[i+1] if s in ("¥","￥") and i+1<len(lines) else s
             for i,s in enumerate(lines)]
    return dict(specs=specs,title=title.split(" - ")[0], captured=datetime.now(timezone.utc).isoformat(),
                location=location_from_text(lines),
                evidence=[s[:160] for s in lines if len(s)<90 and re.search(r"运费|快递费|邮费|免邮|库存|起批|包邮|¥|￥|元|件起|颜色|规格|店铺|产地|发货地|发货地址|所在地|经营地址", s)][:120],
                photos=list(dict.fromkeys(images))[:40])


def details(page, snap, browser, url):
    raw = read_layout(page, browser, url)
    def exact(pattern, strings):
        matches={m[1] for s in strings if (m:=re.fullmatch(pattern,s))}
        return matches.pop() if len(matches)==1 else ""
    evidence=snap["evidence"]
    minimum=exact(r"(\d+)\s*(?:件|个|套|盒|包|双|只|组|瓶|支|袋|罐)起批",evidence)
    charge=freight(evidence)
    shipping="" if estimate(charge) else charge
    offers={}
    images={}
    for row in raw["rows"]:
        name=row["spec"]
        if not name or len(name)>100 or "\n" in name:
            if raw["filters"]:
                raise ValueError("组合规格过长或格式异常，请核对页面")
            continue
        info=dict(sku=row["sku"],minimum=minimum,shipping=shipping,
                  price=exact(r"[￥¥]?\s*(\d+(?:\.\d{1,2})?)元?",[row["price"]]),
                  stock=exact(r"(?:库存)?\s*(\d+)\s*[件个套盒包双只组瓶支袋罐]?",[row["stock"]]))
        if name in offers and (offers[name]!=info or images.get(name,"")!=row["image"]):
            offers[name]={}
            images.pop(name,None)
        else:
            offers[name]=info
            if row["image"]:
                images[name]=row["image"]
    specs=list(offers) if raw["native"] and offers else list(dict.fromkeys([*offers,*snap["specs"]]))
    if not any(specs):
        raise ValueError("未识别到商品规格，可能是新布局或页面尚未加载，请核对商品页后再试")
    if not offers:
        raw["layout"]="规格文本"
    for spec in specs:
        offers.setdefault(spec,dict(minimum=minimum,shipping=shipping))
    price=re.sub(r"\s+", "", raw["price"]).removeprefix("价格")
    if not re.fullmatch(r"[¥￥]?\d+(?:\.\d{1,2})?(?:[~～-][¥￥]?\d+(?:\.\d{1,2})?)?起?",price):
        price=""
    dimensions = {r["spec"]:r.get("dimensions", [[r["axis"],r["spec"]]])
                  for r in raw["rows"] if r["spec"] in offers and (r.get("dimensions") or r["axis"])}
    location = snap.get("location") or location_from_text(snap["evidence"])
    location["label"] = location_label(location)
    return dict(snap,freight=charge,dimensions=dimensions,layout=raw["layout"],specs=specs,offers=offers,shop=raw["shop"][:100],
                spec_images=images,display_price=price,location=location)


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
    snap = details(page,snapshot(title, browser.check(page, "1688.com"), images), browser, url)
    snap["gallery"] = gallery[:120]
    snap["gallery_cache"] = cache(page, snap["gallery"], browser.root, gallery=True)
    snap["thumbnails"] = cache(page, snap["spec_images"].values(), browser.root)
    return snap
