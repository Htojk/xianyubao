"""Conservative local matching of gallery images against all SKU references."""
from functools import lru_cache
from pathlib import Path
import re

from PIL import Image, ImageChops, ImageFilter, ImageStat
from ..domain.materials import image_id, select, single_offer
from .photos import cache_path


def lookup(snap, root, url, thumb=False):
    folder, mapping = ("thumbs","thumbnails") if thumb else ("gallery","gallery_cache")
    key = snap.get(mapping, {}).get(url, "")
    if re.fullmatch("[0-9a-f]{64}", key):
        path = cache_path(root/folder, key)
        if path.is_file():
            return str(path)


@lru_cache(maxsize=384)
def signature(path, modified):
    with Image.open(path) as im:
        edge = min(im.size)
        im.thumbnail((128,128))
        pic = im.convert("RGB").resize((64,64))
    gray = pic.convert("L")
    edges = gray.filter(ImageFilter.FIND_EDGES).crop((1,1,63,63))
    detail = ImageStat.Stat(edges).mean[0]
    quality = min(edge,1200) * min(20,detail+2)
    return pic.resize((16,16)), edges.resize((16,16)), quality


def describe(path):
    try:
        return signature(path,Path(path).stat().st_mtime_ns)
    except (OSError,ValueError,Image.DecompressionBombError):
        return None


def distance(a,b):
    color = ImageStat.Stat(ImageChops.difference(a[0],b[0])).rms
    shape = ImageStat.Stat(ImageChops.difference(a[1],b[1])).rms[0]
    return max(color) + shape


def single_gallery(snap, assets, root, refs):
    # A detail or lifestyle shot need not resemble the SKU thumbnail.
    used = list(refs.values())
    for url in snap.get("gallery",[]):
        path = lookup(snap,root,url)
        if not path or not (sig:=describe(path)):
            continue
        if any(distance(sig,previous)<5 for previous in used):
            continue
        assets.append(dict(spec="",role="附图" if used else "商品主图",url=url,path=path))
        used.append(sig)
        if len(used)>=6:
            break


def choose(snap, members, assets, root):
    refs = {}
    for item in assets:
        if item.get("path") and (sig:=describe(item["path"])):
            refs[item["path"]] = sig
        else:
            item.pop("path",None)
    assets.sort(key=lambda a: -refs[a["path"]][2] if a.get("path") else 1)
    if single_offer(snap,members):
        single_gallery(snap,assets,root,refs)
        return
    if not refs or len(refs)>=9:
        return
    specs = snap.get("spec_images",{})
    excluded = {image_id(u) for u in specs.values() if u}
    own = {r["spec"] for r in members}
    known = set(snap.get("specs",[])) | set(snap.get("offers",{})) | set(specs)
    if any(not specs.get(name) for name in known-own):
        return
    others,_ = select(snap,[dict(spec=s) for s in specs if s not in own])
    competitors = []
    for item in others:
        path = lookup(snap,root,item["url"]) or lookup(snap,root,item["fallback"],True)
        if path and (sig:=describe(path)):
            competitors.append(sig)
        elif item["url"]:
            # Cannot rule out a different group's SKU.
            return
    candidates = []
    for url in snap.get("gallery",[]):
        if image_id(url) in excluded:
            continue
        excluded.add(image_id(url))
        path = lookup(snap,root,url)
        if not path or not (sig:=describe(path)):
            continue
        # Reject near-copies, flat images, weak matches and ambiguous ownership.
        if not sig[1].getbbox():
            continue
        score = min(distance(sig,r) for r in refs.values())
        if 5 <= score <= 32 and all(distance(sig,r)>score+8 for r in competitors):
            candidates.append((score,url,path,sig))
    limit = min(9-len(refs),5 if len(members)==1 else 1)
    used = []
    for _,url,path,sig in sorted(candidates,key=lambda c:c[0]):
        if any(distance(sig,r)<5 for r in used):
            continue
        assets.append(dict(spec="",role="附图" if len(members)==1 else "宣传图",url=url,path=path))
        used.append(sig)
        if len(used)==limit:
            break
