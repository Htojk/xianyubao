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
    return assets, warnings


def single_offer(snap, members):
    known = set(snap.get("specs", [])) | set(snap.get("spec_images", {})) | set(snap.get("offers", {}))
    return len(members)==1 and not known.difference({members[0]["spec"]})
