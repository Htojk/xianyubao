"""One active seller listing and one unambiguous draft per binding."""
from time import monotonic
from ..adapters.listings import active_rows, detail_matches, finished


def reconcile(agent, requested=None):
    b=agent.browser
    if b.blocked:
        return []
    pending=[j for j in agent.jobs.all() if j.get("seller") and j["step"] in (10,17)]
    targets=set()
    for j in pending:
        key=j["id"]
        if requested is not None:
            if key==requested:
                targets.add(key)
            continue
        page=b.pages.get("seller:"+key)
        if not page or getattr(page,"next_check",0)>monotonic():
            continue
        attempts=getattr(page,"checks",0)
        if attempts>=3 or not finished(page):
            continue
        page.checks=attempts+1
        page.next_check=monotonic()+30*(attempts+1)
        targets.add(key)
    if not targets:
        return []
    rows=active_rows(b)
    candidates={key:[] for key in targets}
    for item,(head,stamp) in rows.items():
        if len(head)<8 or agent.jobs.is_bound(item):
            continue
        possible=[j for j in pending if "".join(j["draft"].split()).startswith(head)
                  and stamp>=j["seller"].get("opened","")]
        if not any(j["id"] in targets for j in possible):
            continue
        hits=detail_matches(b,item,possible)
        if len(hits)==1 and hits[0] in targets:
            candidates[hits[0]].append(item)
    saved=[]
    for j in pending:
        ids=candidates.get(j["id"],[])
        if len(ids)!=1:
            continue
        item=ids[0]
        agent.save(j,19,item=item,listing="https://www.goofish.com/item?id="+item,
                   outcome="confirmed",verification="卖家在售列表与详情正文匹配")
        saved.append(j["id"])
    return saved
