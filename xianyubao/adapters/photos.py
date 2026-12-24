from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image, ImageOps


def cached_job(job, root):
    """Read-only view of the saved draft with missing local files marked."""
    assets = [dict(a) for a in job.get("materials", [])]
    for asset in assets:
        if asset.get("path") and not Path(asset["path"]).is_file():
            asset.pop("path")
    if not any(a.get("path") for a in assets):
        # Old tasks may have only a cached carousel. Exclude other groups' SKUs.
        from ..domain.materials import image_id
        import re
        snap = job["snapshot"]
        excluded = {image_id(u) for u in snap.get("spec_images", {}).values() if u}
        for url in snap.get("gallery", []):
            key = snap.get("gallery_cache", {}).get(url, "")
            if image_id(url) in excluded or not re.fullmatch("[0-9a-f]{64}", key):
                continue
            path = root / "gallery" / (key + ".png")
            if path.is_file():
                assets.append(dict(spec="", path=str(path), url=url, role="宣传图"))
                break
    return dict(job, materials=assets)


def draft_materials(job, root):
    from ..domain.materials import select
    import re
    snap = job["snapshot"]
    assets, warnings = select(snap, job["members"])
    paths = []
    unavailable = 0
    for asset in assets:
        for folder, mapping, url in (("gallery","gallery_cache",asset["url"]),
                                     ("thumbs","thumbnails",asset.get("fallback"))):
            key = snap.get(mapping, {}).get(url, "")
            if not re.fullmatch("[0-9a-f]{64}",key):
                continue
            path = root / folder / (key + ".png")
            if path.is_file():
                asset.update(path=str(path), thumbnail=folder=="thumbs")
                paths.append(str(path))
                break
        else:
            unavailable += bool(asset["url"])
    if unavailable:
        warnings.append(f"{unavailable} 张仅有链接，暂无本地预览")
    if any(a.get("thumbnail") for a in assets):
        warnings.append("部分规格使用缩略图预览")
    return dict(materials=assets, images=paths, material_note=" · ".join(warnings))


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
            if path.parent == root and path.exists():
                if str(path) not in paths:
                    paths.append(str(path))
                if len(paths) == 9:
                    break
                continue
            raw = path.read_bytes()
        with Image.open(BytesIO(raw)) as im:
            if min(im.size) < 100 or im.width * im.height > 30000000:
                raise ValueError("图片尺寸异常，请更换")
            pic = ImageOps.exif_transpose(im).convert("RGB")
            x, y = round(pic.width*.015), round(pic.height*.015)
            pic = pic.crop((x,y,pic.width-x,pic.height-y))
            buf = BytesIO()
            pic.save(buf, "JPEG", quality=94)
        dest = root / (sha256(buf.getvalue()).hexdigest()+".jpg")
        dest.write_bytes(buf.getvalue())
        if str(dest) not in paths:
            paths.append(str(dest))
        if len(paths) == 9:
            break
    if not paths:
        raise ValueError("请至少提供一张图")
    return paths
