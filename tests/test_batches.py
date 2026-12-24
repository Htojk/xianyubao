from unittest import TestCase
from unittest.mock import Mock
from xianyubao.domain.classify import classify, groups


class Batches(TestCase):
    def test_strategies_and_exclusions(self):
        model=Mock(cfg={"model":"test"})
        specs=[f"造型{i}" for i in range(18)]
        snap=dict(title="玩具",specs=specs)
        for mode in ("independent","unclear","category"):
            model.ask.return_value=dict(name="玩具",mode=mode,
                items=[dict(id=i,group="" if i==3 else "同系") for i in range(18)])
            result=classify(snap,model)
            output=groups(result["proposal"],specs)
            self.assertEqual([len(v) for v in output.values()],[17] if mode=="category" else [8,8,1])
            self.assertEqual([r["spec"] for group in output.values() for r in group],
                             [s for i,s in enumerate(specs) if i!=3])

    def test_distinct_shapes_and_sets(self):
        specs=[f"造型{i}锁4.5cm" for i in range(17)]
        snap=dict(title="益智锁",specs=specs,offers={s:dict(price="5") for s in specs})
        data=classify(snap)
        self.assertEqual([len(v) for v in groups(data["proposal"],specs).values()],[8,8,1])
        model=Mock(cfg={"model":"test"})
        specs.extend(["竹盒六件套难度一","竹盒六件套难度二","配件"])
        model.ask.return_value=dict(name="玩具",mode="independent",
            items=[dict(id=i,group="" if s=="配件" else s) for i,s in enumerate(specs)])
        output=groups(classify(snap,model)["proposal"],specs)
        self.assertEqual([len(v) for v in output.values()],[8,8,1,2])
        self.assertEqual(len(output["竹盒六件套"]),2)
        self.assertEqual(set(model.ask.call_args.args[1]),{"title","specs","equal_price_ids","rule_hints"})
