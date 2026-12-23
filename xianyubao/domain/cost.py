import re


def cents(value):
    if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,2})?", value):
        raise ValueError("金额须为非负数，最多两位小数")
    a, _, b = value.partition(".")
    return int(a)*100 + int(b.ljust(2,"0"))


def costs(text):
    rows = [s.split() for s in text.splitlines() if s.strip()]
    if not rows or len(rows[0]) != 3 or not all(v.isdecimal() for v in rows[0][1:]):
        raise ValueError("请填写地区、起批量、库存")
    _, minimum, stock = rows[0]
    if int(minimum) != 1:
        raise ValueError("不支持单件采购，禁止单件报价")
    quotes = {}
    for fields in rows[1:]:
        if len(fields) != 4:
            raise ValueError("请逐档补全数量、单价、运费和其他费用，无费用填0")
        q, price, shipping, fee = fields
        if q not in ("1","3","5","10") or q in quotes or not cents(price):
            raise ValueError("数量重复、档位或采购单价无效")
        if int(q) > int(stock):
            raise ValueError("库存不足")
        quotes[q] = int(q)*cents(price)+cents(shipping)+cents(fee)
    if set(quotes) not in ({"1"},{"1","3","5","10"}):
        raise ValueError("仅支持单件或完整四档")
    return quotes
