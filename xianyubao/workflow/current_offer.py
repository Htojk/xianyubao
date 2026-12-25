"""Start the normal import graph from the browser workbench."""
from functools import partial
from uuid import uuid4

from ..adapters.imports import persist
from ..adapters.thumbnails import observe
from ..domain.links import normalize
from .ingest import build_import


def import_current(agent, caption):
    browser=agent.browser
    page=browser.current_page(caption)
    offer=normalize(page.url)
    if not offer:
        raise ValueError("请在 1688 商品详情页点击「铺货至闲鱼」")
    _,url=offer
    jobs=agent.jobs
    graph=build_import(partial(persist,jobs.root/"data.sqlite"))
    row,=graph.invoke(dict(batch=uuid4().hex,lines=url))["rows"]
    jobs.sync()
    key=row["task"]
    if agent.find(key)["step"]==2 and page.url.split("?")[0]==url:
        # N02 reloads once. Observe before reload to retain the image responses.
        if not hasattr(page,"offer_images"):
            observe(page)
        browser.pages[url]=page
    return key
