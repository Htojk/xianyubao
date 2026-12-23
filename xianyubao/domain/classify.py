import re
from collections import Counter
from .grouping import rule_keys, package_key, normalize


def clean(value,limit=64):
    if not isinstance(value,str) or not value.strip() or len(value)>limit or any(
            not ch.isprintable() for ch in value):
        raise ValueError("模型返回了无效名称")
    return value.strip()


SPLIT_PROMPT = (
    '你是电商选品员。结合货源标题判断商品主体，把规格聚类为可独立发布的售卖链接。'
    '先识别产品类型、系列、包装、套装件数和实际组合，再忽略难度、年级、颜色、尺寸、赠品说明等组内差异。'
    '检查全文的【系列】或[系列]标签，标签可能在中间。标题只是上下文，不用同一个总标题覆盖全部分组。'
    '同系列六件套的不同难度同组，九件套另组。包装、型号、功能不同应分开。服装同款颜色尺码合并，文具不同系列分开。'
    '共同前缀仅作线索，忽略推荐、热卖等营销词。使用原规格中的简短且有区分度的组名，同一组名称完全一致。配件、补充装可用空串排除，'
    '不确定时保留规格供人工判断。不要补造商品属性。'
    '同时给出整体策略 mode。存在明确系列或同款多规格时用 category。'
    '没有可辨识的类别特征时用 unclear。各款明显独立、主要区别是外形或图案时用 independent。'
    '后两种由程序将保留款按原顺序每8款组合，模型不要自行编号分批，排除项仍返回空组名。'
    '按输入顺序保留所有编号，只返回 {"name":"简短商品名","mode":"category","items":[{"id":0,"group":"组名"}]}。'
)

def batch_indices(specs, keys, weak):
    # Do not dismantle explicit sets or repeated series, even in a mixed offer.
    counts = Counter(k or w for k,w in zip(keys,weak))
    return [i for i,(key,hint) in enumerate(zip(keys,weak))
            if key != "" and not package_key(normalize(specs[i]))
            and (not (key or hint) or counts[key or hint] == 1)]


def classify(snap, model=None):
    specs=snap.get("specs") or []
    title=re.sub("批发|厂家直销|现货供应","",snap["title"]).strip()[:50] or snap["title"][:50]
    keys,weak=rule_keys(specs)
    grouped=any(keys) or any(weak)
    names=[key if key is not None else hint or (spec[:64] if grouped and spec else title)
           for key,hint,spec in zip(keys,weak,specs)]
    source="本地规则"
    pool=batch_indices(specs,keys,weak)
    batch=len(pool)>8 and not any(keys[i] for i in pool)
    if len(pool)>8 and not batch:
        prices=[snap.get("offers",{}).get(specs[i],{}).get("price") for i in pool]
        if all(p and re.fullmatch(r"\d+(?:\.\d{1,2})?", p) for p in prices):
            values=[float(p) for p in prices]
            batch=max(values)<=min(values)*1.5
    try:
        result=model.ask(SPLIT_PROMPT,dict(title=snap["title"],specs=list(enumerate(specs)))) if model is not None and (None in keys or len(pool)>1) else None
        if result is not None:
            items=result["items"]
            if len(items)!=len(specs) or any(type(r["id"]) is not int or r["id"]!=i for i,r in enumerate(items)):
                raise ValueError
            suggestions=[clean(r["group"]) if r["group"]!="" else "" for r in items]
            revised=[key if key is not None else suggestion for key,suggestion in zip(keys,suggestions)]
            if not any(revised):
                raise ValueError
            mode=result.get("mode","category")
            if mode not in ("category","unclear","independent"):
                raise ValueError
            title=clean(result["name"])
            batch=mode!="category"
            if batch:
                pool=batch_indices(specs,keys,[None]*len(keys))
            names=revised
            source=("规则 + 模型 · " if grouped else "模型建议 · ")+model.cfg["model"]
    except (ValueError,TypeError,KeyError,IndexError):
        source="模型结果无效，已回退到本地规则"
    if batch:
        keep=[i for i in pool if names[i]]
        reserved={name for i,name in enumerate(names) if i not in keep}
        serial=0
        for start in range(0,len(keep),8):
            while True:
                serial+=1
                label=f"{title[:46]} · 第{serial}组"
                if label not in reserved:
                    break
            for i in keep[start:start+8]:
                names[i]=label
        if keep:
            source+=" · 每组最多 8 款"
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
