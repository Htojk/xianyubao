from .quotes import money, sale_price


def pricing(job, fmt=sale_price):
    if job.get("members"):
        return "\n".join(f"{row['spec']} 待核价" if row.get("sale") is None else
                         f"{row['spec']} {fmt(row['sale'])}元" for row in job["members"])
    return "\n".join(f"{job['variant']} {q}件 {fmt(job['prices'][q])}元"
                     for q in sorted(job["prices"],key=int))


def assemble(job, fields):
    title,question,guide,selling,note = fields
    return f"{title}\n{question}\n{guide}\n\n{selling}\n\n{pricing(job)}\n\n{note}"


def compose(job):
    if job.get("members"):
        from .listing_copy import local_fields
        return assemble(job,local_fields(job))
    return (f"{job['title']} {job['variant']}\n"
            "担心规格选错？\n请按下方规格和数量核对。\n\n"
            f"本条对应{job['variant']}，需要其他款式请先询问。\n\n"
            f"{pricing(job)}\n\n下单前请确认收货地区及所需规格。")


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
