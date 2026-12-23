import re
from urllib.parse import parse_qs, urlsplit


def confirm_item(job, text):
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
