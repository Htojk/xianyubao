"""Offline seller contract. All browser requests are intercepted."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image
from playwright.sync_api import sync_playwright
from PySide6.QtWidgets import QApplication

from xianyubao.adapters.browser import Browser
from xianyubao.adapters.jobs import Jobs
from xianyubao.adapters.seller import URL
from xianyubao.ui.shell import Desktop
from xianyubao.workflow.agent import Agent
from xianyubao.workflow.seller import prepare_forms

HTML="""<style>[contenteditable]{white-space:pre-wrap}img{height:50px;width:50px}</style>
<div class="ant-form-item">宝贝图片<span class="ant-upload-select"><img style="width:12px;height:12px" src="data:image/gif;base64,R0lGODlhAQABAAD/ACwAAAAAAQABAAACADs="></span><input accept="image/png" type="file" multiple onchange="photos(this)"></div>
<div class="ant-form-item">宝贝描述<div contenteditable="true" class="editor" id="copy"
 oninput="meterText.innerText=this.innerText.length+'/1500'"></div><span id="meterText">0/1500</span></div>
<button id="add" onclick="spec.hidden=false">添加规格类型</button>
<div hidden id="spec">
<input id="itemProperties_0_propertyName" type="search"
 onkeydown="if(event.key==='Enter'){window.axis=this.value;more()}">
