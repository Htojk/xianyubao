"""N09: one style and one group per listing."""
import re
from random import choice

from .classify import clean
from .grouping import NUMBER


STYLES = {
    "生活场景": """写一段买家能想象的日常小场景。用时间、地点或人物的动作开场，
自然带出当时想做什么、哪里不方便。接着让商品出现在这个场景里，用一两个动作说明它能帮什么忙。
像朋友聊天，句子有长有短。不要设问，不要假装自己买过或用过。""",
    "痛点直说": """像在回复一位遇到麻烦的买家。用一句简短问话点出真实使用障碍，
紧接着直说这个商品的哪个特性解决了哪一步麻烦。卖点写具体的因果，不铺陈故事，不制造焦虑。
只问一次，不能问怎么买、选哪款、什么规格。""",
    "细节体验": """用体验分享的口吻，先点出买家想获得的体验，再用连续的具体动作展示实现过程。
聚焦一个有辨识度的细节，比如拆解后反向复原、盖章时让印面均匀蘸色。让读者看懂使用前后有什么变化。
用陈述句，避免问答、命令式推销、虚构亲测和笼统评价。""",
}

BASE_PROMPT = """为当前组写一条闲鱼商品文案。source 只用于识别商品品类，title 是分组名，不是成品标题。
六个字段合计尽量控制在120字内，标题不超过28字，其余每项一句，避免重复列举规格或附件。
不得写价格、预估、约价或成本，售价由程序统一填入。只用 title 和 specs 支持的细节。先想清楚买家为什么需要它，商品如何满足需要，再谈选款。
headline 是独立商品标题，开头写可搜索的具体品名，再写本组可验证的特点和用途。看这一行就知道卖什么。
不要单独写组名、包装、件数、款号、营销词，也不要出现内部组号。标题示意：鲁班锁六件套｜动手拆解与复原，经典礼盒装。
need 写实际使用场景中的需求或痛点，solution 写产品如何满足，二者都禁止讨论选规格、比价和下单。
selling 是本组独立卖点段，结合组内明确特点，解释对使用者的实际价值，不重复开场。
guide 放在卖点之后。多款仅用一句说明有依据的差异，单款给实用提示，不强行问怎么选。
note 用一句自然的交易提醒收尾。款数不等于套装件数。不要把某款的附件写成全组标配。
不要捏造品牌、材质、年龄、功效、成色、转让经历、优惠、发货或售后承诺。禁止金额、链接、联系方式、
Markdown 和字段标签。程序插入报价。只返回一个 JSON 对象，每字段一行字符串：
{"headline":"具体品名与特点","need":"使用需求","solution":"满足方式","selling":"本组卖点","guide":"选款或用法","note":"提醒"}
本次写作风格：
"""


def choose_style():
    return choice(tuple(STYLES))


KINDS = ("木器修补膏","修补膏","鲁班锁","孔明锁","九连环","七巧板","华容道","印泥","毛笔","象棋","围棋","风筝",
         "折扇","灯笼","中国结","算盘","摆件","书签","笔记本","收纳盒","保温杯","水杯","茶杯",
         "杯子","卫衣","中性笔","宣纸","印章","香囊","竹笛","古琴","团扇","麻将","剪纸","拼图")


def category(facts):
    return next((k for text in (facts["title"],facts["source"]) for k in KINDS if k in text), "")


def compact(text):
    text = re.sub(r"厂家直销|批发|现货供应|全新|清仓|包邮|正品|跨境|[· ]*第\d+组", "", text)
    return text.replace("【","").replace("】","").strip(" ·-")


def product_name(facts):
    group = re.split(r"[,， ](?:赠|送|含赠品)",compact(facts["title"]),maxsplit=1)[0]
    if re.search(r"第\d+组",facts["title"]):
        group = " ".join(filter(None,(group, compact(facts["specs"][0])+"等")))
    kind = category(facts)
    if kind:
        return group if kind in group else f"{kind} {group}".strip()
    source = compact(facts["source"])
    source = re.split(r"[，,|｜/]",source)[0][:22]
    if not source or source in group:
        return group or compact(facts["specs"][0])
    return source if group in source else f"{source} {group}".strip()


