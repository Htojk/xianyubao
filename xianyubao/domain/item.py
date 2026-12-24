import re
from urllib.parse import parse_qs, urlsplit


def seller_matches(job,text):
    # Seller detail pages display the published copy, not 1688's internal
    # grouping labels or raw packaging strings. Normalize layout whitespace.
    def compact(s):
        return "".join(s.split())
    from .copy import review
    body=compact(review(job,job["draft"]))
    return bool(body) and body in compact(text)


def confirm_item(job, text):
    if job.get("seller"):
        account=job.get("account","").strip()
        if not account or account not in {line.strip() for line in text.splitlines()}:
            raise ValueError("未找到匹配的卖家昵称，请检查登录、详情页及账号")
        if not seller_matches(job,text):
            raise ValueError("详情页与本组发布文案不符，请确认商品链接及正文")
        return
    specs=[row["spec"] for row in job.get("members",[])] or [job["variant"]]
    if not all(v in text for v in [job["account"],job["title"][:8],*specs]):
        raise ValueError("详情的账号、规格或商品名未匹配，不予绑定")


def item_id(text):
    text = text.strip()
    if re.fullmatch(r"[1-9][0-9]{0,19}",text):
        return text
    ids = set()
    for url in re.findall(r"https?://[^\s，。]+",text):
        u = urlsplit(url)
        if u.netloc not in ("www.goofish.com","goofish.com","h5.m.goofish.com","h5.m.taobao.com"):
            continue
        if u.path not in ("/item","/item/","/item/index.html","/idle/item/index.html"):
            continue
        for key in ("id","itemId"):
            for value in parse_qs(u.query).get(key,[]):
                if re.fullmatch(r"[1-9][0-9]{0,19}",value):
                    ids.add(value)
    if len(ids)!=1:
        raise ValueError("请粘贴唯一的闲鱼商品 ID 或完整详情链接，短链请先手动打开")
    return ids.pop()