<div class="ant-select-item-option" onclick="more()">颜色</div>
<button id="itemProperties_0_supportImage" aria-checked="true"></button>
<div id="values"></div></div>
<div id="single"><input placeholder="0.00"><input placeholder="1"></div>
<table><tbody id="priceRows"></tbody></table>
<button onclick="window.published=true">发布</button>
<script>
function photos(el) {
 document.getElementById('copy').innerText=''
 meterText.innerText='0/1500'
 for(const file of el.files){
  const img=document.createElement('img')
  img.src=URL.createObjectURL(file)
  img.style.width=img.style.height=el.closest('#values')?'26px':'96px'
  el.parentNode.appendChild(img)
  const remove=img.cloneNode()
  remove.style.width=remove.style.height='18px'
  el.parentNode.appendChild(remove)
 }
}
function more(){
 const box=document.createElement('div')
 const field=document.createElement('input')
 field.id='itemProperties_0_propertyValues_'+values.children.length+'_propertyValue'
 field.placeholder='请输入具体的'+(window.axis||'颜色')
 box.append(field)
 values.append(box)
 field.onchange=()=>{
  const img=document.createElement('input')
  img.type='file';img.accept='image/png';img.onchange=()=>photos(img);box.append(img)
  priceRows.insertAdjacentHTML('afterbegin','<tr class="ant-table-row"><td>'+field.value+
      '</td><td><input placeholder="0.00"></td><td><input placeholder="0"></td></tr>')
  more()
 }
}
</script>"""


def login_checks(browser):
    from xianyubao.adapters.seller import quick_entry
    passport="https://passport.goofish.com/mini_login.htm"
    login='<button onclick="parent.postMessage(\'entered\',\'*\')">快速进入</button><div>其他账号登录</div>'
    page=browser.ctx.new_page()
    page.goto(URL)
    page.evaluate("location.hash='/login'")
    for content in ("手机扫码安全登录", login+login, login+"<div>滑动验证</div>"):
        page.route(passport,lambda route:route.fulfill(body=content,content_type="text/html; charset=utf-8"))
        page.set_content(f'<iframe src="{passport}"></iframe>')
        if "滑动验证" in content:
            try:
                quick_entry(browser,page)
            except ValueError:
                assert browser.blocked
                browser.blocked=False  # only the isolated test fixture
            else:
                raise AssertionError("challenge ignored")
        else:
            assert quick_entry(browser,page) is None
        page.unroute(passport)
    page.close()

    def landing(route):
        route.fulfill(body="""<script>
            location.hash='/login'
            window.entries=0
            window.onmessage=event=>{
                if(event.data==='entered'){
                    window.entries++
                    location.hash='/seller-item/publish'
                    document.querySelector('iframe').remove()
                    document.getElementById('form').hidden=false
                }
            }
            </script><iframe src="https://passport.goofish.com/mini_login.htm"></iframe>
            <div id="form" hidden>"""+HTML+"</div>",content_type="text/html; charset=utf-8")
    browser.ctx.route(passport,lambda route:route.fulfill(body=login,content_type="text/html; charset=utf-8"))
    browser.ctx.route("https://seller.goofish.com/**",landing)


def address_check(browser):
    from xianyubao.adapters.seller import select_location
    page=browser.ctx.new_page()
    page.set_content("""<button class="addressWrap--demo" id="locationField"
        onclick="document.querySelector('.ant-modal').hidden=false">请选择地址</button>
        <div class="ant-modal" hidden>宝贝所在地<input placeholder="搜索地点">
        <div class="auto-item">金华市</div><div class="auto-item">成都博物馆</div>
        <div class="auto-item" onclick="this.parentNode.hidden=true;locationField.innerText=this.innerText">金华市博物馆</div>
        </div>""")
    assert select_location(page,browser.action,dict(city="金华市"))=="金华市 · 金华市博物馆"
    page.close()


def axis_checks(ctx):
    from xianyubao.adapters.seller_axis import select_axis
    p=ctx.new_page()
    for body in (
        '''<input id="customName"><button onclick="window.axis=customName.value;more()">添加</button>''',
        '<button onclick="window.axis=\'棋盘规格\';more()">新增「棋盘规格」</button>',
        '''<button onclick="this.nextElementSibling.hidden=false">自定义</button>
           <div hidden><input id="customName">
           <button onclick="window.axis=customName.value;more()">确定</button></div>''',
    ):
        p.set_content(HTML+'<div class="ant-select-dropdown">'+body+'</div>')
        p.locator("#add").click()
        select_axis(p,"棋盘规格",lambda fn:fn())
        assert p.evaluate("window.axis")== "棋盘规格" and not p.evaluate("!!window.published")
    p.set_content(HTML.replace("window.axis=this.value","window.axis='错误'"))
    p.locator("#add").click()
    try:
        select_axis(p,"棋盘规格",lambda fn:fn())
    except ValueError as exc:
        assert "回读" in str(exc)
    else:
        raise AssertionError("wrong property accepted")
    p.close()


def grouped_check(ctx,root):
    from xianyubao.ui.review import SplitReview
    from xianyubao.domain.sale import split
    from xianyubao.domain.copy import pricing
    from xianyubao.domain.seller import plan
    from xianyubao.adapters.seller import fill,open_seller
    specs=["中号21厘米","大号25厘米","特大29厘米"]
    snap=dict(specs=specs,dimensions={s:[["棋盘规格",s]] for s in specs})
    rows=[dict(group="棋盘" if not i else "其他",spec=s,price=str(i+5),minimum="1",
               stock="18",shipping="1") for i,s in enumerate(specs)]
    review=SplitReview()
    review.load(dict(step=5,snapshot=snap,proposal=rows))
    review.tree.moved.emit([1,2],"棋盘")
    products=split(dict(snapshot=snap),review.values(),"店")["products"]
    assert list(products)==["棋盘"]
    path=root/"board.png"
    Image.new("RGB",(140,140),"orange").save(path)
    job=dict(products["棋盘"],step=10,parent="p",snapshot=snap,
             materials=[dict(spec=s,path=str(path)) for s in specs])
    job["draft"]="棋盘\n\n"+pricing(job)
    data=plan(job)
    assert data["axis"]=="棋盘规格" and len(data["photos"])==1
    assert [r["label"] for r in data["rows"]]==specs
    browser=Browser(root,sleep=lambda _:None)
    browser.ctx=ctx
    page=open_seller(browser)
    assert fill(browser,page,data)==3
    assert page.evaluate("window.axis")=="棋盘规格" and not page.evaluate("!!window.published")
    page.close()
    review.close()
    print("OK: regrouped three sizes, custom property, per-SKU prices and stock")


def check(root,pw):
    b=Browser(root,sleep=lambda _:None)
    chromium=pw.chromium.launch(executable_path=os.getenv("XIANYUBAO_CHROMIUM"))
    b.ctx=chromium.new_context(service_workers="block")
    b.ctx.route("**/*",lambda route:route.fulfill(body=HTML,content_type="text/html; charset=utf-8"))
    login_checks(b)
    axis_checks(b.ctx)
    address_check(b)
    jobs=Jobs(root)
    agent=Agent(jobs,b,None)
    gallery=root/"gallery"
    gallery.mkdir()
    source="https://detail.1688.com/offer/123.html"
    names=["黄色","绿色","红色"]
    snap=dict(title="样品",specs=names,offers={name:dict(stock="12",price="5") for name in names})
    parent=dict(id="p",url=source,step=0,source="123",snapshot=snap,title="样品",auto=True)
    jobs.add(parent)
    for i,subset in enumerate([names[:2],names[2:],names[:2]]):
        rows=[]
        assets=[]
        for name in subset:
            ix=names.index(name)
            file=gallery/(str(ix)*64+".png")
            if ix==1:
                file=file.with_suffix(".jpg")
                Image.new("RGB",(96,96),"green").save(file)
            else:
                Image.new("RGB",(100,100),["yellow","green","red"][ix]).save(file)
            assets.append(dict(spec=name,path=str(file)))
            rows.append(dict(spec=name,stock="12",sale=1290+ix*100))
        if i==2:
            assets[1]["path"]=str(gallery/("f"*64+".png"))
        from xianyubao.domain.copy import pricing
        child=dict(parent,id=f"p-{i}",step=10,parent="p",members=rows,materials=assets,
                   shop="样品店",variant="、".join(subset),sku="",terms="单件",
                   costs={"1":600},prices={"1":rows[0]["sale"]})
        child["draft"]="样品\n需求\n用途\n\n卖点\n\n"+pricing(child)+"\n\n留言"
        jobs.add(child)
    jobs.db.commit()
    app=QApplication.instance() or QApplication([])
    grouped_check(b.ctx,root)
    win=Desktop(load=False)
    from xianyubao.ui.photo_edit import PhotoEditor
    j=agent.find("p-0")
    editor=PhotoEditor(win,j)
    editor.chosen.setCurrentRow(1)
    editor.cover()
    editor.chosen.setCurrentRow(1)
    editor.remove()
    editor.save()
    assert len(editor.selection)==1 and editor.selection[0]["path"].endswith("1.jpg")
    agent.run("p-0",dict(action="save_photos",rev=j["rev"],selection=editor.selection))
    assert len(agent.find("p-0")["materials"])==2
    win.tasks.rebuild(jobs.all(),"p-0")
    win.show_page(1)
    win.tasks.progress.buttons[4].click()
    panel=win.tasks.progress.seller
    assert panel.table.rowCount()==2 and panel.axis.currentText()=="颜色"
    panel.axis.setEditText("自定义款式")
    panel.start(False)
    assert "最多 4" in panel.note.text()
    panel.axis.setEditText("图案样式")
    panel.load(agent.find("p-2"),jobs.all())
    assert not panel.axis.isEnabled() and panel.axis.currentText()=="无规格"
    assert "¥12.9" in panel.note.text() and "整条" in panel.stock_label.text()
    panel.load(agent.find("p-0"),jobs.all())
    assert panel.axis.currentText()=="图案样式"
    requests=[]
    win.tasks.send=requests.append
    from PySide6.QtWidgets import QMessageBox
    with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
        panel.all.click()
    req,=requests
    assert len(req["versions"])==3 and req["stock"]==8
    assert req["singles"]=={"p-2":"12.9"}
    with patch.object(b,"open",wraps=b.open) as opened:
        prepare_forms(agent,req)
        assert [c.args[0] for c in opened.call_args_list]==[URL,URL,URL]
    assert all(agent.find(k)["seller"]["status"]=="已填写" for k in req["versions"])
    for k in req["versions"]:
        p=b.pages["seller:"+k]
        assert p.url==URL and not p.evaluate("!!window.published")
        assert p.evaluate("window.entries")==1
        for field in p.locator("input[type=file]").all():
            assert field.evaluate("""async el => {
                for (const file of el.files) {
                    const img=await createImageBitmap(file)
                    if (file.type!=='image/jpeg' || img.width!==96 || img.height!==96) return false
                }
                return true
            }""")
    bare=b.pages["seller:p-2"]
    assert bare.locator("#spec").is_hidden() and not bare.locator("tr").count()
    assert bare.locator("#single input").first.input_value()=="12.9"
    assert bare.locator("#single input").last.input_value()=="8"
    assert "绿色" in bare.locator("#copy").inner_text()
    assert agent.find("p-2")["seller"]["missing"]
    p=b.pages["seller:p-0"]
    assert p.evaluate("window.axis")=="图案样式"
    assert p.locator('input[type=file]').first.evaluate(
        'el=>el.files.length===1 && el.files[0].name.startsWith("1")')
    assert b.pages["seller:p-1"].locator('input[type=file]').first.evaluate('el=>el.files.length')==1
    assert p.locator('tr input[placeholder="0"]').evaluate_all("els=>els.map(e=>e.value)")==["8","8"]
    assert p.locator("tr").first.locator("input").first.input_value()=="13.9"
    assert p.locator('#values input[type=file]').evaluate_all(
        'els=>els.map(e=>e.files[0].name[0])')==["0","1"]
    try:
        prepare_forms(agent,req)
    except ValueError:
        pass
    else:
        raise AssertionError("stale fill accepted")
    from xianyubao.adapters.seller import repair_description
    page=b.pages["seller:p-0"]
    editor=page.locator("[contenteditable]")
    editor.fill("")
    repair_description(b,agent.find("p-0"))
    assert "卖点" in editor.inner_text()
    editor.fill("这是已手动修改的文案")
    try:
        repair_description(b,agent.find("p-0"))
    except ValueError:
        assert editor.inner_text()=="这是已手动修改的文案"
    else:
        raise AssertionError("manual edits overwritten")
    editor.fill("")
    repair_description(b,agent.find("p-0"))
    # Test manual result confirmation with a local listing page. Never submit.
    key="p-0"
    win.tasks.rebuild(jobs.all(),key)
    assert win.tasks.progress.buttons[5].isEnabled()
    panel.verify.click()
    agent.run(key,requests.pop())
    job=agent.find(key)
    assert job["step"]==17
    win.tasks.rebuild(jobs.all(),key)
    assert not win.tasks.account.isHidden()
    link="https://www.goofish.com/item?id=456"
    from html import escape
    def detail(r):
        r.fulfill(content_type="text/html; charset=utf-8",
                  body="<div>测试卖家</div><pre>"+escape(job["draft"])+"</pre>")
    b.ctx.route(link,detail)
    win.tasks.account.setText("测试卖家")
    win.tasks.editor.setPlainText(link)
    win.tasks.ok.click()
    agent.run(key,requests.pop())
    final=agent.find(key)
    assert final["step"]==19 and final["listing"]==link and jobs.is_bound("456"),final.get("error")
    assert not p.evaluate("!!window.published")
    print("OK: confirmed seller detail and saved mapping")
    from xianyubao.workflow.reconcile import reconcile
    pending=agent.find("p-1")
    head="".join(pending["draft"].split())[:13]
    row=f'<table><tr data-row-key="789"><td>{head}<br>商品ID<br>789</td><td>2099-01-01 01:02:03</td><td>下架</td></tr></table>'
    b.ctx.route("**/*site=COMMONPRO*",lambda r:r.fulfill(body=row,content_type="text/html; charset=utf-8"))
    b.ctx.route("https://www.goofish.com/item?id=789",lambda r:r.fulfill(
        body="<pre>"+escape(pending["draft"])+"</pre>",content_type="text/html; charset=utf-8"))
    b.pages["seller:p-1"].close()
    assert reconcile(agent)==["p-1"]
    assert agent.find("p-1")["step"]==19 and jobs.is_bound("789")
    assert not reconcile(agent)
    print("OK: automatic mapping, no repeated binding")
    win.close()
    jobs.db.close()
    chromium.close()
    print("OK: three forms including missing SKU image, reverse order, SKU photos, single, duplicate protection, zero submits")


if __name__=="__main__":
    with TemporaryDirectory(ignore_cleanup_errors=True) as d,sync_playwright() as pw:
        check(Path(d),pw)
