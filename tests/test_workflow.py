"""Finite fictional research workflow tests; not a novelty result."""
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]


class EurekaTest(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory(prefix="Eureka finite fixtures ")
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/"clock-plan.json"
        self.dev={"id":"bounded-dev","split":"dev","rates":[2,3,4,5,6,7],"choose":2,
                  "rate_budget":12,"U":24,"max_work":1000}
        self.hold={"id":"bounded-no-win","split":"holdout","rates":[2,3],"choose":2,
                   "rate_budget":5,"U":8,"max_work":100}

    def plan(self,*cases,seed=7):
        raw=json.dumps({"schema":"eureka.plan.v1","seed":seed,"cases":cases}).encode()+b"\r\n"
        self.path.write_bytes(raw)
        return raw

    def call(self,*args,rc=0):
        p=subprocess.run([sys.executable,"-B","-S","-m","eureka_sampling",*map(str,args)],
                         cwd=ROOT,capture_output=True)
        self.assertEqual(p.returncode,rc,(args,p.stdout,p.stderr))
        if rc==0:
            return json.loads(p.stdout)
        self.assertEqual(p.stdout,b"")

    def test_exact_finite_signature_and_bound(self):
        self.assertEqual(self.call("truth",1,5,7)["signature"],self.call("truth",6,5,7)["signature"])
        for rates in ((2,3),(4,7),(5,7),(2,4,7)):
            proc=self.call("probe",24,*rates)
            pairs=[(x,y) for y in range(25) for x in range(y) if
                   all((x-y)%r==0 or (x+y)%r==0 for r in rates)]
            self.assertEqual(proc["collision_pairs"],len(pairs))
            if pairs:
                x,y=pairs[0]
                self.assertEqual((proc["first_collision"]["lower"],proc["first_collision"]["upper"]),(x,y))
                self.assertEqual(proc["unique_prefix_max"],y-1)
            else:
                self.assertIsNone(proc["first_collision"])
        self.call("probe",24,2,2,rc=2)

    def test_locked_positive_and_no_win_with_exact_replay(self):
        b=self.plan(self.dev,self.hold)
        lock=self.root/"frozen plan"
        self.call("lock",self.path,lock)
        self.assertEqual((lock/"plan.json").read_bytes(),b)
        dev=self.root/"development output"
        self.call("search",lock,"holdout",self.root/"unproven",rc=2)
        trial=self.call("search",lock,"dev",dev)["cases"][0]
        self.assertEqual(trial["max_lcm"]["rates"],[5,7])
        self.assertEqual(trial["max_prefix"]["rates"],[4,7])
        self.assertEqual((trial["max_lcm"]["unique_prefix_max"],trial["max_prefix"]["unique_prefix_max"]),(5,8))
        self.assertEqual((trial["legal_count"],trial["shared_signature_cells"]),(14,700))
        self.assertEqual(trial["prefix_gain_vs_best_lcm_tie"],3)
        self.assertEqual(trial["comparison"],"STRICT_PREFIX_GAIN_ON_BOUNDED_CASE")
        held=self.root/"original holdout"
        later=self.call("search",lock,"holdout",held,"--development",dev)["cases"][0]
        self.assertEqual(later["comparison"],"NO_STRICT_PREFIX_GAIN")
        self.assertTrue(self.call("verify",held)["verified"])
        restored=self.root/"reproduced"
        self.call("replay",held,restored)
        self.assertEqual({p.name:p.read_bytes() for p in held.iterdir()},
                         {p.name:p.read_bytes() for p in restored.iterdir()})
        self.call("replay",held,restored,rc=2)
        (restored/"result.json").write_bytes(b"file changed")
        self.call("verify",restored,rc=2)
        self.assertTrue(self.call("verify",held)["verified"])
        self.plan(self.dev,self.hold,seed=12)
        other=self.root/"another study"
        self.call("lock",self.path,other)
        self.call("search",other,"holdout",self.root/"cross-scoped","--development",dev,rc=2)

    def test_equal_rate_sum_and_exhaustively_empty_case(self):
        stronger={**self.dev,"id":"equal-rate-sum","rate_budget":11}
        empty={**self.dev,"id":"empty-domain","rate_budget":1}
        self.plan(stronger,empty,self.hold)
        lock=self.root/"mixed lock"
        self.call("lock",self.path,lock)
        dev=self.root/"mixed study"
        a,b=self.call("search",lock,"dev",dev)["cases"]
        self.assertEqual((a["max_lcm"]["rates"],a["max_prefix"]["rates"]),([5,6],[4,7]))
        self.assertEqual(sum(a["max_lcm"]["rates"]),sum(a["max_prefix"]["rates"]))
        self.assertEqual((a["max_lcm"]["unique_prefix_max"],a["max_prefix"]["unique_prefix_max"]),(7,8))
        self.assertEqual((b["status"],b["complete"],b["examined_count"],b["shared_signature_cells"]),
                         ("NO_LEGAL_CANDIDATE",True,0,0))
        self.assertEqual(b["comparison"],"NO_COMPARISON")
        self.assertIsNone(b["max_prefix"])
        self.assertEqual(self.call("verify",dev)["status"],"COMPLETE")

    def test_underfunding_and_no_hidden_development_promotion(self):
        self.plan({**self.dev,"max_work":105},self.hold)
        lock=self.root/"budget lock"
        self.call("lock",self.path,lock)
        out=self.root/"limited study"
        item=self.call("search",lock,"dev",out)["cases"][0]
        self.assertEqual((item["status"],item["examined_count"],item["shared_signature_cells"]),
                         ("BUDGET_LIMITED",2,100))
        self.assertEqual(item["comparison"],"PARTIAL_NO_OPTIMUM_CLAIM")
        legal=[r for r in combinations(self.dev["rates"],2) if sum(r)<=12]
        ranked=sorted(legal,key=lambda r:(sha256(("7:bounded-dev:"+",".join(map(str,r))).encode()).hexdigest(),r))
        expected=sha256((json.dumps(ranked[:2],separators=(",",":"))+"\n").encode()).hexdigest()
        self.assertEqual(item["common_rates_examined_sha256"],expected)
        self.call("search",lock,"holdout",self.root/"withheld","--development",out,rc=2)
        self.assertFalse((self.root/"withheld").exists())
        self.plan(self.dev,{**self.dev,"id":"fake hold","split":"holdout"})
        self.call("lock",self.path,self.root/"overlap",rc=2)


if __name__=="__main__":
    unittest.main()
