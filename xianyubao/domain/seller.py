"""One confirmed group is one seller form, never one form per SKU."""
import re
from .copy import MAX_COPY, review
from .quotes import sale_price
from .materials import image_id
from .location import label as location_label


def axis_name(value, default):
    name=value.strip() or default
    if len(name)>4 or not name.isprintable():
        raise ValueError("规格名称最多 4 个字，请在发布确认中修改")
    return name


def options(job):
    members=job["members"]
    snap=job["snapshot"]
    specs=[m["spec"] for m in members]
    axes=[snap.get("dimensions",{}).get(s,[]) for s in specs]
    if axes and axes[0] and all([a[0] for a in row]==[a[0] for a in axes[0]] for row in axes):
        changing=[i for i in range(len(axes[0])) if len({r[i][1] for r in axes})>1]
        if len(changing)==1:
            i=changing[0]
            axis=axes[0][i][0].strip(" ：:")
            name={"颜色分类":"颜色","色号":"颜色","花色":"颜色","尺寸":"大小"}.get(axis,axis)
            labels=[r[i][1].strip() for r in axes]
            if all(labels) and len(set(labels))==len(specs):
                return (name if name and len(name)<=4 and name.isprintable() else "款式"),labels
    parts=[s.partition(" / ") for s in specs]
    labels=specs
    if all(p[1] for p in parts) and len({p[2] for p in parts})==1:
        labels=[p[0] for p in parts]
    # Strip a common group label only if the remaining choices are unique.
    group=job.get("title","")
    if group and all(s.startswith(group) for s in labels):
        rest=[s[len(group):].strip(" -/，,") for s in labels]
        if all(rest) and len(set(rest))==len(rest):
            labels=rest
    if all(re.fullmatch(r"难度[一二三四五六七八九十0-9]+",s) for s in labels):
        return "款式",labels
    if any(s.endswith("色") for s in labels) and all(len(s)<=8 for s in labels):
        return "颜色",labels
    if all(re.fullmatch(r"[XSML]+码?",s,re.I) for s in labels):
        return "尺码",labels
    if all(re.fullmatch(r"[\d.]+(?:ml|L|升|毫升)",s,re.I) for s in labels):
        return "容量",labels
    return "款式",labels


DEFAULT_STOCK = 8


def plan(job, axis="", stock=DEFAULT_STOCK):
    if job.get("step")!=10 or not job.get("parent") or not job.get("members"):
        raise ValueError("请先完成分组和文案复核")
    if type(stock)!=int or stock<1:
        raise ValueError("请填写正整数库存")
    draft=review(job,job["draft"])
    if len(draft)>MAX_COPY or "待核价" in draft or "预估" in draft:
        raise ValueError("请先重新生成文案并核实报价")
    kind,labels=options(job)
    assets=job.get("materials",[])
    rows=[]
    for m,label in zip(job["members"],labels):
        spec=m["spec"]
        matches=[a for a in assets if a.get("spec")==spec]
        if len(matches)>1:
            raise ValueError(f"{spec} 有重复规格图，请核对素材")
        path=matches[0].get("path") if matches else None
        source=job["snapshot"].get("spec_images",{}).get(spec)
        if path and source and image_id(source)!=image_id(matches[0].get("url","")):
            raise ValueError(f"{spec} 的规格图与货源不一致")
        if not m.get("sale") or not str(m.get("stock","")).isdigit() or int(m["stock"])<stock:
            raise ValueError(f"{spec} 缺少售价或库存不足")
        rows.append(dict(spec=spec,label=label,price=sale_price(m["sale"]),stock=str(stock),image=path))
    extras=[a["path"] for a in assets if not a.get("spec") and a.get("path")]
    available=list(dict.fromkeys([r["image"] for r in rows if r["image"]]+extras))
    photos=job.get("photo_order",available[:9])
    if not photos or len(photos)>9 or any(p not in available for p in photos):
        raise ValueError("主图或附图不可用，请到素材定价重新选图")
    if any(not row["image"] for row in rows):
        price=sale_price(min(m["sale"] for m in job["members"]))
        single=dict(label="无规格",price=price,stock=str(stock),image=photos[0])
        return dict(axis="",rows=[single],photos=photos,body=draft,missing=True,
                    location=location_for_snapshot(job["snapshot"]))
    if len(set(labels))!=len(labels) or any(not s.strip() for s in labels):
        raise ValueError("规格值重复或为空，请核对原规格")
    return dict(axis=axis_name(axis,kind),rows=rows,photos=photos,body=draft,
                location=location_for_snapshot(job["snapshot"]))


def location_for_snapshot(snap):
    """Prefer an explicitly labelled source field; also accept current snapshots."""
    from .location import from_text
    current = snap.get("location") or {}
    if current.get("province") and current.get("city"):
        return dict(current)
    found = from_text(snap.get("evidence", []))
    if found.get("province") and found.get("city"):
        found["label"] = location_label(found)
    return found
