import argparse
import json
from .core import connect,ingest,report

def main():
    p=argparse.ArgumentParser(); p.add_argument('--db',default='releases.sqlite'); sub=p.add_subparsers(dest='cmd',required=True)
    i=sub.add_parser('ingest'); i.add_argument('csv'); i.add_argument('release'); i.add_argument('source'); i.add_argument('--kind',choices=['fixture','official'],required=True)
    r=sub.add_parser('report'); r.add_argument('before'); r.add_argument('after'); r.add_argument('output')
    a=p.parse_args(); db=connect(a.db)
    try:
        if a.cmd=='ingest': print('Imported' if ingest(db,a.csv,a.release,a.source,a.kind) else 'Already imported')
        else: print(json.dumps(report(db,a.before,a.after,a.output)['counts'],indent=2))
    finally: db.close()
if __name__=='__main__': main()
