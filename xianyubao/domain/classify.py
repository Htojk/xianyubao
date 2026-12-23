import re


def clean(value,limit=64):
    if not isinstance(value,str) or not value.strip() or len(value)>limit or any(
            not ch.isprintable() for ch in value):
        raise ValueError("模型返回了无效名称")
    return value.strip()


def classify(snap, model):
    specs=snap.get("specs") or []
    title=re.sub("批发|厂家直销|现货供应","",snap["title"]).strip()[:50] or snap["title"][:50]
    names=["" if re.search("替换装|印泥油|补充液|配件",v) else title for v in specs]
    source="本地规则 · 未启用模型"
    try:
        result=model.ask(
            '提炼真实简短商品名。按用途、款式和产品类型拆分成可独立售卖的产品。'
            '同款不同尺寸或颜色用同一个产品名。配件、补充装单独排除。'
            '按输入顺序逐项返回，不增删原始规格。格式 {"name":"总名称","items":[{"id":0,"group":"产品名称"}]}。'
            '排除项的 group 填空字符串。不得添加未经提供的品牌、规格或功效。',
            dict(title=snap["title"],specs=list(enumerate(specs))))
        if result is not None:
            items=result["items"]
            if len(items)!=len(specs) or any(type(r["id"]) is not int or r["id"]!=i for i,r in enumerate(items)):
                raise ValueError
            new_names=[clean(r["group"]) if r["group"]!="" else "" for r in items]
            title=clean(result["name"])
            names=new_names
            source="模型建议 · "+model.cfg["model"]
    except (ValueError,TypeError,KeyError,IndexError):
        source="模型不可用或分组不完整，已回退到本地规则"
    rows=[]
    for spec,name in zip(specs,names):
        row=snap.get("offers",{}).get(spec,{})
        rows.append(dict(row,spec=spec,group=name))
    return dict(title=title,shop=snap.get("shop",""),proposal=rows,origin=source)


def groups(rows, original):
    result={}
    seen=set()
    for i,row in enumerate(rows):
        spec=row["spec"].strip()
        if i<len(original) and original[i] and spec!=original[i].strip():
            raise ValueError("原规格已变化，请刷新后重试")
        if not row["group"].strip():
            continue
        name=clean(row["group"])
        if not spec or spec in seen or re.fullmatch(r"规格\s*[0-9]+",spec):
            raise ValueError("请补充真实规格并删除重复项")
        seen.add(spec)
        result.setdefault(name,[]).append(row)
    if not result or len(rows)<len(original):
        raise ValueError("请至少保留一个产品并核对原规格")
    return result
