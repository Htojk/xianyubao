from ..domain.cost import cents
from ..domain.quotes import sale_price

PUBLISH = "https://www.goofish.com/publish"
TITLE = 'input[placeholder*="标题"],textarea[placeholder*="标题"]'
BODY = 'textarea[placeholder*="描述"],textarea[placeholder*="宝贝"],[contenteditable=true]'
PRICE = 'input[placeholder*="价格"]:not([placeholder*="原价"]),input[placeholder="0.00"]'
IMAGES = '[class*="imgList"] img,[class*="preview-container"] img,[class*="upload" i] img,.ant-upload-list-item img'


def verify(values, job, count, incomplete):
    if incomplete or count != len(job["images"]):
        raise ValueError("请补全必填项并检查上传预览，数量须与草稿一致")
    if cents(values["price"]) != job["prices"]["1"] or values["body"].strip()!=job["draft"].strip():
        raise ValueError("正文或售价不一致，请手动核对表单")
    if "title" in values and values["title"] != job["title"]:
        raise ValueError("标题不一致")


def candidates(browser, job):
    from ..domain.item import item_id
    matches = set()
    for page in browser.ctx.pages if browser.ctx else []:
        try:
            item = item_id(page.url)
        except ValueError:
            continue
        text = browser.check(page, "goofish.com")
        specs=[row["spec"] for row in job.get("members",[])] or [job["variant"]]
        if job["account"] in text and all(spec in text for spec in specs):
            matches.add(item)
    return sorted(matches)


def approve(page, account):
    import time
    if not account.strip() or account.strip() not in page.locator("body").inner_text():
        raise ValueError("请确认登录账号昵称在页面可见并输入相同昵称")
    return dict(account=account.strip(), approved_at=time.time())


def form(browser, job, fill=False):
    if getattr(browser,"owner",None)!=job["id"]:
        raise ValueError("请重新打开本任务的闲鱼发布页")
    page = browser.pages.get(PUBLISH)
    if not page or page.is_closed() or page.url.split("?")[0].rstrip("/") != PUBLISH:
        raise ValueError("请打开闲鱼发布页并登录")
    browser.check(page, "goofish.com")
    browser.blocked = False
    fields = {}
    for key, selector in (("title", TITLE),("body",BODY),("price",PRICE)):
        items = [el for el in page.locator(selector).all() if el.is_visible()]
        if not items and key=="title":
            continue
        if len(items)!=1:
            raise ValueError("无法唯一确认正文或价格输入框，请检查登录和页面布局")
        fields[key] = items[0]
    def read(el):
        return el.evaluate("e=>e.value ?? e.innerText")
    if fill:
        expected = dict(title=job["title"],body=job["draft"],price=sale_price(job["prices"]["1"]))
        for key,el in fields.items():
            value = read(el).strip()
            if not value:
                browser.action(lambda: el.fill(expected[key],timeout=6000))
    def count():
        return page.locator(IMAGES).evaluate_all("""els=>els.filter(e=>
            e.offsetWidth>0 && e.naturalWidth>=60 && e.naturalHeight>=60).length""")
    if fill and not count() and not page.locator('[class*="uploading"]').count():
        files = page.locator('input[type=file]')
        if files.count()==1:
            browser.action(lambda: files.set_input_files(job["images"]))
            page.wait_for_timeout(3000)
    incomplete = page.locator(':invalid:visible,[aria-invalid=true]:visible,.ant-message-error:visible,[class*="uploading"]:visible').count()
    verify({k:read(v) for k,v in fields.items()},job,count(),incomplete)
    return page
