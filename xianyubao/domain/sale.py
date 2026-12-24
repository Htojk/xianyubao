from .classify import groups
from .cost import costs
from .quotes import quote, sale_price
from .copy import assemble, listing_facts
from .listing_copy import BASE_PROMPT, STYLES, choose_style, local_fields, model_fields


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
    facts = listing_facts(job)
    style = choose_style()
    writer = "本地模板"
    try:
        result=model.ask(BASE_PROMPT+style+"。"+STYLES[style],facts)
        if result is not None:
            return assemble(job,model_fields(result,facts)), "模型草稿 · "+style
    except (ValueError,KeyError,TypeError,IndexError):
        writer="模型结果未通过，已使用模板"
    return assemble(job,local_fields(facts,style)), writer+" · "+style
