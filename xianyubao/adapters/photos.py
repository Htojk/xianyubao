from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image, ImageOps


def cache_path(folder, key):
    # PNG files predate cropping. Reuse them when the same offer is captured again.
    jpeg = folder / (key + ".jpg")
    legacy = folder / (key + ".png")
    return legacy if not jpeg.is_file() and legacy.is_file() else jpeg


def cropped_jpeg(im):
    pic = ImageOps.exif_transpose(im)
    if pic.has_transparency_data:
        rgba = pic.convert("RGBA")
        pic = Image.new("RGB", rgba.size, "white")
        pic.paste(rgba, mask=rgba.getchannel("A"))
    else:
        pic = pic.convert("RGB")
    x, y = round(pic.width*.015), round(pic.height*.015)
    pic = pic.crop((x,y,pic.width-x,pic.height-y))
    buf = BytesIO()
    pic.save(buf, "JPEG", quality=94)
    return buf.getvalue()


def upload_image(value):
    path = Path(value)
    try:
        if path.suffix == ".jpg":
            content = path.read_bytes()
        else:
            with Image.open(path) as im:
                content = cropped_jpeg(im)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValueError("图片缓存无法读取，请重新采集") from exc
    return dict(name=path.stem+".jpg", mimeType="image/jpeg", buffer=content)


def cached_job(job, root):
    """Read-only view of the saved draft with missing local files marked."""
    assets = [dict(a) for a in job.get("materials", [])]
    for asset in assets:
        if asset.get("path") and not Path(asset["path"]).is_file():
            asset.pop("path")
    from ..domain.materials import whole_offer
    if "photo_order" not in job and not any(a.get("path") for a in assets) and whole_offer(job["snapshot"],job["members"]):
        # Old tasks may have only a cached carousel. Exclude other groups' SKUs.
        from ..domain.materials import image_id
        import re
        snap = job["snapshot"]
        excluded = {image_id(u) for u in snap.get("spec_images", {}).values() if u}
        for url in snap.get("gallery", []):
            key = snap.get("gallery_cache", {}).get(url, "")
            if image_id(url) in excluded or not re.fullmatch("[0-9a-f]{64}", key):
                continue
            path = cache_path(root / "gallery", key)
            if path.is_file():
                assets.append(dict(spec="", path=str(path), url=url, role="宣传图"))
                break
    return dict(job, materials=assets)


def draft_materials(job, root):
    from ..domain.materials import select, whole_offer
    from .matching import lookup, choose
    snap = job["snapshot"]
    assets, warnings = select(snap, job["members"])
    for asset in assets:
        path = lookup(snap,root,asset["url"])
        if path:
            asset.update(path=path)
        elif path:=lookup(snap,root,asset["fallback"],True):
            asset.update(path=path,thumbnail=True)
    choose(snap,job["members"],assets,root)
    paths = list(dict.fromkeys(a["path"] for a in assets if a.get("path")))[:9]
    if not paths:
        warnings.append("无法确定本组主图，请手动选图")
    elif whole_offer(snap,job["members"]):
        warnings.append(f"整组铺货 · 规格图和轮播图共 {len(paths)} 张，第一张为主图")
    else:
        warnings.append(f"本组规格图共 {len(paths)} 张，可在「调整图片」中补充轮播图")
    if any(a.get("url") and not a.get("path") for a in assets):
        warnings.append("部分图片未缓存或无法读取")
    if any(a.get("thumbnail") for a in assets):
        warnings.append("部分规格使用缩略图预览")
    return dict(materials=assets, images=paths, photo_order=paths, material_note=" · ".join(warnings))


def prepare(text, browser, root):
    root.mkdir(exist_ok=True)
    paths = []
    for line in dict.fromkeys(s.strip() for s in text.splitlines() if s.strip()):
        if line.startswith("https://"):
            host = urlsplit(line).hostname or ""
            if not host.endswith((".alicdn.com", ".1688.com")) or not browser.ctx:
                raise ValueError("图片域名不支持或浏览器已关闭，请改选本地图片")
            response = browser.action(lambda: browser.ctx.request.get(line, max_redirects=0))
            if response.status in (403, 429):
                browser.blocked = True
                raise ValueError("图片访问受限，请暂停并人工检查")
            if response.status != 200:
                raise ValueError("图片读取失败，请替换")
            raw = response.body()
        else:
            path = Path(line)
            if not path.is_absolute() or path.suffix.lower() not in (".png",".jpg",".jpeg",".webp"):
                raise ValueError("请使用本地图片完整路径或商品图片链接")
            cached = (path.parent in (root.parent/"gallery",root.parent/"thumbs")
                      and path.suffix==".jpg" and len(path.stem)==64)
            if (path.parent == root or cached) and path.is_file():
                if str(path) not in paths:
                    paths.append(str(path))
                if len(paths) == 9:
                    break
                continue
            raw = path.read_bytes()
        with Image.open(BytesIO(raw)) as im:
            if min(im.size) < 100 or im.width * im.height > 30000000:
                raise ValueError("图片尺寸异常，请更换")
            content = cropped_jpeg(im)
        dest = root / (sha256(content).hexdigest()+".jpg")
        dest.write_bytes(content)
        if str(dest) not in paths:
            paths.append(str(dest))
        if len(paths) == 9:
            break
    if not paths:
        raise ValueError("请至少提供一张图")
    return paths
