"""Read the signed-in seller's active listings and confirm their public copy."""
import re
from urllib.parse import urlsplit

from ..domain.item import item_id, seller_matches
from .seller import EDITOR, quick_entry

MANAGE = "https://seller.goofish.com/?site=COMMONPRO#/seller-item/goods-manage"


def finished(page):
    if page.is_closed():
        return True
    page.wait_for_timeout(50)
    if urlsplit(page.url).fragment.startswith(("/seller-item/goods-manage","/seller-item/success","/seller-item/publish-success")):
        return True
    return (page.get_by_text(re.compile("^(?:商品)?发布成功")).first.is_visible()
            or page.evaluate("Boolean(window.__xyListingClicked)")
            or (page.locator(EDITOR).count()==1 and not page.locator(EDITOR).inner_text().strip()))


def active_rows(browser):
    page=browser.open(MANAGE)
    try:
        page.wait_for_timeout(2600)
        entry=quick_entry(browser,page)
        if entry is not None:
            browser.action(lambda:entry.click(timeout=4000))
            page.wait_for_timeout(3000)
        u=urlsplit(page.url)
        if (u.scheme!="https" or u.hostname!="seller.goofish.com"
                or u.fragment.split("?")[0]!="/seller-item/goods-manage"):
            raise ValueError("请先登录闲鱼卖家工作台")
        browser.check(page,"goofish.com")
        rows=page.locator("tr[data-row-key]:visible")
        rows.first.wait_for(timeout=6000)
        result={}
        for row in rows.all():
            key=row.get_attribute("data-row-key")
            text=row.inner_text()
            if not re.fullmatch(r"[1-9]\d{0,19}",key or "") or "下架" not in text:
                continue
            head,sep,tail=text.partition("商品ID")
            if sep and tail.strip().split()[:1]==[key]:
                stamp=re.search(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d",tail)
                result[key]=("".join(head.split()).rstrip(".…"),stamp[0] if stamp else "")
        return result
    finally:
        if not page.is_closed() and urlsplit(page.url).fragment.startswith("/seller-item/goods-manage"):
            page.close()


def detail_matches(browser,key,jobs):
    page=browser.open("https://www.goofish.com/item?id="+key)
    try:
        page.wait_for_timeout(2300)
        for _ in range(5):
            text=browser.check(page,"goofish.com")
            if item_id(page.url)!=key:
                return []
            matches=[j["id"] for j in jobs if seller_matches(j,text)]
            if matches:
                return matches
            page.wait_for_timeout(600)
        return []
    finally:
        if not page.is_closed() and not browser.blocked:
            page.close()
