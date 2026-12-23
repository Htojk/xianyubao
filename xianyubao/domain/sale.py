import re
from .classify import groups, clean
from .cost import costs
from .quotes import quote, money
from .copy import compose


def split(job, rows, shop):
    output={}
    for title, members in groups(rows,job["snapshot"]["specs"]).items():
        items=[]
        for row in members:
            fields=[row.get(k,"").strip() for k in ("minimum","stock","price","shipping")]
            if not all(fields):
                raise ValueError(f"{row['spec']} 缺少起批量、库存、采购价或运费。包邮填 0")
            minimum,stock,price,shipping=fields
            terms=f"当前地区 {minimum} {stock}\n1 {price} {shipping} 0"
            c=costs(terms)
            items.append(dict(row,terms=terms,cost=c["1"],sale=quote(c)["1"]))
        base=min(items,key=lambda row:row["sale"])
        output[title]=dict(title=title,variant="、".join(r["spec"] for r in items),
                           sku="、".join(r.get("sku","") for r in items),members=items,
                           prices={"1":base["sale"]},costs={"1":base["cost"]},
                           terms="\n".join(f"{r['spec']} · {r.get('sku') or '无编号'} · 采购 {r['price']} + 运费 {r['shipping']} · 售价 {money(r['sale'])}" for r in items))
    return dict(job,step=0,shop=shop.strip() or "店铺待核实",products=output)


def draft(job,model):
    text=compose(job)
    try:
        result=model.ask(
            '只依据已知名称和规格写简短中文商品介绍。不写金额、品牌、材质、成色、承诺或转让经历。'
            '返回 {"question":"买家选购疑问","guide":"选择建议","description":"规格说明","note":"交易提醒"}，每字段一行。',
            dict(title=job["title"],specs=[r["spec"] for r in job["members"]]))
        if result is not None:
            q,g,d,n=[clean(result[k],150) for k in ("question","guide","description","note")]
            if re.search(r"￥|¥|元|包邮|保真|正品|全新|保证|无瑕疵|https?://",q+g+d+n):
                raise ValueError
            return f"{job['title']}\n{q}\n{g}\n\n{d}\n\n{text.split(chr(10)*2)[2]}\n\n{n}", "模型草稿"
    except (ValueError,KeyError,TypeError):
        return text,"模型生成失败，已使用模板"
    return text,"本地模板"
