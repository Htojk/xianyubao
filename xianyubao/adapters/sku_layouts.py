def visible_rows(page):
    return page.evaluate(r"""() => {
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
        const axis = e => pick(e.closest('.feature-item') || e,'.feature-item-label').slice(0,24);
        return {filters:find(".module-od-sku-selection .transverse-filter .sku-filter-button").map(e=>({axis:axis(e),name:pick(e,".label-name"),image:image(e),active:e.classList.contains("active")})),
            native:rows.length>0,shop:pick(document,'[class*="company-name"],[class*="companyName"],[class*="shop-name"],[class*="shopName"]'),
            price:pick(document,'.module-od-main-price .price-comp') || pick(document,'.module-od-main-price .price-info'),
            rows:(rows.length ? rows : find(fallback)).map(e=>{
                const cells = [...e.querySelectorAll('.item-price-stock')].filter(visible);
                const values = cells.map(c=>c.innerText.trim());
                return {
                    axis:axis(e),sku:e.dataset.skuId||'', image:image(e),
                    spec:pick(e,'.item-label') || pick(e,'[class*="name" i],td:first-child'),
                    price:cells.length ? values.find(v=>/^[¥￥]/.test(v))||'' : pick(e,'[class*="price" i]'),
                    stock:cells.length ? values.find(v=>/^库存/.test(v))||'' : pick(e,'[class*="stock" i],[class*="inventory" i]')
                };
            })};
    }""")


FILTER = ".module-od-sku-selection .transverse-filter .sku-filter-button:visible"


def filtered_rows(raw, page, browser, url):
    options = raw["filters"]
    names = [o["name"] for o in options]
    if (not all(names) or len(set(names)) != len(names)
            or page.locator(".module-od-sku-selection .transverse-filter:visible").count()!=1):
        raise ValueError("存在多层或重名规格，请核对商品页面")
    if not raw["rows"]:
        # A button-only page exposes names and images, not per-option quotes.
        return dict(raw, layout="规格按钮", native=True, rows=[
            dict(spec=o["name"], axis=o["axis"], image=o["image"], sku="", price="", stock="")
            for o in options])
    combined = []
    for i, name in enumerate(names):
        if i or not options[i]["active"]:
            button = page.locator(FILTER).nth(i)
            def select():
                browser.session(url, True)
                if button.locator(".label-name").inner_text(timeout=3000).strip()!=name:
                    raise ValueError("规格顺序已变化，请重试")
                button.click(timeout=5000)
            browser.action(select)
        # The active button can change before the corresponding rows finish rendering.
        current = None
        for delay in (650, 350, 500, 800, 1200):
            page.wait_for_timeout(delay)
            browser.session(url, True)
            observed = visible_rows(page)
            if (observed == current and observed["rows"]
                    and [o["name"] for o in observed["filters"] if o["active"]]==[name]):
                break
            current = observed
        else:
            raise ValueError(f"「{name}」的规格尚未稳定，请检查页面后重试")
        active = [o for o in current["filters"] if o["active"]]
        if [o["name"] for o in current["filters"]]!=names:
            raise ValueError(f"未能核实「{name}」的规格，请检查页面后重试")
        for row in current["rows"]:
            if not row["spec"]:
                raise ValueError("包装规格未加载完成")
            combined.append(dict(row, spec=name+" / "+row["spec"],
                                 dimensions=[[active[0]["axis"],name],[row["axis"],row["spec"]]],
                                 image=(active[0]["image"] if len(current["rows"])==1 else "") or row["image"] or active[0]["image"]))
    if len({row["spec"] for row in combined}) != len(combined):
        raise ValueError("组合规格重名，请核对页面")
    return dict(raw, layout="双层联动", rows=combined, native=True)


def flat_rows(raw, page, browser, url):
    return dict(raw, layout="单层列表" if raw["native"] else "通用规格表")


# The first matching reader owns the entire SKU area. Never downgrade a failed
# multi-axis read to the rows of just the currently selected option.
READERS = (
    (lambda raw: bool(raw["filters"]), filtered_rows),
    (lambda raw: bool(raw["rows"]), flat_rows),
)


def read_layout(page, browser, url):
    raw = visible_rows(page)
    for matches, read in READERS:
        if matches(raw):
            return read(raw, page, browser, url)
    return dict(raw, layout="规格文本")
