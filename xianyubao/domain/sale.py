import re
from .classify import groups, clean
from .cost import costs
from .quotes import quote, sale_price
from .copy import compose


def split(job, rows, shop, *, draft_only=False):
    output={}
    for title, members in groups(rows,job["snapshot"]["specs"]).items():
        items=[]
        for row in members:
            fields=[row.get(k,"").strip() for k in ("minimum","stock","price","shipping")]
            if not all(fields) and not draft_only:
                raise ValueError(f"{row['spec']} 缺少起批量、库存、采购价或运费。包邮填 0")
            minimum,stock,price,shipping=fields
            terms=f"当前地区 {minimum} {stock}\n1 {price} {shipping} 0"
            try:
                c=costs(terms)
                items.append(dict(row,terms=terms,cost=c["1"],sale=quote(c)["1"]))
            except ValueError as exc:
                if not draft_only:
                    raise
                items.append(dict(row,terms=terms,cost=None,sale=None,
                                  pending=str(exc) if all(fields) else "采购条件不全"))
        base=min((r for r in items if r["sale"] is not None),key=lambda r:r["sale"],default=None)
        output[title]=dict(title=title,variant="、".join(r["spec"] for r in items),
                           sku="、".join(r.get("sku","") for r in items),members=items,
                           prices={"1":base["sale"]} if base else {},costs={"1":base["cost"]} if base else {},
                           terms="\n".join(f"{r['spec']} · 待核价 · {r['pending']}" if r.get("pending") else
                               f"{r['spec']} · 采购 {r['price']} + 运费 {r['shipping']} · 售价 {sale_price(r['sale'])}" for r in items))
    return dict(job,step=0,shop=shop.strip() or "店铺待核实",products=output)


def draft(job,model):
    text=compose(job)
    try:
        result=model.ask(
            '只依据货源标题、本组名称和本组规格写简短中文商品介绍。不引用其他组的款式，不复述完整规格清单。多款说明款式差异，单款只描述本款。不写金额、品牌、材质、成色、承诺或转让经历。'
            '返回 {"question":"买家选购疑问","guide":"选择建议","description":"规格说明","note":"交易提醒"}，每字段一行。',
            dict(source=job.get("snapshot",{}).get("title",""),title=job["title"],specs=[r["spec"] for r in job["members"]]))
        if result is not None:
            q,g,d,n=[clean(result[k],150) for k in ("question","guide","description","note")]
            if re.search(r"￥|¥|元|包邮|保真|正品|全新|保证|无瑕疵|https?://",q+g+d+n):
                raise ValueError
            return f"{job['title']}\n{q}\n{g}\n\n{d}\n\n{text.split(chr(10)*2)[2]}\n\n{n}", "模型草稿"
    except (ValueError,KeyError,TypeError):
        return text,"模型生成失败，已使用模板"
    return text,"本地模板"
