from .cost import cents


def money(n):
    return f"{n//100}.{n%100:02d}"


def sale_price(n):
    # Keep the exact value of legacy quotes that predate the .9 rule.
    return f"{n//100}.9" if n % 100 == 90 else money(n)


def bounds(c):
    for end, low, high in ((10,5,10),(20,6,12),(30,10,20),(50,12,25),
                           (100,15,35),(300,25,60),(1000,50,120)):
        if c <= end*100:
            return c+low*100, c+high*100
    return c+max(12000,(c*8+99)//100), c+max(20000,c*15//100)


def quote(costs, text=""):
    locked = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split()
        if len(parts)!=2 or parts[0] in locked:
            raise ValueError("每档仅填一行数量和售价")
        locked[parts[0]] = cents(parts[1])
        if locked[parts[0]] % 100 != 90:
            raise ValueError("售价须以 .9 结尾，例如 19.9")
    if text.strip() and locked.keys()!=costs.keys():
        raise ValueError("档位必须齐全")
    out = {}
    prev, qty = 0, 1
    for q in sorted(costs,key=int,reverse=True):
        low, high = bounds(costs[q])
        low = max(low,prev*int(q)//qty+1)
        # First .9 at or above both the margin floor and the quantity constraint.
        price = locked.get(q, low + (90 - low) % 100)
        if not low <= price <= high:
            raise ValueError(f"{q} 件报价与利润线或阶梯规则冲突，请调整")
        out[q] = prev = price
        qty = int(q)
    return out
