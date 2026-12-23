"""Reusable N04 rules. None means unresolved, empty string means proposed exclusion."""
import re
import unicodedata
from collections import Counter


NUMBER = r"[零一二两三四五六七八九十百\d]+"
PACK = re.compile(NUMBER + r"(?:件|个|只|支|套|盒|片|袋|瓶|双|包|卷|枚|罐|条|本|根|对|颗|块|张)(?:套装?|装|组合)")
LABEL = re.compile(r"【([^】]+)】|\[([^\]]+)\]")
VARIANT = re.compile(r"难度|入门款?|进阶款?|高阶款?|初级|中级|高级|推荐|适合")
ACCESSORY = re.compile("替换装|印泥油|补充液|配件")


def package_key(spec):
    """A concrete bundle takes precedence over leading promotional/level text."""
    text = spec.strip()
    labels = list(LABEL.finditer(text))
    base, _, extra = text.partition("+")
    if extra and not re.match(r"\s*(?:说明|视频|图解|教程|详解|收纳袋)", extra):
        return text if PACK.search(base) else None
    for label in labels:
        content = label[1] or label[2]
        if PACK.search(content):
            rest = LABEL.sub("", base)
            kind = strip_options(VARIANT.split(re.split("送|赠|超值", rest, maxsplit=1)[0], 1)[0])
            return label[0] + kind
        if re.search("试玩装|体验装|试用装", content):
            return label[0]
    base = LABEL.sub("", base).strip()
    pack = PACK.search(base)
    if pack:
        before = strip_options(base[:pack.start()]).rstrip()
        prefix = before + ("-" if base[:pack.start()].endswith("-") else "") + pack[0]
        if prefix.startswith("-"):
            prefix = prefix[1:]
        packaging = next((m[0] for m in labels if re.search("盒|包装", m[0])), "")
        if not packaging:
            match = re.search("礼盒装|彩盒装|竹盒装", base[pack.end():])
            packaging = match[0] if match else ""

        series = next((m[0] for m in labels if not VARIANT.search(m[0]) and m[0] != packaging), "")
        # A trailing product type or model can distinguish equal-size packs.
        tail = VARIANT.split(base[pack.end():], 1)[0].split("(")[0]
        tail = strip_options(tail.replace(packaging, ""))
        return series + prefix + packaging + tail
    series = re.match(r"(.{1,32}?套餐)" + NUMBER + r"(?=\s|推荐|$)", base)
    if series:
        return series[1]
    return None


# Only remove options at boundaries, preserving model numbers and product nouns.
COLOR = r"(?:黑|白|红|黄|蓝|绿|紫|橙|粉|灰|棕|银|金|米白|藏青|卡其|浅蓝|深蓝|浅灰|深灰|天蓝|墨绿|酒红|咖啡|透明)色?"
SIZE = r"(?:[大小中]号|均码|加大码|[大小中]码|(?<![A-Za-z0-9])(?:X{0,4}[SL]|M)码?|\d+(?:\.\d+)?(?:cm|mm|厘米|毫米|码|寸))"
SUFFIX = re.compile(r"(?:颜色[:：]?|尺码[:：]?)?(?:" + COLOR + "|" + SIZE + r")$", re.I)
LEADING = re.compile(r"^(?:" + COLOR + "|" + SIZE + r")[\s|/,，_-]+", re.I)
MODEL = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{1,8}[- ]?\d+[A-Za-z0-9-]*")
SEPARATORS = " []()【】 -_/|,，:;；"


def strip_options(value):
    text = value.strip(SEPARATORS)
    while text:
        rest = SUFFIX.sub("", LEADING.sub("", text)).strip(SEPARATORS)
        if rest == text:
            break
        text = rest
    return text


def normalize(value):
    # Keep the original specification unchanged in all persisted rows.
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", value)).strip()


def rule_keys(specs):
    keys, candidates = [], []
    for raw in specs:
        spec = normalize(raw)
        key = package_key(spec)
        if key is None and ACCESSORY.search(spec) and not re.search(r"含配件|带配件|送配件|配件齐全", spec):
            key = ""
        if key is None:
            stem = strip_options(re.split("难度|推荐|适合", spec, maxsplit=1)[0])
            if stem and stem != spec and len(stem) >= 2:
                key = stem
            elif MODEL.search(spec):
                key = spec
        if key and len(key) > 64:
            key = None
        keys.append(key)
        head = re.split(r"[\s（(【:|/，,]|[-_](?!\d)", spec, maxsplit=1)[0]
        if not head:
            label = LABEL.match(spec)
            if label and not VARIANT.search(label[0]):
                head = label[0]
        if (head == spec or not 2 <= len(head) <= 64 or not strip_options(head) or MODEL.search(spec)
                or head in {"新款","推荐","热卖","爆款","现货","特价","包邮","默认","标准"}):
            head = ""
        candidates.append(head)
    counts = Counter(candidates)
    # Weak prefix matches are fallback suggestions. An enabled model can refine them.
    weak = [token if token and counts[token] > 1 else None for token in candidates]
    if keys and all(key == "" for key in keys):
        keys = [None] * len(keys)
    return keys, weak
