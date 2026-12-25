"""Reuse image responses already loaded by the offer page. No extra requests."""
from collections import OrderedDict
from hashlib import sha256
from io import BytesIO

from PIL import Image
from .photos import cache_path, cropped_jpeg
from playwright.sync_api import Error


def observe(page):
    responses = page.offer_images = OrderedDict()

    def remember(response):
        if response.request.resource_type == "image" and response.status == 200:
            responses[response.url] = response
            if len(responses) > 512:
                responses.popitem(last=False)

    page.on("response", remember)


def cache(page, urls, root, *, gallery=False):
    saved = {}
    for url in dict.fromkeys(urls):
        response = getattr(page, "offer_images", {}).get(url)
        if not response:
            continue
        try:
            if int(response.headers.get("content-length", "0")) > 4_000_000:
                continue
            data = response.body()
            if len(data) > 4_000_000:
                continue
            key = sha256(data).hexdigest()
            folder = root / ("gallery" if gallery else "thumbs")
            folder.mkdir(exist_ok=True)
            path = cache_path(folder, key)
            if not path.exists():
                with Image.open(BytesIO(data)) as im:
                    if im.width * im.height > 16_000_000:
                        continue
                    im.thumbnail((1600, 1600) if gallery else (280, 280))
                    path.write_bytes(cropped_jpeg(im))
            saved[url] = key
        except (Error, OSError, ValueError, Image.DecompressionBombError, SyntaxError):
            continue
    return saved
