from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock,patch
from xianyubao.adapters.jobs import Jobs
from xianyubao.workflow.agent import Agent


class Automatic(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Jobs(Path(tmp.name))
        self.addCleanup(self.db.db.close)
        self.db.add(dict(step=2,id="p",url="source",source="123"))
        self.db.db.commit()
        self.b=Mock(pages={},owner=None,blocked=False)
        self.b.open.side_effect=lambda url:self.b.pages.setdefault(url,Mock())
        self.b.ctx.pages=[]
        m=Mock(cfg={"model":"demo"})
        m.ask.side_effect=[dict(name="印泥",items=[dict(id=i,group=g) for i,g in enumerate(["青花","青花","粉青"])]),None,None]
        self.agent=Agent(self.db,self.b,m)
        self.snap=dict(title="印泥",specs=["蓝大","蓝小","粉小"],photos=["img"],evidence=[])
        for name,value in dict(collect=self.snap,prepare=["image"],form=Mock(),approve={"account":"甲","approved_at":__import__("time").time()},
                               candidates=[],submit=None).items():
            ctx=patch("xianyubao.workflow.agent."+name,return_value=value)
            setattr(self,name,ctx.start())
            self.addCleanup(ctx.stop)

    def test_regroup(self):
        self.agent.run("p")
        parent=self.agent.find("p")
        rows=[dict(r,group="手工分组",shipping="2") for r in parent["proposal"]]
        rows.append(dict(spec="新增",group="手工分组"))
        self.agent.run("p",dict(rev=parent["rev"],action="regroup",rows=rows,shop="店"))
        updated=self.agent.find("p")
        self.assertEqual(updated["step"],5)
        self.assertEqual(updated["proposal"][0]["shipping"],"2")
        self.assertNotEqual(updated["proposal"][0]["group"],"手工分组")
        self.assertEqual(updated["proposal"][-1],rows[-1])
        self.assertEqual(len(self.db.all()),1)

    def test_two_gates(self):
        a=self.agent
        a.run("p")
        parent=a.find("p")
        self.assertEqual(parent["step"],5)
        rows=[dict(r,minimum="1",stock="5",price="6",shipping="2") for r in parent["proposal"]]
        a.run("p",dict(rev=parent["rev"],rows=rows,shop="店",action="split"))
        first=a.find("p-0")
        self.assertEqual(first["step"],13,first.get("error"))
        self.assertEqual(len(first["members"]),2)
        self.assertEqual(a.find("p-1")["step"],12)
        self.form.return_value.get_by_role.return_value.count.return_value=1
        self.submit.assert_not_called()
        request=dict(rev=first["rev"],action="publish",account="甲",confirm=True)
        a.run("p-0",request)
        self.assertEqual(a.find("p-0")["step"],17,a.find("p-0").get("error"))
        with self.assertRaises(ValueError):
            a.run("p-0",request)
        self.submit.assert_called_once()

    def test_restart_without_ticket(self):
        self.db.db.execute("UPDATE jobs SET data=?",('{"id":"p","step":15,"attempt":"old"}',))
        self.db.db.commit()
        self.agent.run("p")
        self.submit.assert_not_called()
        self.assertEqual(self.agent.find("p")["step"],17)
