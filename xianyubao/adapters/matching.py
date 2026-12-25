"""Select listing photos by SKU membership and exact identity."""
from hashlib import sha256
from functools import lru_cache
from pathlib import Path
import re

from PIL import Image, ImageFilter, ImageStat
from ..domain.materials import image_id, whole_offer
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
    return sha256(Path(path).read_bytes()).digest(), quality


def describe(path):
    try:
        return signature(path,Path(path).stat().st_mtime_ns)
    except (OSError,ValueError,Image.DecompressionBombError):
        return None


def choose(snap, members, assets, root):
    # Keep all SKU bindings, including multiple sizes using the same photo.
    refs = {}
    for item in assets:
        if item.get("path") and (sig:=describe(item["path"])):
            refs[item["path"]] = sig
        else:
            item.pop("path",None)
    assets.sort(key=lambda a: -refs[a["path"]][1] if a.get("path") else 1)
    if not whole_offer(snap,members):
        return
    seen = {sig[0] for sig in refs.values()}
    urls = {image_id(a["url"]) for a in assets if a.get("path") and a.get("url")}
    limit = min(9, max(1,len(seen))+5)
    for url in snap.get("gallery",[]):
        if len(seen)>=limit:
            break
        if image_id(url) in urls:
            continue
        path = lookup(snap,root,url)
        if not path or not (sig:=describe(path)) or sig[0] in seen:
            continue
        assets.append(dict(spec="",role="附图" if seen else "商品主图",url=url,path=path))
        seen.add(sig[0])
        urls.add(image_id(url))
