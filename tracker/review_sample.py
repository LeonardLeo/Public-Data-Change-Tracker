"""Prepare a blinded, deterministic review sample. No human labels are invented."""
import argparse
import hashlib
import json
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from .history import readonly
from .core import compare
from .overview import magnitude

def prepare(result,seed=42,per_stratum=3):
    if not 1<=per_stratum<=20:raise ValueError('Invalid sample size')
    groups=defaultdict(list)
    for row in result['changes']:
        group=row['status']
        if group=='revised':
            group='revised: >=1% symmetric change' if magnitude(row['old'],row['new'])>=.01 else 'revised: <1% symmetric change'
        groups[(row['indicator'],group)].append(row)
    releases=[{k:r[k] for k in ('id','source','sha256')} for r in result['releases']]
    def token(row):
        return hashlib.sha256(json.dumps([seed,releases,row['economy'],row['indicator'],row['year']],sort_keys=True).encode()).hexdigest()
    samples=[];coverage=[]
    for (indicator,stratum),rows in sorted(groups.items()):
        selected=sorted(rows,key=token)[:per_stratum]
        coverage.append({'indicator':indicator,'stratum':stratum,'population':len(rows),'sampled':len(selected)})
        for row in selected:
            samples.append({'sample_id':token(row)[:20],
                'economy':row['economy'],'indicator':row['indicator'],'year':row['year'],
                'earlier_value':row['old'],'later_value':row['new'],'change_type':row['status'],
                'source_rows':row.get('lineage',[]),
                'review_a':{'source_check':None,'interpretation':None,'evidence':None},
                'review_b':{'source_check':None,'interpretation':None,'evidence':None}})
    samples.sort(key=lambda r:r['sample_id'])
    assert len({r['sample_id'] for r in samples})==len(samples)
    return {'protocol':'stratified source review, blinded to model scores','seed':seed,'releases':releases,
            'stratum_coverage':coverage,'samples':samples,
            'review_instructions':{'source_check':['matched','discrepancy','unable to verify'],
              'interpretation':['documented explanation','unexplained revision','not applicable','uncertain'],
              'evidence':'Record archive, sheet, row and observation column or supporting metadata reference. Reviewers A and B work independently. A revision is not an error simply because it changed.',
              'limitations':'This is a stratified nonrepresentative sample of changed observations. Human annotations remain blank. It measures source reproduction and review interpretation, not ground-truth errors or model accuracy.'}}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('before');p.add_argument('after')
    p.add_argument('--db',default='releases.sqlite');p.add_argument('--output',default='artifacts/review-sample.json')
    p.add_argument('--per-stratum',type=int,default=3);a=p.parse_args()
    with closing(readonly(a.db)) as db:r=prepare(compare(db,a.before,a.after),per_stratum=a.per_stratum)
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(r,indent=2));print(json.dumps({'samples':len(r['samples']),'strata':len(r['stratum_coverage']),'completed_reviews':0}))
if __name__=='__main__':main()
