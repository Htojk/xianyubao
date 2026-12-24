"""Normalize a supplier dispatch area to province, city and one district."""
import re
from pathlib import Path

_DATA = None
_ALIASES = {
    "广西": "广西壮族自治区", "内蒙古": "内蒙古自治区", "宁夏": "宁夏回族自治区",
    "新疆": "新疆维吾尔自治区", "西藏": "西藏自治区",
    "香港": "香港特别行政区", "澳门": "澳门特别行政区",
}


def _regions():
    global _DATA
    if _DATA is None:
        import json
        raw = json.loads((Path(__file__).with_name("regions.json")).read_text("utf8"))
        _DATA = []
        for province in raw:
            p = province["name"]
            for city in province.get("children", []):
                c = city["name"]
                for district in city.get("children", []):
                    _DATA.append((p, c, district["name"]))
                if not city.get("children"):
                    _DATA.append((p, c, c))
    return _DATA


def _strip_suffix(value):
    return re.sub(r"(?:特别行政区|壮族自治区|回族自治区|维吾尔自治区|自治区|省|市)$", "", value)


def resolve(raw):
    """Return exact province/city and first district, or empty strings when unsure."""
    text = re.sub(r"\s+", "", raw or "")
    if not text:
        return dict(province="", city="", district="", source="", raw="")
    regions = _regions()
    province = next((p for p, _, _ in regions if p in text), "")
    if not province:
        province = next((p for p, _, _ in regions
                         if len(_strip_suffix(p)) >= 2 and _strip_suffix(p) in text), "")
    if not province:
        for short, full in _ALIASES.items():
            if short in text:
                province = full
                break
    if not province:
        return dict(province="", city="", district="", source="", raw=raw)
    cities = list(dict.fromkeys(c for p, c, _ in regions if p == province))
    city = next((c for c in cities if c != "市辖区" and c != "县" and _strip_suffix(c) in text), "")
    if not city:
        city = next((c for c in cities if c in text), "")
    if not city and province in ("北京市", "天津市", "上海市", "重庆市"):
        city = next((c for c in cities if c == "市辖区"), cities[0])
    if not city:
        return dict(province=province, city="", district="", source="", raw=raw)
    district = next((d for p, c, d in regions if p == province and c == city and d in text), "")
    if not district:
        district = next((d for p, c, d in regions if p == province and c == city), "")
    return dict(province=province, city=city, district=district, source="", raw=raw)


def from_text(lines):
    """Only use the dispatch side of logistics, never the buyer destination."""
    lines = [str(x).strip() for x in lines if str(x).strip()]
    candidates = []
    for i, line in enumerate(lines):
        if re.match(r"^(发货地(?:址)?|发货城市|发货省市)\s*[:：]?", line):
            value = re.sub(r"^(发货地址|发货地|发货城市|发货省市)\s*[:：]?", "", line)
            candidates.append(value or "".join(lines[i+1:i+3]))
        if "送至" in line or "配送至" in line or line == "至":
            value = re.split(r"配送至|送至|^至$", line)[0].strip()
            candidates.append(value or (lines[i-1] if i else ""))
            if i >= 2 and not value:
                candidates.append(lines[i-2]+lines[i-1])
    for value in candidates:
        value = re.split(r"配送至|送至|发往|→",value)[0].strip()
        if not value or len(value)>30 or re.search("店铺|地址|产地|公司|收货|送达|目的地",value):
            continue
        result = resolve(value)
        if not result["city"]:
            places = {(p,c) for p,c,d in _regions()
                      if (not result["province"] or p==result["province"])
                      and (value in (c, _strip_suffix(c), d, _strip_suffix(d))
                           or (len(d)>2 and d in value)
                           or (result["province"] and d.endswith("市") and value.endswith(d[:-1])))}
            if len(places)==1:
                province,city=places.pop()
                result=resolve(province+city)
        if result["city"]:
            return dict(result,source="发货地",raw="")
    return resolve("")


def options(province, city=""):
    provinces = list(dict.fromkeys(p for p, _, _ in _regions()))
    if not province:
        return provinces
    cities = list(dict.fromkeys(c for p, c, _ in _regions() if p == province))
    if not city:
        return cities
    return list(dict.fromkeys(d for p, c, d in _regions() if p == province and c == city))


def label(item):
    if not item or not item.get("province"):
        return "发货地址待识别"
    if not item.get("city"):
        return item["province"]
    if item["city"] in ("市辖区", "县") or item["city"] == item["province"]:
        return item["province"]
    return f"{item['province']} {item['city']}"