FORBIDDEN = re.compile(
    r"预估|估价|约价|预计售价|参考价|[￥¥$]|元|块钱|售价|报价|到手价|标价|特价|低价|包邮|免邮|保真|正品|全新|保证|无瑕疵|清仓|搬家|闲置|亏本|原价|"
    r"发货|退换|售后|限量|最低价|库存|工厂直销|厂家直销|闭店|无毒|绝对安全|提升智力|"
    r"治疗|安神|助眠|https?://|www\.|微信|加微|省钱|[*#\x60]|(?:卖点|标题|规格|价格)[：:]")
FEATURE = re.compile(NUMBER + r"(?:件套|件装|个装|厘米|毫米|cm|岁|年级)|难度" + NUMBER
                     + r"|收纳袋|视频|图解|说明书|教程|磁吸|磁性|礼盒|彩盒|竹盒|魔方|纯棉|实木|榉木|红木|真皮",re.I)


def model_fields(result, facts):
    values = [clean(result[key], limit) for key,limit in
              (("headline",60),("need",80),("solution",100),("selling",160),("guide",90),("note",90))]
    text = "\n".join(values)
    headline, need, solution, selling, guide, note = values
    kind = category(facts)
    if kind and kind not in headline[:12]:
        raise ValueError
    if not kind and facts["source"] and not any(
            facts["source"][i:i+2] in headline for i in range(len(facts["source"])-1)):
        raise ValueError
    if (headline in (kind, facts["title"]) or len(headline)<4 or re.search(r"第\d+组|[?？]",headline)
            or re.search(r"怎么选|如何选|挑选|选什么|买哪|哪款|几款可选|款可选|挑哪|选哪|选错|选购|选款|款式|规格|下单|价格|比价|看图选",need+solution)):
        raise ValueError
    if FORBIDDEN.search(text) or len(selling) < 12 or len(set(values)) != 6:
        raise ValueError
    source = "\n".join([facts["title"],*facts["specs"]]).lower()
    if any(token.lower() not in source for token in FEATURE.findall(text)):
        raise ValueError
    numbers = set(re.findall(r"\d+(?:\.\d+)?",source))
    if not set(re.findall(r"\d+(?:\.\d+)?",text)) <= numbers:
        raise ValueError
    if len(facts["specs"])>1:
        for extra in ("视频","收纳袋","图解","说明书","教程","魔方"):
            if extra in text and not all(extra in s for s in facts["specs"]):
                raise ValueError
    # Require a concrete group anchor in the selling paragraph itself.
    anchors = re.findall(r"[\u4e00-\u9fffA-Za-z0-9]+",source)
    if not any(word[i:i+2] in values[3].lower() for word in anchors for i in range(len(word)-1)):
        raise ValueError
    return headline,need,solution,selling+guide,note


