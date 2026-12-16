"""Lock and replay a bounded integer-clock ambiguity experiment."""
from argparse import ArgumentParser
from pathlib import Path
import sys
from . import __version__,core as c


def main(argv=None):
    p=ArgumentParser(description=__doc__)
    p.add_argument("--version",action="version",version=__version__)
    sub=p.add_subparsers(dest="action",required=True)
    for command,n in (("truth","f"),("probe","U")):
        a=sub.add_parser(command)
        a.add_argument(n,type=int)
        a.add_argument("rates",nargs="+",type=int)
    for name,args in (("lock",("plan","destination")),("search",("bundle","split","destination")),
                      ("verify",("bundle",)),("replay",("bundle","destination"))):
        a=sub.add_parser(name)
        for field in args:
            a.add_argument(field,type=str if field=="split" else Path)
        if name=="search":
            a.add_argument("--development",type=Path)
    a=p.parse_args(argv)
    try:
        if a.action=="truth":
            out=c.truth(a.f,a.rates)
        elif a.action=="probe":
            out=c.probe(a.U,a.rates)
        elif a.action=="lock":
            files,r=c.payload(c.raw(a.plan),"lock")
            out={**r,"receipt_sha256":c.save(a.destination,files,r)}
        else:
            files,r,digest=c.checked(a.bundle)
            if a.action=="verify":
                out={**r,"verified":True,"receipt_sha256":digest}
            elif a.action=="replay":
                out={**r,"receipt_sha256":c.save(a.destination,files,r)}
            else:
                c.need(r["kind"]=="lock" and a.split in ("dev","holdout"),"select a locked plan and valid split")
                c.need((a.split=="holdout")==(a.development is not None),
                       "holdout alone requires the checked development directory")
                prior=None
                if a.development is not None:
                    d,previous,_=c.checked(a.development)
                    c.need(previous["kind"]=="dev" and files["plan.json"]==d["plan.json"],
                           "development evidence belongs to another experiment")
                    prior=d["result.json"]
                result,receipt=c.payload(files["plan.json"],a.split,prior)
                out={**c.dec(result["result.json"]),"receipt_sha256":c.save(a.destination,result,receipt)}
    except c.Blocked as e:
        print(str(e),file=sys.stderr)
        return 2
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        print("Local experiment operation did not complete.",file=sys.stderr)
        return 2
    sys.stdout.buffer.write(c.enc(out))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
