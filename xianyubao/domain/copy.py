from .quotes import money


def pricing(job):
    if job.get("members"):
        return "\n".join(f"{row['spec']} {money(row['sale'])}元" for row in job["members"])
    return "\n".join(f"{job['variant']} {q}件 {money(job['prices'][q])}元"
                     for q in sorted(job["prices"],key=int))


def compose(job):
    return (f"{job['title']} {job['variant']}\n"
            "担心规格选错？\n请按下方规格和数量核对。\n\n"
            f"本条对应{job['variant']}，需要其他款式请先询问。\n\n"
            f"{pricing(job)}\n\n下单前请确认收货地区及所需规格。")


def review(job, text):
    blocks = text.strip().split("\n\n")
    if len(blocks)!=4 or len(blocks[0].splitlines())!=3 or blocks[2]!=pricing(job):
        raise ValueError("保留四段、首段三行及原报价段")
    if any(not block.strip() for block in blocks):
        raise ValueError("正文存在空段")
    return text.strip()
