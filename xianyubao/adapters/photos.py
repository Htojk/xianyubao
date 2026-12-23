from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image, ImageOps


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
