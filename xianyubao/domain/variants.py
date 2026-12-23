import re


def group(text):
    rows = [r.strip() for r in text.splitlines()]
    if len(rows) < 3 or not all(rows[:2]):
        raise ValueError("请填写商品名、店铺和至少一个规格")
    keep, excluded = {}, []
    for line in filter(None, rows[2:]):
        name, _, sku = line.partition("|")
        name, sku = name.strip(), sku.strip()
        if not name or re.fullmatch(r"规格\s*\d+", name) or re.search("补充液|替换装|配件|印泥油", name):
            excluded.append(line)
        elif name in keep or (sku and sku in keep.values()):
            raise ValueError("规格名称或 SKU 重复")
        else:
            keep[name] = sku
    if not keep:
        raise ValueError("没有可用主商品，请核实真实规格名称")
    return dict(title=rows[0], shop=rows[1], variants=keep, excluded=excluded)
