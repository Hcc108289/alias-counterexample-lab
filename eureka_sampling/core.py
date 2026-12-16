"""An exact finite, reproducible two-arm comparison with shared work limits."""
from hashlib import sha256
from itertools import combinations
import json
from math import comb,lcm
import re
import stat

PLAN="eureka.plan.v1"
CAP=64*1024
OUTPUT=4*1024*1024
ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


class Blocked(ValueError):
    pass


def need(ok,reason):
    if not ok:
        raise Blocked(reason)


def h(x):
    return sha256(x).hexdigest()


def enc(d):
    return (json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def dec(data):
    def pairs(items):
        d=dict(items)
        need(len(d)==len(items),"duplicate JSON key")
        return d
    def reject(_):
        raise Blocked("invalid numeric input")
    return json.loads(data.decode("utf-8-sig"),object_pairs_hook=pairs,parse_constant=reject)


def raw(path,cap=CAP):
    m=path.lstat()
    need(stat.S_ISREG(m.st_mode) and not getattr(m,"st_file_attributes",0)&0x400 and m.st_size<=cap,
         "unsafe input file or size")
    with path.open("rb") as f:
        b=f.read(cap+1)
    need(len(b)==m.st_size,"input size changed")
    return b


def num(n,lo,hi):
    need(type(n) is int and lo<=n<=hi,"invalid integer bound")
    return n


def clocks(rates,canonical=True):
    need(isinstance(rates,(tuple,list)) and 2<=len(rates)<=16,"invalid list of rates")
    for r in rates:
        num(r,2,128)
    need(len(set(rates))==len(rates),"duplicate rate")
    ordered=sorted(rates)
    need(not canonical or list(rates)==ordered,"plan rates must be sorted")
    return ordered


def plan(b):
    d=dec(b)
    need(isinstance(d,dict) and set(d)=={"schema","seed","cases"} and d["schema"]==PLAN,"invalid plan schema")
    num(d["seed"],0,2**32-1)
    cases=d["cases"]
    need(isinstance(cases,list) and 2<=len(cases)<=16,"invalid case count")
    ids=set()
    domain={"dev":set(),"holdout":set()}
    cap=0
    for c in cases:
        need(isinstance(c,dict) and set(c)=={"id","split","rates","choose","rate_budget","U","max_work"},
             "invalid case fields")
        i=c["id"]
        need(isinstance(i,str) and ID.fullmatch(i) and i not in ids,"invalid or duplicate case id")
        ids.add(i)
        need(c["split"] in domain,"invalid split")
        r=clocks(c["rates"])
        k=num(c["choose"],2,min(6,len(r)))
        budget=num(c["rate_budget"],1,768)
        max_f=num(c["U"],0,512)
        cap+=num(c["max_work"],0,2_000_000)
        need(comb(len(r),k)<=4096,"combination cap")
        domain[c["split"]].add((tuple(r),k,budget,max_f))
    need(all(domain.values()) and not domain["dev"]&domain["holdout"] and cap<=8_000_000,
         "mixed or missing prelocked split, or combined cap exceeded")
    return d


def signature(f,rates):
    return tuple(min(q,r-q) for r in rates for q in (f%r,))


def truth(f,rates):
    num(f,0,512)
    r=clocks(rates,False)
    return {"schema":"eureka.signature.v1","frequency":f,"rates":r,"signature":signature(f,r)}


def metrics(U,rates):
    earliest={}
    counts={}
    first=None
    pairs=0
    for f in range(U+1):
        s=signature(f,rates)
        n=counts.get(s,0)
        pairs+=n
        if n and first is None:
            first={"lower":earliest[s],"upper":f,"signature":s}
        earliest.setdefault(s,f)
        counts[s]=n+1
    return {"rates":rates,"lcm":lcm(*rates),"unique_prefix_max":U if first is None else first["upper"]-1,
            "collision_pairs":pairs,"first_collision":first,"tested_upper":U}


def probe(U,rates):
    num(U,0,512)
    return {"schema":"eureka.probe.v1",**metrics(U,clocks(rates,False))}


def objective(row):
    return -row["unique_prefix_max"],row["collision_pairs"],row["rates"]


def search_case(c,seed):
    k=c["choose"]
    legal=[r for r in combinations(c["rates"],k) if sum(r)<=c["rate_budget"]]
    def priority(r):
        text=f"{seed}:{c['id']}:"+",".join(map(str,r))
        return h(text.encode("ascii")),r
    legal.sort(key=priority)
    per=(c["U"]+1)*k
    target=legal[:c["max_work"]//per]
    examined=[metrics(c["U"],r) for r in target]
    complete=len(examined)==len(legal)
    output={"id":c["id"],"split":c["split"],"status":"NO_LEGAL_CANDIDATE" if not legal else
            "COMPLETE" if complete else "BUDGET_LIMITED",
            "complete":complete,"legal_count":len(legal),"examined_count":len(examined),
            "work_limit":c["max_work"],"shared_signature_cells":len(examined)*per,
            "common_rates_examined_sha256":h(enc(target))}
    if not examined:
        return {**output,"max_lcm":None,"best_lcm_tied_option":None,"max_prefix":None,
                "comparison":"NO_COMPARISON"}
    l=max(r["lcm"] for r in examined)
    tied=[r for r in examined if r["lcm"]==l]
    baseline=min(tied,key=lambda r:r["rates"])
    winner=min(examined,key=objective)
    tied_best=min(tied,key=objective)
    strict=winner["unique_prefix_max"]>baseline["unique_prefix_max"]
    return {**output,"max_lcm":baseline,"max_prefix":winner,"best_lcm_tied_option":tied_best,
            "prefix_gain_vs_lex_lcm":winner["unique_prefix_max"]-baseline["unique_prefix_max"],
            "prefix_gain_vs_best_lcm_tie":winner["unique_prefix_max"]-tied_best["unique_prefix_max"],
            "comparison":"PARTIAL_NO_OPTIMUM_CLAIM" if not complete else
            "STRICT_PREFIX_GAIN_ON_BOUNDED_CASE" if strict else "NO_STRICT_PREFIX_GAIN"}


def result(b,split):
    d=plan(b)
    need(split in ("dev","holdout"),"invalid split")
    items=[search_case(c,d["seed"]) for c in d["cases"] if c["split"]==split]
    return {"schema":"eureka.comparison.v1","plan_sha256":h(b),"split":split,
            "status":"COMPLETE" if all(c["complete"] for c in items) else "PARTIAL",
            "scope":"FINITE_SYNTHETIC_PROBE_NOT_NEW_DISCOVERY",
            "work_accounting":"shared signature cells, not equivalent end-to-end costs",
            "cases":items}


def payload(b,kind,dev=None):
    plan(b)
    files={"plan.json":b}
    r={"schema":"eureka.receipt.v1","kind":kind,"plan_sha256":h(b)}
    if kind=="lock":
        need(dev is None,"unexpected development stage")
        r["status"]="PLAN_LOCKED"
    elif kind in ("dev","holdout"):
        if kind=="holdout":
            expected=result(b,"dev")
            need(expected["status"]=="COMPLETE" and enc(expected)==dev,
                 "holdout requires independently reproducible complete development output")
            files["development.json"]=dev
            r["development_sha256"]=h(dev)
        else:
            need(dev is None,"unexpected earlier stage")
        out=result(b,kind)
        files["result.json"]=enc(out)
        r.update(status=out["status"],result_sha256=h(files["result.json"]))
    else:
        raise Blocked("unknown receipt stage")
    return files,r


def put(path,b):
    with path.open("xb") as f:
        f.write(b)


def save(folder,files,r):
    data=enc(r)
    folder.mkdir(mode=0o700)
    for name,b in files.items():
        put(folder/name,b)
    put(folder/"receipt.json",data)
    digest=h(data)
    put(folder/"SEALED.sha256",(digest+"\n").encode())
    return digest


def checked(folder):
    b=raw(folder/"plan.json")
    saved=raw(folder/"receipt.json")
    r=dec(saved)
    prior=folder/"development.json"
    dev=raw(prior,OUTPUT) if prior.exists() or prior.is_symlink() else None
    files,expected=payload(b,r["kind"],dev)
    digest=h(enc(expected))
    need(saved==enc(expected) and raw(folder/"SEALED.sha256",65)==(digest+"\n").encode(),
         "receipt seal does not match replay")
    for name,data in files.items():
        need(raw(folder/name,OUTPUT)==data,"sealed file differs from replay")
    return files,expected,digest
