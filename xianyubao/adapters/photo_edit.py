"""Manual listing gallery selection leaves seller SKU associations untouched."""
from hashlib import sha256
from pathlib import Path
from PIL import Image
from .matching import lookup, describe
from .photos import cropped_jpeg


def candidates(job,root):
    items = {a["path"]:a for a in job["materials"] if a.get("path") and Path(a["path"]).is_file()}
    snap = job["snapshot"]
    for url in snap.get("gallery",[]):
        path = lookup(snap,root,url)
        if path:
            items.setdefault(path,dict(spec="",role="1688 图库",path=path,url=url))
    return items


def import_photo(value,root):
    path=Path(value)
    if not path.is_absolute() or path.suffix.lower() not in (".jpg",".jpeg",".png",".webp"):
        raise ValueError("请选择本地图片文件")
    if path.parent in (root/"gallery",root/"thumbs") and path.is_file():
        return str(path)
    try:
        with Image.open(path) as im:
            if min(im.size)<100 or im.width*im.height>30_000_000:
                raise ValueError("本地图片尺寸异常")
            im.thumbnail((1600,1600))
            content=cropped_jpeg(im)
        folder=root/"gallery"
        folder.mkdir(exist_ok=True)
        dest=folder/(sha256(content).hexdigest()+".jpg")
        if not dest.exists():
            dest.write_bytes(content)
        return str(dest)
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("无法读取本地图片") from exc


def edited(job,root,selection):
    if not 1<=len(selection)<=9:
        raise ValueError("请选择 1 至 9 张商品图")
    items=candidates(job,root)
    assets=[a for a in job["materials"] if a.get("spec")]
    order=[]
    for entry in selection:
        path=entry["path"]
        if entry.get("local") and path not in items:
            path=import_photo(path,root)
            items.setdefault(path,dict(spec="",path=path,role="本地图片"))
        if path not in items or not describe(path):
            raise ValueError("图片不可用，请重新选择")
        if path in order:
            raise ValueError("请移除重复图片")
        order.append(path)
        if not items[path].get("spec"):
            assets.append(items[path])
    return dict(materials=assets,images=order,photo_order=order,
                material_note=f"已手动选择 {len(order)} 张，第一张为主图。规格绑定保持不变。")
