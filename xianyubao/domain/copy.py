from .quotes import money, sale_price


def pricing(job, fmt=sale_price):
    if job.get("members"):
        return "\n".join(f"{row['spec']} 待核价" if row.get("sale") is None else
                         f"{row['spec']} {'预估' if row.get('estimated') else ''}{fmt(row['sale'])}元" for row in job["members"])
    return "\n".join(f"{job['variant']} {q}件 {fmt(job['prices'][q])}元"
                     for q in sorted(job["prices"],key=int))


def assemble(job, fields):
    title,need,solution,selling,note = fields
    return f"{title}\n{need}\n{solution}\n\n{selling}\n\n{pricing(job)}\n\n{note}"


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
    previous = pricing(job, money)
    if previous in blocks and previous in job.get("draft","").split("\n\n"):
        blocks[blocks.index(previous)] = pricing(job)
        text = "\n\n".join(blocks)
    if job.get("materials"):
        if pricing(job) not in blocks or len(blocks)<2:
            raise ValueError("请将原报价保留为独立的一段")
        return text.strip()
    if len(blocks)!=4 or len(blocks[0].splitlines())!=3 or blocks[2]!=pricing(job):
        raise ValueError("保留四段、首段三行及原报价段")
    if any(not block.strip() for block in blocks):
        raise ValueError("正文存在空段")
    return text.strip()
