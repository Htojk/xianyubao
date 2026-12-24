"""Cross-row evidence for color variants. Never infer identity from price alone."""
import re
from collections import defaultdict
from decimal import Decimal

from .grouping import COLOR, MODEL, PACK, normalize


def comparison(snap, specs):
    # Only send equivalent-price row IDs, never amounts, stock or shop details.
    prices = defaultdict(list)
    dimensions = {}
    for i, spec in enumerate(specs):
        price = str(snap.get("offers", {}).get(spec, {}).get("price", ""))
        if re.fullmatch(r"\d+(?:\.\d{1,2})?", price) and Decimal(price)>0:
            prices[Decimal(price)].append(i)
        axes = snap.get("dimensions", {}).get(spec)
        if axes:
            dimensions[i] = axes
    return dimensions, [ids for ids in prices.values() if len(ids)>1]


def embedded_colors(specs, equal_prices):
    """A trailing serial may index options. Retain series, product and package."""
    buckets = defaultdict(dict)
    for i, raw in enumerate(specs):
        spec = normalize(raw)
        match = re.fullmatch(r"(.*?)[【\[(](" + COLOR + r")[】\])](.*)", spec)
        if not match or PACK.search(spec):
            continue
        before, color, after = (s.strip() for s in match.groups())
        serial = re.match(r"^([A-Za-z]{1,8}[-_]?\d+)[-_]\d+\s*(?=[\u4e00-\u9fff])", before)
        if serial:
            before = serial[1] + " " + before[serial.end():]
        if after.isascii() and after.isalpha():
            after = after.upper()
        label = (before + " " + after).strip()
        if 2 <= len(label) <= 64:
            buckets[label][i] = color.removesuffix("色")
    result = {}
    for label, options in buckets.items():
        if (len(options) >= 2 and len(set(options.values())) == len(options)
                and any(options.keys() <= set(ids) for ids in equal_prices)):
            result.update(dict.fromkeys(options, label))
    return result


def color_groups(specs, dimensions, equal_prices, title):
    buckets = defaultdict(dict)
    for i, spec in enumerate(specs):
        axes = dimensions.get(i, [])
        colors = [j for j,(k,_) in enumerate(axes) if k.strip(" ：:") in
                  ("颜色","颜色分类","色号","花色","色系","配色")]
        if len(colors)==1:
            pos = colors[0]
            option = normalize(axes[pos][1])
            base = " / ".join(normalize(v) for j,(_,v) in enumerate(axes) if j!=pos)
        elif len(axes)>1 and axes[0][0]:
            continue
        else:
            # Older snapshots join dimensions with a spaced slash. Do not
            # split unit text such as g/支 or interpret arbitrary SKU codes.
            option, _, base = normalize(spec).partition(" / ")
        if (not re.fullmatch(r"[\u4e00-\u9fffA-Za-z]{1,10}",option)
                or MODEL.search(option) or PACK.search(option)
                or re.search("套装|礼盒|配件|补充|替换|升级|型号|加厚|款|版|装$|专用|功能|教程",option)):
            continue
        known = bool(re.fullmatch(COLOR,option) or (len(option)<=3 and option.endswith("色")))
        buckets[base][i] = (known, bool(colors))

    locked = embedded_colors(specs, equal_prices)
    for base, rows in buckets.items():
        if len(rows)<2:
            continue
        common_price = any(rows.keys() <= set(ids) for ids in equal_prices)
        known = sum(k for k,_ in rows.values())
        labeled = all(label for _,label in rows.values())
        # Sellers also put unrelated products in a field called "颜色".
        # Require corroboration before treating an entire axis as cosmetic.
        if not (known==len(rows) or (common_price and ((known>=2 and base) or (labeled and (known or base))))):
            continue
        label = base or title
        if len(label)>64:
            continue
        locked.update(dict.fromkeys(rows, label))
    return locked
