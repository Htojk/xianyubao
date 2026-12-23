"""Select local draft material by membership, never by global gallery offset."""
import re
from urllib.parse import urlsplit


def image_id(url):
    # 1688 serves the same photo as .jpg_sum.jpg and .jpg_.webp.
    path = urlsplit(url).path
    return re.sub(r"(?i)(\.(?:jpg|jpeg|webp|png))_[^/]*$", r"\1", path)


def select(snap, members):
    specs = snap.get("spec_images", {})
    gallery = snap.get("gallery", [])
    by_id = {image_id(url):url for url in gallery}
    excluded = {image_id(url) for url in specs.values() if url}
    assets = []
    warnings = []
    for row in members:
        name = row["spec"]
        url = specs.get(name, "")
        assets.append(dict(role="规格图", spec=name, url=by_id.get(image_id(url),url) if url else "",
                           fallback=url))
    missing = sum(not item["url"] for item in assets)
    if missing:
        warnings.append(f"{missing} 款缺少规格图")
    single = len(members)==1
    limit = 5 if single else 1
    count = 0
    for url in gallery:
        key = image_id(url)
        if not key or key in excluded:
            continue
        excluded.add(key)
        assets.append(dict(role="附图" if single else "宣传图",spec="",url=url))
        count += 1
        if count == limit:
            break
    if single and count < 3:
        warnings.append(f"附图仅 {count} 张，目标 3–5 张")
    if not single and not count:
        warnings.append("缺少宣传图")
    return assets, warnings
