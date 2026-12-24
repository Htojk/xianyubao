import re
from .quotes import money, sale_price

MAX_COPY = 349


def old_pricing(job, fmt=sale_price):
    return "\n".join(f"{row['spec']} 待核价" if row.get("sale") is None else
                     f"{row['spec']} {'预估' if row.get('estimated') and fmt is sale_price else ''}{fmt(row['sale'])}元"
                     for row in job.get("members", []))


def pricing(job, fmt=sale_price):
    rows = job.get("members")
    if not rows:
        return "\n".join(f"{job['variant']} {q}件 {fmt(job['prices'][q])}元"
                         for q in sorted(job["prices"],key=int))
    names = [row["spec"] for row in rows]
    parts = [s.partition(" / ") for s in names]
    common = ""
    if len(rows)>1 and all(p[1] for p in parts) and len({p[2] for p in parts})==1:
        common = parts[0][2]
        names = [p[0] for p in parts]
    prices = [fmt(r["sale"])+"元" if r.get("sale") is not None else "待核价" for r in rows]
    if len(rows)>=3 and len(set(prices))==1:
        variants = "、".join(names)
        if len(variants)>90:
            variants = f"共{len(rows)}款"
        label = "均为" if prices[0]!="待核价" else "均"
        return f"{variants}，{label}{prices[0]}"
    lines = "\n".join(f"{s} {price}" for s,price in zip(names,prices))
    if common and len(common)+len(lines)<145:
        lines=common+"\n"+lines
    if len(lines)<=175:
        return lines
    tiers={}
    for name,price in zip(names,prices):
        tiers.setdefault(price,[]).append(name)
    compact="\n".join("、".join(group)+" "+price for price,group in tiers.items())
    if len(compact)<=175:
        return compact
    counts="\n".join(f"{price}（{len(group)}款）" for price,group in tiers.items())
    return counts if len(counts)<=210 else "各款售价 "+"、".join(tiers)


def assemble(job, fields):
    quote = pricing(job)
    if len(quote)>210:
        raise ValueError("报价过长，请将不同价位的规格拆成更小的组")
    title,need,solution,selling,note = fields
    def render():
        return f"{title}\n{need}\n{solution}\n\n{selling}\n\n{quote}\n\n{note}"
    if len(render())>MAX_COPY:
        # Cut optional sentences first and always keep the entire quote block.
        selling = re.split(r"(?<=[。！？])",selling)[0]
        note = "有问题欢迎留言。"
    if len(render())>MAX_COPY:
        room=MAX_COPY-len(quote)-len(note)-8
        def shorten(text,limit):
            if len(text)<=limit:
                return text
            prefix=text[:limit-1]
            return (re.sub(r"[，。！？、；｜ ]+[^，。！？、；｜ ]{0,8}$","",prefix) or prefix)+"…"
        title,need,solution,selling = [shorten(value,room*share//100)
            for value,share in zip((title,need,solution,selling),(24,20,26,30))]
    return render()


def listing_facts(job):
    specs = [r["spec"] for r in job.get("members",[])]
    if not specs:
        return dict(source=job["title"],title=job["title"]+" "+job["variant"],specs=[job["variant"]])
    return dict(source=job.get("snapshot",{}).get("title",""),title=job["title"],specs=specs)


def compose(job):
    from .listing_copy import choose_style, local_fields
    return assemble(job,local_fields(listing_facts(job),choose_style()))


def review(job, text):
    blocks = text.strip().split("\n\n")
    # Accept the unchanged two-decimal quote block from an older saved draft.
    for previous in (pricing(job,money),old_pricing(job),old_pricing(job,money)):
        if previous and previous in blocks and previous in job.get("draft","").split("\n\n"):
            blocks[blocks.index(previous)] = pricing(job)
            text = "\n\n".join(blocks)
            break
    if len(text.strip())>MAX_COPY:
        raise ValueError("请将全文精简到350字以下")
    if job.get("materials"):
        if pricing(job) not in blocks or len(blocks)<2:
            raise ValueError("请将原报价保留为独立的一段")
        return text.strip()
    if len(blocks)!=4 or len(blocks[0].splitlines())!=3 or blocks[2]!=pricing(job):
        raise ValueError("保留四段、首段三行及原报价段")
    if any(not block.strip() for block in blocks):
        raise ValueError("正文存在空段")
    return text.strip()
