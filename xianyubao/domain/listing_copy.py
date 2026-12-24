"""N09. Only text from the current group can describe an option."""
import re

from .classify import clean
from .grouping import NUMBER

PROMPT = """你在为闲鱼买家写一条商品介绍。一个请求只写一个已拆分的商品。
source 仅用于识别商品种类。以 title 和 specs 为本组事实，不从货源总标题借用其他套装的特征。
用短句和日常中文。开头直接说品名和本组最有辨识度的特点，避免堆搜索词、空泛夸赞和重复提问。
从买家挑选或实际使用时的一处困惑切入，用本组规格给出具体选择建议。
selling 是本组独立的一段卖点，写 2 到 3 句，约 40 到 90 字。至少点出一个本组原有的具体特征，
说清这个特点在什么场景下有用。多款比较有依据的差异，不能把可选款数当成套内件数，
不能把单款附带物说成全组标配。单款聚焦本款。不要复述整张规格表或用交易提醒代替卖点。
例如解锁类可围绕难度和拆装过程，文房类可围绕尺寸与使用方式，摆件可围绕摆放空间。
只在规格支持时提及教程、包装和附件。资料少就少写，不虚构品牌、材质、年龄、效果、成色、
库存、转让经历、优惠、发货时效或售后承诺。禁止金额、链接、联系方式、Markdown 和字段标签。
note 用一句自然的话提醒买家核对选项或留言。不要写价格表，程序会逐条加入。
只返回 JSON 对象，字段均为不换行的字符串：
{"headline":"品名和核心特点","question":"具体选购疑问","guide":"选款建议","selling":"本组卖点","note":"交易提醒"}"""

FORBIDDEN = re.compile(
    r"[￥¥$]|元|块钱|售价|报价|到手价|标价|特价|低价|包邮|免邮|保真|正品|全新|保证|无瑕疵|清仓|搬家|闲置|亏本|原价|"
    r"发货|退换|售后|限量|最低价|库存|工厂直销|厂家直销|闭店|无毒|绝对安全|提升智力|"
    r"治疗|安神|助眠|https?://|www\.|微信|加微|省钱|[*#\x60]|(?:卖点|标题|规格|价格)[：:]")
FEATURE = re.compile(NUMBER + r"(?:件套|件装|个装|厘米|毫米|cm|岁|年级)|难度" + NUMBER
                     + r"|收纳袋|视频|图解|说明书|教程|磁吸|磁性|礼盒|彩盒|竹盒|魔方|纯棉|实木|榉木|红木|真皮",re.I)


def model_fields(result, facts):
    values = [clean(result[key], limit) for key,limit in
              (("headline",60),("question",80),("guide",100),("selling",160),("note",90))]
    text = "\n".join(values)
    if FORBIDDEN.search(text) or len(values[3]) < 12 or len(set(values)) != 5:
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
    return values


