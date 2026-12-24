from .classify import groups
from .freight import estimate, displayed
from .cost import costs
from .quotes import quote, sale_price
from .copy import MAX_COPY, assemble, listing_facts, pricing
from .listing_copy import BASE_PROMPT, STYLES, choose_style, local_fields, model_fields


def summary(items):
    return "\n".join(f"{r['spec']} · 待核价 · {r['pending']}" if r.get("pending") else
                               f"{r['spec']} · 采购 {r['price']} + 运费 {r['shipping']} · {'预估售价' if r.get('estimated') else '售价'} {sale_price(r['sale'])}" for r in items)


def split(job, rows, shop, *, draft_only=False):
    output={}
    fee=displayed(job["snapshot"])
    for title, members in groups(rows,job["snapshot"]["specs"]).items():
        items=[]
        for row in members:
            fields=[row.get(k,"").strip() for k in ("minimum","stock","price","shipping")]
            if not all(fields) and not draft_only:
                raise ValueError(f"{row['spec']} 缺少起批量、库存、采购价或运费。包邮填 0")
            minimum,stock,price,shipping=fields
            if not shipping and draft_only and not row.get("edited_fee") and estimate(fee):
                shipping=fee
                row=dict(row,shipping=fee)
            estimated=estimate(shipping)
            if estimated and not draft_only:
                raise ValueError("运费仅为起步价，请核实实际运费")
            if estimated:
                shipping=shipping[:-1]
            terms=f"当前地区 {minimum} {stock}\n1 {price} {shipping} 0"
            try:
                c=costs(terms)
                items.append(dict(row,estimated=estimated,terms=terms,cost=c["1"],sale=quote(c)["1"]))
            except ValueError as exc:
                if not draft_only:
                    raise
                items.append(dict(row,terms=terms,cost=None,sale=None,
                                  pending=str(exc) if all(fields) else "采购条件不全"))
        base=min((r for r in items if r["sale"] is not None),key=lambda r:r["sale"],default=None)
        output[title]=dict(title=title,variant="、".join(r["spec"] for r in items),
                           sku="、".join(r.get("sku","") for r in items),members=items,
                           prices={"1":base["sale"]} if base else {},costs={"1":base["cost"]} if base else {},
                           terms=summary(items))
    return dict(job,step=0,shop=shop.strip() or "店铺待核实",products=output)


def recover_estimates(job):
    """Preview missing quotes in old drafts without changing saved copy or confirmed prices."""
    fee=displayed(job.get("snapshot",{}))
    rows=job.get("members",[])
    if not estimate(fee) or not any(r.get("sale") is None and not r.get("shipping")
                                    and not r.get("edited_fee") for r in rows):
        return job
    updated=[]
    for row in rows:
        if row.get("sale") is None and not row.get("shipping") and not row.get("edited_fee"):
            terms=f"当前地区 {row.get('minimum','')} {row.get('stock','')}\n1 {row.get('price','')} {fee[:-1]} 0"
            try:
                c=costs(terms)
                row=dict(row,shipping=fee,estimated=True,cost=c["1"],sale=quote(c)["1"],terms=terms)
                row.pop("pending",None)
            except ValueError:
                pass
        updated.append(row)
    base=min((r for r in updated if r.get("sale") is not None),key=lambda r:r["sale"],default=None)
    if not base:
        return job
    return dict(job,members=updated,terms=summary(updated),prices={"1":base["sale"]},costs={"1":base["cost"]})


def draft(job,model):
    facts = listing_facts(job)
    style = choose_style()
    writer = "本地模板"
    try:
        budget=min(150,MAX_COPY-len(pricing(job))-8)
        result=model.ask(BASE_PROMPT+style+"。"+STYLES[style]+f"六个字段合计最多{budget}字。",facts)
        if result is not None:
            return assemble(job,model_fields(result,facts)), "模型草稿 · "+style
    except (ValueError,KeyError,TypeError,IndexError):
        writer="模型结果未通过，已使用模板"
    return assemble(job,local_fields(facts,style)), writer+" · "+style
