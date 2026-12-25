"""Professional seller workbench. No publish or submit operation here."""
import re
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import Error as PlaywrightError, TimeoutError as PlaywrightTimeout
from ..domain.cost import cents
from .photos import upload_image

URL="https://seller.goofish.com/?site=COMMONPRO#/seller-item/publish"
EDITOR='[contenteditable="true"][class*="editor"]:visible'
UPLOAD='input[type=file][accept*="image"]'
PROP="#itemProperties_0_propertyName"
VALUES='input[id^="itemProperties_0_propertyValues_"][id$="_propertyValue"]'
TABLE='tr.ant-table-row:visible'


def check_page(browser,page):
    u=urlsplit(page.url)
    if u.scheme!="https" or u.hostname!="seller.goofish.com" or u.fragment.split("?")[0]!="/seller-item/publish":
        raise ValueError("请在专用浏览器登录闲鱼卖家工作台并进入商品发布")
    browser.check(page,"goofish.com")


def quick_entry(browser,page):
    """Only accept the official remembered-account prompt, never a generic submit."""
    u=urlsplit(page.url)
    if (u.scheme!="https" or u.hostname!="seller.goofish.com"
            or u.fragment.split("?")[0].rstrip("/") not in ("/login","/seller-item/publish")):
        return None
    matches=[]
    for frame in page.frames:
        src=urlsplit(frame.url)
        if frame!=page.main_frame:
            if (src.scheme!="https" or src.hostname!="passport.goofish.com"
                    or src.path!="/mini_login.htm" or not frame.frame_element().is_visible()):
                continue
        button=frame.get_by_role("button",name="快速进入",exact=True).filter(visible=True)
        if not button.count():
            continue
        if (button.count()!=1 or not button.is_enabled()
                or not frame.get_by_text("其他账号登录",exact=True).first.is_visible()):
            return None
        browser.check(page,"goofish.com")
        if frame!=page.main_frame:
            browser.check(frame,"goofish.com")
        matches.append(button)
    return matches[0] if len(matches)==1 else None


def open_seller(browser):
    page=browser.open(URL)
    page.wait_for_timeout(2600)
    clicked=False
    redirected=False
    for _ in range(40):
        page.wait_for_timeout(400)
        try:
            if page.locator(EDITOR).count():
                check_page(browser,page)
                return page
            if not clicked and quick_entry(browser,page) is not None:
                def enter():
                    nonlocal clicked
                    current=quick_entry(browser,page)
                    if current is not None:
                        clicked=True
                        current.click(timeout=3500)
                browser.action(enter)
                continue
            u=urlsplit(page.url)
            if (not redirected and u.scheme=="https" and u.hostname=="seller.goofish.com"
                    and u.fragment.split("?")[0] not in ("/login","/seller-item/publish")
                    and page.get_by_text("商品发布",exact=True).first.is_visible()):
                redirected=True
                browser.action(lambda:page.goto(URL,wait_until="domcontentloaded",timeout=15000))
        except PlaywrightError:
            if page.is_closed():
                break
            # The login frame is detached during the redirect. Never click twice.
            continue
    raise ValueError("未进入商品发布页，请在专用窗口完成扫码或验证，进入商品发布后重试")


def validate_files(data,root):
    for value in set(data["photos"]+[r["image"] for r in data["rows"]]):
        p=Path(value).resolve()
        if (p.parent not in (root.resolve()/"gallery",root.resolve()/"thumbs")
                or not re.fullmatch(r"[a-f0-9]{64}\.(png|jpg)",p.name) or not p.is_file()):
            raise ValueError("规格图片未缓存或路径不属于本地素材，请重新采集")


def wait_images(scope,count):
    # The upload control can disappear when the gallery reaches its limit.
    scope.locator('img:visible,[style*="background-image"]:visible').nth(count-1).wait_for(timeout=25000)
    for _ in range(40):
        loaded=scope.locator('img:visible').evaluate_all(
            "els=>els.filter(e=>e.complete && e.offsetWidth>=24 && e.offsetHeight>=24 && e.naturalWidth>=40 && e.naturalHeight>=40 && !e.closest('.ant-upload-select')).length")
        if not loaded:
            loaded=scope.locator('[style*="background-image"]:visible').evaluate_all(
                """els=>els.filter(e=>getComputedStyle(e).backgroundImage.startsWith('url(')).length""")
        if loaded==count and not scope.locator('.ant-upload-list-item-uploading:visible,[class*="uploading"]:visible').count():
            return
        scope.page.wait_for_timeout(400)
    raise ValueError("图片预览数与素材不符，请检查上传结果")


