"""One confirmed group is one seller form, never one form per SKU."""
import re
from .copy import MAX_COPY, review
from .quotes import sale_price
from .materials import image_id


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
            return {"颜色分类":"颜色","色号":"颜色","花色":"颜色","尺寸":"大小"}.get(axis,axis or "款式"),[r[i][1] for r in axes]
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


def plan(job, axis="", stock=1):
    if job.get("step")!=10 or not job.get("parent") or not job.get("members"):
        raise ValueError("请先完成分组和文案复核")
    if type(stock)!=int or stock<1:
        raise ValueError("请填写正整数库存")
    draft=review(job,job["draft"])
    if len(draft)>MAX_COPY or "待核价" in draft or "预估" in draft:
        raise ValueError("请先重新生成文案并核实报价")
    kind,labels=options(job)
    if len(set(labels))!=len(labels) or any(not s.strip() for s in labels):
        raise ValueError("规格值重复或为空，请核对原规格")
    assets=job.get("materials",[])
    rows=[]
    for m,label in zip(job["members"],labels):
        spec=m["spec"]
        matches=[a for a in assets if a.get("spec")==spec]
        if len(matches)!=1 or not matches[0].get("path"):
            raise ValueError(f"{spec} 缺少唯一的本地规格图")
        source=job["snapshot"].get("spec_images",{}).get(spec)
        if source and image_id(source)!=image_id(matches[0].get("url","")):
            raise ValueError(f"{spec} 的规格图与货源不一致")
        if not m.get("sale") or not str(m.get("stock","")).isdigit() or int(m["stock"])<stock:
            raise ValueError(f"{spec} 缺少售价或库存不足")
        rows.append(dict(spec=spec,label=label,price=sale_price(m["sale"]),stock=str(stock),image=matches[0]["path"]))
    extras=[a["path"] for a in assets if not a.get("spec") and a.get("path")]
    photos=list(dict.fromkeys([rows[0]["image"],*extras,*[r["image"] for r in rows[1:]]]))[:9]
    return dict(axis=axis.strip() or kind,rows=rows,photos=photos,body=draft)


def recheck(job, latest, stock):
    old=job["snapshot"]
    if any(old.get(k)!=latest.get(k) for k in ("title","shop","specs")):
        raise ValueError("商品、店铺或规格已变化，请重新采集核对")
    from .freight import displayed
    if displayed(old)!=displayed(latest):
        raise ValueError("货源运费已变化，请核对")
    for m in job["members"]:
        s=m["spec"]
        now=latest.get("offers",{}).get(s,{})
        before=old.get("offers",{}).get(s,{})
        if (not now.get("price") or any(now.get(k)!=before.get(k) for k in ("price","minimum","sku"))
                or not str(now.get("stock","")).isdigit() or int(now["stock"])<stock
                or image_id(old.get("spec_images",{}).get(s,""))!=image_id(latest.get("spec_images",{}).get(s,""))):
            raise ValueError(f"{s} 的货源报价、图片或库存需复核")
