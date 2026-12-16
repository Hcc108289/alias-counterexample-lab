"""Actually install, lock, test and replay the bounded experiment."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]


class InstalledResearch(unittest.TestCase):
    def test_counterexample_and_checked_replay(self):
        with TemporaryDirectory(prefix="synthetic rates 中文 ") as t:
            p=Path(t)
            def run(*args,rc=0):
                a=subprocess.run([sys.executable,"-B",*map(str,args)],cwd=p,
                                 capture_output=True,check=False,timeout=35)
                self.assertEqual(a.returncode,rc,a.stderr.decode(errors="replace"))
                return a.stdout
            setup=ROOT/"tools/portable.py"
            a=p/"build.pyz"; b=p/"repeat.pyz"; d=p/"actual app"
            sha=run(setup,"build",ROOT,a).decode().strip()
            self.assertEqual(run(setup,"build",ROOT,b).decode().strip(),sha)
            self.assertEqual(a.read_bytes(),b.read_bytes())
            run(setup,"install",a,"0"*64,d,rc=2)
            self.assertFalse(d.exists())
            run(setup,"install",a,sha,d)
            run(setup,"install",a,sha,d,rc=2)
            app=d/"Eureka.pyz"
            def call(*args,rc=0):
                o=run(app,*args,rc=rc)
                return json.loads(o) if rc==0 and o.strip() else None
            self.assertEqual(call("truth",1,5,7)["signature"],call("truth",6,5,7)["signature"])
            first=call("probe",24,5,7)["first_collision"]
            self.assertEqual((first["lower"],first["upper"]),(1,6))
            plan=p/"prespec.json"
            plan.write_text(json.dumps({"schema":"eureka.plan.v1","seed":31,"cases":[
               {"id":"counter","split":"dev","rates":[2,3,4,5,6,7],"choose":2,"rate_budget":12,"U":24,"max_work":1000},
               {"id":"tie","split":"holdout","rates":[2,3],"choose":2,"rate_budget":5,"U":10,"max_work":1000}
            ]}),encoding="utf-8")
            lock=p/"frozen inputs"; dev=p/"development"; hold=p/"explicit holdout"; cp=p/"replay"
            call("lock",plan,lock)
            call("search",lock,"holdout",hold,rc=2)
            self.assertFalse(hold.exists())
            row=call("search",lock,"dev",dev)["cases"][0]
            self.assertEqual(row["max_lcm"]["rates"],[5,7])
            self.assertEqual(row["max_prefix"]["rates"],[4,7])
            self.assertEqual((row["max_lcm"]["collision_pairs"],row["max_prefix"]["collision_pairs"]),(18,18))
            call("search",lock,"holdout",hold,"--development",dev)
            call("verify",hold)
            call("replay",hold,cp)
            self.assertEqual({f.name:f.read_bytes() for f in hold.iterdir()},{f.name:f.read_bytes() for f in cp.iterdir()})
            keep=d/"keep.txt"
            keep.write_bytes(b"untouched")
            run(setup,"uninstall",d,sha,rc=2)
            self.assertEqual(keep.read_bytes(),b"untouched")
            keep.unlink()
            run(setup,"uninstall",d,sha)
            self.assertTrue(hold.is_dir() and cp.is_dir())