def description_text(value):
    # Chromium may add blank lines between contenteditable block elements.
    lines=value.replace("\u200b","").replace("\xa0"," ").splitlines()
    return "\n".join(line.strip() for line in lines if line.strip())


def ensure_description(page,body,action, *, repair=False):
    editor=page.locator(EDITOR)
    expected=description_text(body)
    if not expected:
        raise ValueError("商品描述为空，请先保存文案")

    def read():
        actual=description_text(editor.inner_text())
        # Check the platform's own counter too: rendered DOM can outlive a
        # React state reset, especially when the main pictures finish loading.
        region=editor.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' ant-form-item ')][1]")
        count=None
        if region.count():
            matches=re.findall(r"(\d+)\s*/\s*1500\b",region.inner_text())
            if matches:
                count=int(matches[-1])
        return actual,count

    actual,count=read()
    if actual and actual!=expected:
        raise ValueError("工作台已有不同的宝贝描述，已保留原文，请核对")
    if repair and (not actual or count==0):
        def write():
            editor.focus()
            if description_text(editor.inner_text()) not in ("",expected):
                raise ValueError("描述已被修改，请手工核对")
            editor.press("Control+a")
            page.keyboard.insert_text(body)
            editor.blur()
        action(write)
        page.wait_for_timeout(750)
    for _ in range(6):
        actual,count=read()
        if actual==expected and count!=0:
            return
        page.wait_for_timeout(300)
    raise ValueError("闲鱼未保存完整描述，请在宝贝描述中核对正文及字数")


def repair_description(browser,job):
    from ..domain.copy import review
    page=browser.pages.get("seller:"+job["id"])
    if not page or page.is_closed():
        raise ValueError("原窗口已关闭。确认尚未发布后，可解除填写记录并重新填写。")
    check_page(browser,page)
    page.bring_to_front()
    body=review(job,job["draft"])
    def action(fn):
        def guarded():
            check_page(browser,page)
            fn()
        browser.action(guarded)
    ensure_description(page,body,action,repair=True)


def select_location(page, action, target):
    city = target.get("city")
    if not city:
        return "未识别发货市，请核对所在地"
    if city in ("市辖区","县"):
        city = target["province"]
    if "直辖县" in city:
        city = target["district"]
    page.seller_stage = "选择宝贝所在地 "+city
    field = page.locator('[class*="addressWrap--"]:visible')
    field.wait_for()
    action(field.click)
    modal = page.locator(".ant-modal:visible").filter(has_text="宝贝所在地")
    search = modal.get_by_placeholder("搜索地点")
    search.wait_for()
    # The map's city-only suggestion has no selectable point.
    for query in (city,city+"博物馆",city+"公园"):
        action(lambda:search.fill(query))
        page.wait_for_timeout(1300)
        choices = page.locator(".auto-item:visible")
        names = choices.all_inner_texts()
        valid = [n.strip() for n in names if n.startswith(city.rstrip("市"))
                 and n.strip() not in (city,city.rstrip("市"))
                 and not re.search("驻|办事处|分公司",n)]
        if not valid:
            continue
        name = next((n for n in valid if re.search("公园|广场|博物馆|图书馆",n)),valid[0])
        option = choices.filter(has_text=re.compile("^"+re.escape(name)+"$")).first
        action(option.click)
        modal.wait_for(state="hidden",timeout=5000)
        if name not in field.inner_text():
            raise ValueError("所在地回读不一致，请核对发货城市")
        return city+" · "+name
    raise ValueError("未找到匹配发货城市的地点，请在工作台核对")


