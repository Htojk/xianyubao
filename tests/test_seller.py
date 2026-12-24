from copy import deepcopy
from unittest import TestCase

from xianyubao.domain.copy import pricing
from xianyubao.domain.seller import plan, recheck, options


class Seller(TestCase):
    def setUp(self):
        specs=["黄色 / 25g","绿色 / 25g"]
        snap=dict(title="商品",shop="厂家",specs=specs,
                  offers={s:dict(price="4.5",stock="10",minimum="1") for s in specs},
                  spec_images={s:f"https://img.example/{i}.png" for i,s in enumerate(specs)})
        self.j=dict(step=10,parent="p",title="商品",snapshot=snap,
                    members=[dict(spec=s,sale=1390+i*100,stock="10") for i,s in enumerate(specs)],
                    materials=[dict(spec=s,path=str(i),url=snap["spec_images"][s])
                               for i,s in reversed(list(enumerate(specs)))])
        self.j["draft"]="商品\n需求\n用途\n\n卖点\n\n"+pricing(self.j)+"\n\n留言"

    def test_mapping(self):
        data=plan(self.j,stock=2)
        self.assertEqual(data["axis"],"颜色")
        self.assertEqual([(r["label"],r["image"],r["price"],r["stock"]) for r in data["rows"]],
                         [("黄色","0","13.9","2"),("绿色","1","14.9","2")])
        self.assertEqual(data["photos"],["0","1"])

    def test_dimensions(self):
        self.j["snapshot"]["dimensions"]={s:[["型号","同款"],["容量",v]]
                    for s,v in zip(self.j["snapshot"]["specs"],["100ml","200ml"])}
        self.assertEqual(options(self.j),("容量",["100ml","200ml"]))
        self.j["snapshot"]["dimensions"]["绿色 / 25g"][0][1]="升级款"
        self.assertEqual(len(set(options(self.j)[1])),2)

    def test_guards(self):
        for change in ("image","stock","price","url","draft"):
            j=deepcopy(self.j)
            if change=="image":
                j["materials"].pop()
            elif change=="stock":
                j["members"][0]["stock"]="0"
            elif change=="price":
                j["members"][0]["sale"]=None
            elif change=="url":
                j["materials"][0]["url"]=j["materials"][1]["url"]
            else:
                j["draft"]=j["draft"].replace("13.9","0.9")
            with self.subTest(change=change), self.assertRaises(ValueError):
                plan(j)

    def test_source_change(self):
        snap=self.j["snapshot"]
        recheck(self.j,snap,1)
        for key,value in (("price","5"),("stock","0"),("minimum","2")):
            latest=deepcopy(snap)
            latest["offers"]["黄色 / 25g"][key]=value
            with self.assertRaises(ValueError):
                recheck(self.j,latest,1)