# Each pair describes a need and an action. Selection advice belongs in paragraph two.
OPENINGS = {
    "修补": (
        ("搬动家具时不小心磕出一道印子。","小面积的划痕可以用修补膏局部补色。"),
        ("家具上的划痕太显眼？","选接近原色的修补膏，只处理有划痕的地方。"),
        ("想让修补处和周围颜色更接近。","先在不显眼处试色，再少量补到划痕处。")),
    "解锁": (
        ("晚饭后想和家人一起玩一会儿，又不想各自盯着手机。","拿一把锁放在桌上，一个人找松动的地方，另一个人试着把它拼回去。"),
        ("玩具拆开一次就没意思了？","解开只是上半场，把散开的零件按原样装回去，还得再动一回脑筋。"),
        ("喜欢慢慢琢磨机关的人，往往最享受找到突破口的那一下。","推一推、转一转，找到能先移开的那一件，再沿着线索一步步拆开。")),
    "印泥": (
        ("写完一幅字，最后一步就是在落款旁盖上自己的章。","把印面在印泥上轻蘸几次，再平稳按下，给作品留个落款。"),
        ("盖章时边角常常漏一块？","用印泥给印面分几次轻轻上色，先在废纸上试盖，看看四角有没有蘸到。"),
        ("想让印章的细线和边框都印在纸上，蘸色这一步值得慢一点。","让印面轻触印泥，转个方向再蘸一次，抬起来看看边沿有没有空白。")),
    "随身": (
        ("出门带着用，最怕小件分散在包里。","用完放回随附的收纳袋里，取用时直接拿出整袋。"),
        ("每次出门都要重新翻找零碎物件？","把它们放进配套的收纳袋，出门时一起带上。"),
        ("想让包里整齐些，取用也方便。","把小件拢到一起装进袋里，再打开时就能集中找到。")),
    "入门": (
        ("第一次上手，总有几步不太熟悉。","把配套资料放在旁边，边看边试就方便多了。"),
        ("操作到一半卡住了？","对照附带的资料，找到刚才那一步，再接着往下试。"),
        ("想自己动手摸索，也希望随时有个参考。","先试一遍，再对照配套资料，看看哪一步可以调整。")),
    "棋类": (
        ("周末家里来了朋友，聊完近况还想一起做点什么。","摆开棋盘对弈一局，等对方落子时也能一起琢磨棋路。"),
        ("想找个两个人都能参与、又不用一直看屏幕的消遣？","面对面下一局，每人轮流走一步，一盘结束还能复盘。"),
        ("下棋的乐趣，有时就在落子之前的那几秒。","把局面摆出来，试着推演两种走法，再看看对手怎样应对。")),
    "文房": (
        ("晚上留出一小段时间练字，想把一个笔画多练几遍。","铺好纸、蘸好墨，从起笔到收笔慢慢写，再并排看看变化。"),
        ("练字时总觉得起笔和收笔不好掌握？","把同一个笔画连续写几次，对照墨迹看看提按和转折的差别。"),
        ("想体会笔锋在纸上轻重变化的感觉，可以从一横开始。","从落笔、行笔到收笔，放慢动作，看看线条哪里粗、哪里细。")),
    "收纳": (
        ("每天出门前，桌上的小东西总要翻半天。","把常用的集中放进收纳盒，用完放回原处，下一次伸手就能找。"),
        ("桌面刚整理好，小物件又散了一桌？","用收纳盒给零碎物品划个固定位置，取用后随手归位。"),
        ("喜欢桌面留点空白，也希望常用物件就在手边。","把小物按使用频率集中收好，桌面就能腾出一块做事的地方。")),
    "摆设": (
        ("家里有个空着的角落，想添点变化，又不想大动家具。","把装饰放在视线容易落到的位置，就有了一个小小的视觉重点。"),
        ("想换换家里的气氛，又不想重新布置整个房间？","先从一处小装饰入手，和旁边的颜色、留白一起搭配。"),
        ("想让家里的一角看起来更有层次，可以从一件装饰开始。","在周围留一点空白，换个角度看看轮廓和细节。")),
    "拼图": (
        ("想和孩子坐下来玩一会儿，正好可以一起动手拼图。","一个人找形状，另一个人试方向，轮流把图案拼出来。"),
        ("想找个不用打开手机也能一起玩的小游戏？","把拼块摆在桌上，先找边角，再一起试着把剩下的空位填满。"),
        ("喜欢把零散的形状一点点拼成完整图案？","拿起一块换几个方向，比对边缘，找到刚好合上的位置。")),
}

FAMILIES = {"木器修补膏":"修补","鲁班锁":"解锁","孔明锁":"解锁","九连环":"解锁","象棋":"棋类","围棋":"棋类",
            "宣纸":"文房","毛笔":"文房","收纳盒":"收纳","灯笼":"摆设","摆件":"摆设","中国结":"摆设",
            "七巧板":"拼图"}


