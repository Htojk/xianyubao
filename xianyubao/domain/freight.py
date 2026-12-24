"""Keep a displayed freight minimum distinct from a confirmed charge."""
import re
from decimal import Decimal

AMOUNT = r"\d{1,8}(?:\.\d{1,2})?"
FREIGHT = re.compile(r"(?:运费|快递费|邮费)[:：]?[¥￥]?("+AMOUNT+r")元?(起(?:步)?)?")


def freight(evidence):
    values = set()
    for line in evidence:
        text = re.sub(r"\s+", "", line)
        match = FREIGHT.fullmatch(text)
        if match:
            values.add((Decimal(match[1]),bool(match[2])))
        elif text in ("包邮","免运费","运费包邮","运费免运费","免邮"):
            values.add((Decimal(0),False))
        elif re.match(r"^(运费|快递费|邮费)[:：]?[¥￥]?\d",text):
            return ""
    if len(values)!=1:
        return ""
    amount, lower = values.pop()
    return format(amount.normalize(),"f") + ("起" if lower else "")


def displayed(snap):
    return snap.get("freight") if "freight" in snap else freight(snap.get("evidence",[]))


def estimate(value):
    return bool(re.fullmatch(AMOUNT+"起",value))