def fill(browser,page,data):
    page.set_default_timeout(6500)
    def action(fn):
        def guarded():
            check_page(browser,page)
            return fn()
        return browser.action(guarded)
    page.seller_stage="检查卖家登录和空表"
    page.evaluate(r"""() => document.addEventListener('click', e => {
        if (e.target.closest('button')?.innerText.replace(/\s/g,'') === '发布')
            window.__xyListingClicked = true
    }, true)""")
    editor=page.locator(EDITOR)
    try:
        editor.wait_for(timeout=12000)
    except PlaywrightTimeout:
        raise ValueError("请在专用浏览器登录闲鱼专业工作台后重试") from None
    check_page(browser,page)
    gallery=page.locator('.ant-form-item').filter(has_text="宝贝图片")
    if gallery.count()!=1:
        gallery=page.locator(UPLOAD).first.locator("xpath=ancestor::*[contains(@class,'ant-form-item-control-input-content')][1]")
    if (gallery.count()!=1 or gallery.locator(UPLOAD).count()!=1 or gallery.locator('img:visible,[style*="background-image"]:visible').evaluate_all(
                "els=>els.some(e=>!e.closest('.ant-upload-select') && e.offsetWidth>=40 && e.offsetHeight>=40)")
            or editor.inner_text().strip() or page.locator(PROP+":visible").count()
            or any(e.input_value() for e in page.locator('input[placeholder="0.00"]:visible').all())):
        raise ValueError("工作台不是空白表单或无法确认图片区域，已停止填写")
    page.seller_stage="上传主图"
    file=gallery.locator(UPLOAD)
    if file.evaluate("e=>e.multiple"):
        action(lambda:file.set_input_files([upload_image(p) for p in data["photos"]]))
    else:
        for i,path in enumerate(data["photos"]):
            action(lambda:file.set_input_files(upload_image(path)))
            wait_images(gallery,i+1)
    wait_images(gallery,len(data["photos"]))
    page.seller_stage="填写宝贝描述"
    ensure_description(page,data["body"],action,repair=True)
    location=data.get("location") or {}
    page.seller_location_status = select_location(page,action,location)
    rows=data["rows"]
    if len(rows)>1:
        action(page.locator("button").filter(has_text="添加规格类型").click)
        axis=data["axis"]
        page.seller_stage="选择规格类型 "+axis
        selector=page.locator(PROP)
        action(selector.click)
        if selector.is_editable():
            action(lambda:selector.fill(axis))
        option=page.locator(".ant-select-item-option:visible").filter(has_text=re.compile("^"+re.escape(axis)+"$"))
        # Ant Design may render only the visible slice of its option list.
        if not selector.is_editable():
            for _ in range(24):
                if option.count():
                    break
                action(lambda:selector.press("ArrowDown"))
        try:
            option.wait_for(timeout=3000)
            action(option.click)
        except PlaywrightTimeout:
            raise ValueError(f"工作台未找到规格类型「{axis}」，请核对可用选项") from None
        switch=page.locator("#itemProperties_0_supportImage")
        switch.wait_for()
        if switch.get_attribute("aria-checked")!="true":
            action(switch.click)
        if switch.get_attribute("aria-checked")!="true":
            raise ValueError("请开启规格图片")
        for i,row in enumerate(rows):
            page.seller_stage=f"填写规格和图片 {i+1}/{len(rows)} · {row['label']}"
            field=page.locator(VALUES).nth(i)
            field.wait_for()
            if field.input_value() or axis not in (field.get_attribute("placeholder") or ""):
                raise ValueError("规格类型或已有规格值不符，请核对工作台")
            action(lambda:field.fill(row["label"]))
            action(field.blur)
            box=field.locator("..")
            upload=box.locator(UPLOAD)
            upload.wait_for(state="attached")
            if field.input_value()!=row["label"]:
                raise ValueError("规格名称过长或被平台修改，请检查")
            action(lambda:upload.set_input_files(upload_image(row["image"])))
            wait_images(box,1)
    def inputs(row):
        if len(rows)==1:
            return page.locator('input[placeholder="0.00"]:visible').first,page.locator('input[placeholder="1"]:visible')
        line=page.locator(TABLE).filter(has=page.locator("td:first-child").filter(
            has_text=re.compile(r"^\s*"+re.escape(row["label"])+r"\s*$")))
        return line.locator('input[placeholder="0.00"]'),line.locator('input[placeholder="0"]')
    for row in rows:
        page.seller_stage="填写售价库存 · "+row["label"]
        price,stock=inputs(row)
        action(lambda:price.fill(row["price"]))
        action(lambda:stock.fill(row["stock"]))
        stock.blur()
    page.seller_stage="回读表单"
    page.wait_for_timeout(900)
    check_page(browser,page)
    ensure_description(page,data["body"],action,repair=True)
    wait_images(gallery,len(data["photos"]))
    if len(rows)>1 and page.locator(TABLE).count()!=len(rows):
        raise ValueError("工作台价格行数量不符")
    for i,row in enumerate(rows):
        price,stock=inputs(row)
        if cents(price.input_value())!=cents(row["price"]) or stock.input_value()!=row["stock"]:
            raise ValueError(f"{row['label']} 的价格或库存回读不一致")
        if len(rows)>1:
            field=page.locator(VALUES).nth(i)
            if field.input_value()!=row["label"]:
                raise ValueError("规格顺序或名称发生变化")
            wait_images(field.locator(".."),1)
    if page.locator('.ant-form-item-explain-error:visible,.ant-message-error:visible,[aria-invalid=true]:visible,:invalid:visible').count():
        raise ValueError("请检查工作台校验提示和必填项")
    ensure_description(page,data["body"],action)
    publish=page.get_by_role("button",name="发布",exact=True)
    if publish.count()!=1 or not publish.is_enabled():
        raise ValueError("工作台发布按钮尚未启用，请核对商品属性、发货设置及所在地")
    return len(rows)