def local_fields(facts,style):
    specs = facts["specs"]
    first,last = specs[0],specs[-1]
    group = compact(facts["title"]) or compact(first)
    kind = category(facts)
    family = FAMILIES.get(kind,kind)
    title = product_name(facts)
    levels = list(dict.fromkeys(m[0] for s in specs if (m:=re.search("难度"+NUMBER,s))))
    sizes = list(dict.fromkeys(m[0] for s in specs if (m:=re.search(r"\d+(?:\.\d+)?\s*(?:厘米|毫米|cm|mm|寸|码)",s,re.I))))
    aids = [a for a in ("说明书","视频","图解","收纳袋") if all(a in s for s in specs)]
    many = len(specs)>1
    detail = ""
    if aids:
        detail = "配"+"、".join(aids)
    elif len(levels)>1:
        detail = f"{len(levels)}档难度可选"
    elif sizes:
        detail = "、".join(sizes[:3])
    elif many:
        detail = f"{len(specs)}款可选"
    elif first not in title:
        detail = compact(first)[:20]
    if detail in title:
        detail = ""
    elif detail.startswith(group):
        detail = detail[len(group):]
    if levels and not many:
        detail = levels[0] if levels[0] not in title else ""
    if family=="解锁":
        use = ("桌面拆装游戏","拆开再复原","解锁与拼装")[tuple(STYLES).index(style)]
        detail = " ".join(filter(None,(use,detail)))
    if detail and detail not in title:
        title += "｜"+detail

    group = re.split(r"[,， ](?:赠|送|含赠品)",group,maxsplit=1)[0]
    if family not in OPENINGS and aids:
        family = "随身" if "收纳袋" in aids else "入门"
    if family in OPENINGS:
        need,solution = OPENINGS[family][tuple(STYLES).index(style)]
    else:
        name = kind or compact(facts["source"])[:12] or group[:12]
        need,solution = (
                (f"日常要用到{name}，临时找起来总有些麻烦。",f"可以把这款{group}备在常用的地方，需要时随手拿取。"),
                (f"手边正缺一件{name}，想把常用的东西配齐？",f"这款{group}可以考虑，和手边的物件搭配使用。"),
                (f"想给日常用的{name}换个搭配。",f"可以从{group}入手，和原来的物件放在一起看看整体效果。")
            )[tuple(STYLES).index(style)]

    if "收纳袋" in aids:
        selling = f"{group}配有{'、'.join(aids)}。零件用完可以一起装回袋里，下次不用到处找。"
    elif aids:
        selling = f"{group}配有{'、'.join(aids)}。遇到卡住的地方，可以只看那一步，再自己接着试。"
    elif len(levels)>1:
        selling = f"{group}有{len(levels)}档难度，想轻松玩一会儿或者给自己出道难题都有对应的玩法。"
    elif family=="解锁" and "魔方" in first:
        selling = f"{group}把两种挑战放在了一起，拆装之外还能转动魔方、还原颜色。"
    elif family=="解锁" and not many:
        selling = f"{first}。可以记下每一步拆解的顺序，隔一会儿再试着独立复原。"
    elif family=="印泥" and sizes:
        selling = f"{group}标出了尺寸，盖章时可以给印面四周留些余量，边角也有地方蘸色。"
    elif many and " / " in first and all(s.partition(" / ")[2]==first.partition(" / ")[2] for s in specs):
        common=first.partition(" / ")[2]
        extra = re.split(r"[,， ](?=赠|送|含赠品)",common,maxsplit=1)
        selling = extra[-1]+"。"
    elif many:
        selling = f"{group}有{len(specs)}款可选，包括{first}和{last}，各款单独计价。"
    else:
        selling = f"这款是{first}。" if group in first else f"{group}对应{first}。"
    if many and "难度一" in levels:
        guide = "初次尝试可以从难度一开始，玩过的再往上挑。"
    elif many and sizes and len(sizes)>1:
        guide = "先量一下手边常用的尺寸，再对照下面的规格。"
    elif many:
        guide = ""
    else:
        guide = ""
    note = "留言告诉我想要的款式和数量就行。" if many else "想确认这款的细节，可以留言问我。"
    return title,need,solution,selling+guide,note
