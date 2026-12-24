"""Build the small offline province/city/district table from china-division."""
import json
from pathlib import Path


def main():
    source = Path(__file__).resolve().parents[1] / "build" / "china-division-pca.json"
    raw = json.loads(source.read_text("utf8"))
    provinces = []
    for province in raw:
        if province["name"] not in {
            "北京市", "天津市", "上海市", "重庆市", "河北省", "山西省", "内蒙古自治区",
            "辽宁省", "吉林省", "黑龙江省", "江苏省", "浙江省", "安徽省", "福建省",
            "江西省", "山东省", "河南省", "湖北省", "湖南省", "广东省", "广西壮族自治区",
            "海南省", "四川省", "贵州省", "云南省", "西藏自治区", "陕西省", "甘肃省",
            "青海省", "宁夏回族自治区", "新疆维吾尔自治区",
        }:
            continue
        provinces.append({
            "name": province["name"],
            "children": [{
                "name": city["name"],
                "children": [{"name": district["name"]} for district in city.get("children", [])],
            } for city in province.get("children", [])],
        })
    target = Path(__file__).resolve().parents[1] / "xianyubao" / "domain" / "regions.json"
    target.write_text(json.dumps(provinces, ensure_ascii=False, separators=(",", ":")), "utf8")
    print(f"{len(provinces)} provinces, {sum(len(p['children']) for p in provinces)} cities, "
          f"{sum(len(c['children']) for p in provinces for c in p['children'])} districts -> {target}")


if __name__ == "__main__":
    main()
