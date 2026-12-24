import re
from collections import Counter
from .color_groups import comparison, color_groups
from .grouping import rule_keys, package_key, normalize


def clean(value,limit=64):
    if not isinstance(value,str) or not value.strip() or len(value)>limit or any(
            not ch.isprintable() for ch in value):
        raise ValueError("模型返回了无效名称")
    return value.strip()


SPLIT_PROMPT = (
    '你是电商选品员。结合货源标题判断商品主体，把规格聚类为可独立发布的售卖链接。'
    '你负责最终分组。rule_hints 是本地规则按编号给出的可选线索，空串表示疑似配件，可能误判。'
    '请独立判断，可合并、拆分、改名或恢复误排的行。优先按买家选购同一商品的逻辑分组。'
    '通读全部规格，先横向比较哪些字段相同、哪些变化，再给每一行分组。dimensions 记录编号对应的维度名和值，'
    'equal_price_ids 每个数组表示同价行，缺失表示未知或无同价项。价格相同只是辅助证据，不能据此合并不同商品。'
    '先判断颜色栏是否混入了型号、功能、容量或套装。若主体和包装内容相同，仅色名、色号、木纹色或配色不同，'
    '即使是罕见色名、不同前缀或超过8色，也用 category 并给出相同的不带色名的组名。'
    '例如同容量同配方的雾松、岩灰、月白是一组，不同容量或不同功能的产品即使同价也要分开。'
    '先识别产品类型、系列、包装、套装件数和实际组合，再忽略难度、年级、颜色、尺寸、赠品说明等组内差异。'
    '检查全文的【系列】或[系列]标签，标签可能在中间。标题只是上下文，不用同一个总标题覆盖全部分组。'
    '同系列六件套的不同难度同组，九件套另组。包装、型号、功能不同应分开。服装同款颜色尺码合并，文具不同系列分开。'
    '颜色可能夹在品名与包装之间。若同系列同包装同价且仅色名与货号流水号不同，合为一组，保留真实型号和包装差异。'
    '共同前缀仅作线索，忽略推荐、热卖等营销词。使用原规格中的简短且有区分度的组名，同一组名称完全一致。配件、补充装可用空串排除，'
    '不确定时保留规格供人工判断。不要补造商品属性。'
    '同时给出整体策略 mode。存在明确系列或同款多规格时用 category。'
    '没有可辨识的类别特征时用 unclear。各款明显独立、主要区别是外形或图案时用 independent。'
    '混有明确系列的情况用 category。组名不能是“已排除”，不要使用“全部”这类含糊名称。'
    '后两种由程序将保留款按原顺序每8款组合，模型不要自行编号分批，排除项仍返回空组名。'
    '标注每行与同组候选相比的差异 difference，纯配色用 color，实质产品不同用 product，其他用 other。'
    '按输入顺序保留所有编号，只返回 {"name":"简短商品名","mode":"category","items":[{"id":0,"group":"组名","difference":"color"}]}。'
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
    dimensions,equal_prices=comparison(snap,specs)
    colors=color_groups(specs,dimensions,equal_prices,title)
    for i,name in colors.items():
        if keys[i]!="":
            keys[i]=name
    grouped=any(keys) or any(weak)
    names=[key if key is not None else hint or (spec[:64] if grouped and spec else title)
           for key,hint,spec in zip(keys,weak,specs)]
    source="本地规则（模型未启用）" + (" · 同款多色" if colors else "")
    pool=batch_indices(specs,keys,weak)
    batch=len(pool)>8 and not any(keys[i] for i in pool)
    if len(pool)>8 and not batch:
        prices=[snap.get("offers",{}).get(specs[i],{}).get("price") for i in pool]
        if all(p and re.fullmatch(r"\d+(?:\.\d{1,2})?", p) for p in prices):
            values=[float(p) for p in prices]
            batch=max(values)<=min(values)*1.5
    try:
        facts=dict(title=snap["title"],specs=list(enumerate(specs)))
        if dimensions:
            facts["dimensions"]=dimensions
        if equal_prices:
            facts["equal_price_ids"]=equal_prices
        hints={i:key for i,key in enumerate(keys) if key is not None and key!=specs[i]}
        if hints:
            facts["rule_hints"]=hints
        result=model.ask(SPLIT_PROMPT,facts) if model is not None and specs else None
        if result is not None:
            items=result["items"]
            if len(items)!=len(specs) or any(type(r["id"]) is not int or r["id"]!=i for i,r in enumerate(items)):
                raise ValueError
            suggestions=[clean(r["group"]) if r["group"]!="" else "" for r in items]
            if not any(suggestions) or {"已排除","全部"}.intersection(suggestions):
                raise ValueError
            mode=result.get("mode","category")
            if mode not in ("category","unclear","independent"):
                raise ValueError
            model_title=clean(result["name"])
            source="模型主导 · "+model.cfg["model"]
            title=model_title
            names=suggestions
            batch=mode!="category"
            if batch:
                # Only batch unresolved styles. Keep clear series in mixed offers.
                pool=batch_indices(specs,keys,[None]*len(keys))
                pending=set(pool)
                names=[name if i in pending or not name else keys[i] or name
                       for i,name in enumerate(suggestions)]
    except (ValueError,TypeError,KeyError,IndexError,AttributeError):
        source="模型不可用或结果无效，已回退到本地规则"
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
