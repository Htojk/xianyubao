from copy import deepcopy
from unittest import TestCase

from xianyubao.domain.copy import pricing
from xianyubao.domain.seller import plan, options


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

    def test_default_stock(self):
        self.assertEqual([r["stock"] for r in plan(self.j)["rows"]],["8","8"])
        self.j["members"][0]["stock"]="7"
        with self.assertRaises(ValueError):
            plan(self.j)
        self.assertEqual(plan(self.j,stock=7)["rows"][0]["stock"],"7")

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

    def test_custom_axis_only_limits_name(self):
        names=["中号21厘米","特大号29厘米"]
        dims=self.j["snapshot"]["dimensions"]={s:[["棋盘规格",n]]
            for s,n in zip(self.j["snapshot"]["specs"],names)}
        self.assertEqual(options(self.j),("棋盘规格",names))
        data=plan(self.j," 棋盘尺寸 ")
        self.assertEqual(data["axis"],"棋盘尺寸")
        self.assertEqual([row["label"] for row in data["rows"]],names)
        with self.assertRaisesRegex(ValueError,"最多 4"):
            plan(self.j,"折叠棋盘尺寸")
        for row in dims.values():
            row[0][0]="折叠棋盘尺寸"
        self.assertEqual(options(self.j),("款式",names))

    def test_missing_spec_uses_one_listing(self):
        self.j["materials"].pop()
        self.j["materials"].append(dict(spec="",path="poster"))
        self.j["members"].reverse()
        self.j["draft"]="商品\n需求\n用途\n\n卖点\n\n"+pricing(self.j)+"\n\n留言"
        data=plan(self.j,axis="颜色")
        self.assertEqual(data["axis"],"")
        self.assertEqual(data["photos"],["1","poster"])
        self.assertEqual(len(data["rows"]),1)
        self.assertEqual(data["rows"][0]["price"],"13.9")
        self.assertEqual(data["rows"][0]["stock"],"8")
        self.assertEqual(data["body"],self.j["draft"])
        self.assertEqual(len(self.j["members"]),2)
        self.j["materials"][0].pop("path")
        self.assertEqual(plan(self.j)["photos"],["poster"])
        self.j["materials"].pop()
        with self.assertRaisesRegex(ValueError,"主图"):
            plan(self.j)

    def test_single_missing_photo_uses_cached_promo_only(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from xianyubao.adapters.photos import cached_job
        from xianyubao.adapters.seller import validate_files
        self.j["members"].pop()
        self.j["materials"]=[dict(spec="黄色 / 25g")]
        self.j["draft"]="商品\n需求\n用途\n\n卖点\n\n"+pricing(self.j)+"\n\n留言"
        other=self.j["snapshot"]["spec_images"]["绿色 / 25g"]
        promo="https://img.example/promo.png"
        self.j["snapshot"].update(gallery=[other,promo],gallery_cache={other:"a"*64,promo:"b"*64})
        with TemporaryDirectory() as folder:
            root=Path(folder)
            (root/"gallery").mkdir()
            for key in ("a","b"):
                (root/"gallery"/(key*64+".png")).touch()
            with self.assertRaisesRegex(ValueError,"主图"):
                plan(cached_job(self.j,root))
            for field in ("spec_images","offers"):
                self.j["snapshot"][field].pop("绿色 / 25g")
            self.j["snapshot"]["specs"].pop()
            self.j["snapshot"]["gallery"]=[promo]
            data=plan(cached_job(self.j,root))
            validate_files(data,root)
            self.assertEqual(data["photos"],[str(root/"gallery"/("b"*64+".png"))])
            self.assertTrue(data["missing"])
            self.assertEqual(len(self.j["materials"]),1)

    def test_guards(self):
        for change in ("duplicate","stock","price","url","draft"):
            j=deepcopy(self.j)
            if change=="duplicate":
                j["materials"].append(j["materials"][0])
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