def local_fields(job):
    specs = [m["spec"].strip() for m in job["members"]]
    group = job["title"].strip().replace("【", "").replace("】", "")
    source = job.get("snapshot",{}).get("title","")
    categories = ("鲁班锁","孔明锁","九连环","七巧板","华容道","印泥","毛笔","象棋","围棋",
                  "风筝","折扇","灯笼","中国结","算盘","摆件","书签","笔记本","收纳盒")
    kind = next((word for text in (group,source) for word in categories if word in text), "")
    title = f"{kind} · {group}" if kind and kind not in group else group
    many = len(specs)>1
    first,last = specs[0],specs[-1]
    note = "看好哪款，留言告诉我款式和数量就行。" if many else "想了解这款的细节，可以留言问我。"
    levels = [re.search("难度"+NUMBER, s) for s in specs]
    sizes = [re.search(r"\d+(?:\.\d+)?\s*(?:厘米|毫米|cm|mm|寸|码)", s,re.I) for s in specs]
    if many and all(levels) and len({m[0] for m in levels})>1:
        question = "头一次玩，担心选得太难？"
        guide = "想先熟悉玩法，可以从"+levels[0][0]+"开始。" if levels[0][0] in ("难度一","难度1") else "先看难度标记，再选想挑战的那一档。"
        selling = f"{group}有{len(set(m[0] for m in levels))}档难度可选。"
        if all("收纳袋" in s for s in specs):
            selling += "每款都配收纳袋，玩完把零件放在一起，下次拿出来就能接着玩。"
        elif all("图解" in s for s in specs):
            selling += "每款都配图解，卡住时可以只看下一步，再自己试着往下解。"
        elif "入门" in first and "高阶" in last:
            question = "已经玩过入门款，想换个难一点的？"
            guide = "可以从进阶、中阶和高阶里挑一档。" if any("进阶" in s for s in specs) and any("中阶" in s for s in specs) else "可以按上次玩过的难度往上选。"
            selling += "从入门到高阶，区别在挑战难度。给玩过的人挑礼物，可以先问问对方上次解到了哪一档。"
        elif kind in ("鲁班锁","孔明锁","九连环"):
            selling += "可以先试着解开，再把顺序倒过来复原。和朋友一起玩，还能轮流出题，看谁先找出第一步。"
        else:
            selling += "想轻松试试或多花点时间琢磨，都能按自己的节奏挑一档。"
    elif many and all(sizes) and len({m[0] for m in sizes})>1:
        question = "看着款式相近，选哪个尺寸合适？"
        guide = "先量一下手边常用的那款，再对照下面的尺寸。"
        choices = list(dict.fromkeys(m[0] for m in sizes))
        selling = f"{group}标注的尺寸有{'、'.join(choices[:5])}。"
        selling += ("盖章时可以把常用印章的印面和印泥直径比一比，给边缘留点余量。"
                    if kind=="印泥" and all("直径" in s for s in specs) else "按实际使用的尺寸选，比只看图片更容易判断大小。")
    elif many:
        question = "这几款怎么选？"
        guide = "先看下面的款式区别，再对照各款报价。"
        if all(sizes) and kind in ("鲁班锁","孔明锁","九连环"):
            question = "大小一样，挑哪种造型？"
            guide = "先看外形，再按图里的拼接方式挑喜欢的款。"
            selling = f"这组有{len(specs)}种款式，包括{first}和{last}。可以挑一款试着拆解，再换个造型找找不同的解法。"
        elif all("套餐" in s and "推荐" in s for s in specs):
            selling = f"{group}按使用人群给出了推荐。比如{first}，还有{last}，送人时可以按对方的经验来挑。"
        elif all("说明书" in s for s in specs):
            selling = f"{group}每款都有说明书。比如{first}，不熟悉步骤时可以随手翻看，不必靠记忆反复试。"
        else:
            selling = f"{group}有{len(specs)}款可选，包括{first}和{last}。各款可以单独选，不需要把整组一起买下。"
    else:
        question = "这款怎么玩？" if kind in ("鲁班锁","孔明锁","九连环") else "想确认具体是哪一款？"
        guide = "可以先试着拆开，再按记住的顺序复原。" if "怎么玩" in question else f"这里对应的是{first}。"
        if "视频" in first or "图解" in first:
            question = "遇到不会的步骤怎么办？"
            guide = "可以先自己试，再对照配套资料找线索。"
            aids = "、".join(a for a in ("说明书","视频","图解") if a in first)
            selling = f"{group}配有{aids}。不用从头跟到尾，找到卡住的那一步，看清动作后再继续。"
            if "说明书" in first and "视频" in first:
                selling = f"{group}配有{aids}。先翻说明书找对应的款式，遇到看不清的动作，再暂停视频对着试。"
            elif "进阶" in first:
                selling = f"{group}是进阶款，配有{aids}。想多一点挑战，可以先独立拆解，再对照步骤看看有没有更顺手的解法。"
        elif "收纳袋" in first:
            selling = f"{group}配有收纳袋。玩完把散件一起收好，下次拿取时不用四处找。"
        elif "魔方" in first and "锁" in first:
            selling = f"{first}，一套里有两种玩法。拆装玩累了，还可以换魔方试着还原颜色。"
        elif "入门" in first and kind in ("鲁班锁","孔明锁"):
            selling = f"{first}。想试试拆锁的手感，可以从这套开始。拆开一件就试着装回去，比较容易记住每一步。"
        elif kind in ("鲁班锁","孔明锁","九连环"):
            selling = f"{first}。想和朋友一起挑战，可以一个人拆、另一个人装，再交换试试，看看谁先找到窍门。"
        else:
            selling = f"{group}对应{first}。" if first!=group else f"这款是{group}。"
            selling += {"风筝":"周末去空旷的地方，可以和朋友轮流放飞。","折扇":"出门时合起来随身带，想扇风时再展开。",
                        "象棋":"在家摆上一局，和家人慢慢琢磨下一步。","摆件":"想放在桌面或书架上，可以先比一比预留的位置。"
                        }.get(kind,"想搭配手边已有的物件，可以先对照这款的规格和细节图。")
    return title,question,guide,selling,note
