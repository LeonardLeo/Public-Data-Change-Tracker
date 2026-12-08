"""Exploratory historical-context ablation. April 2026 is a reused holdout."""
import argparse
from collections import defaultdict
from contextlib import closing
from decimal import Decimal
from statistics import median
from pathlib import Path
from importlib.metadata import version
import json
from .core import compare
from .history import catalog, readonly
from .temporal import pairs_for
from .intelligence import FEATURES, feature_row
from .benchmark import metrics, inject

CONTEXT=('prior_key_count','prior_key_direction','prior_neighbor_count','prior_neighbor_direction',
         'key_direction_disagreement','neighbor_direction_disagreement','key_revision_residual')
def key(row):return row['economy'],row['indicator'],row['year']
def direction(x):return (x>0)-(x<0)

class Context:
    def __init__(self):self.history=defaultdict(list)
    def features(self,row,year):
        base=feature_row(row,year);e,i,y=key(row)
        past=self.history.get((e,i,y),[])
        adjacent=[v for dy in (-2,-1,1,2) for v in self.history.get((e,i,y+dy),[])]
        own=median(past) if past else 0.
        nearby=median(adjacent) if adjacent else 0.
        signed=base['signed_symmetric_change']
        base.update(prior_key_count=float(len(past)),prior_key_direction=float(direction(own)),
                    prior_neighbor_count=float(len(adjacent)),prior_neighbor_direction=float(direction(nearby)),
                    key_direction_disagreement=float(bool(past) and direction(signed)!=direction(own)),
                    neighbor_direction_disagreement=float(bool(adjacent) and direction(signed)!=direction(nearby)),
                    key_revision_residual=abs(signed-own) if past else 0.)
        return base
    def update(self,rows,year):
        for row in rows:self.history[key(row)].append(feature_row(row,year)['signed_symmetric_change'])

def collect(db,pairs):
    ctx=Context(); train=defaultdict(list)
    for before,after in pairs:
        rows=[r for r in compare(db,before,after)['changes'] if r['status']=='revised']
        year=int(after[:4])
        # Freeze context for the entire release pair; no within-pair lookahead.
        for row in rows:train[row['indicator']].append((row,ctx.features(row,year)))
        ctx.update(rows,year)
    return train,ctx

def score_model(train,test,columns,seed):
    import pandas as pd
    from buildml import Session
    frame=pd.DataFrame(train+test,columns=columns)
    n=len(train)
    s=Session.ingest(frame).set_roles({c:'feature' for c in columns})
    s.inject_split(train_indices=list(range(n)),test_indices=list(range(n,len(frame))))
    s.anomaly.fit(method='isolation_forest',mode='unsupervised',contamination=.05,random_state=seed)
    return s.anomaly.score(partition='test').scores

def run(db,reference,seed=42):
    import numpy as np
    releases=[r for r in catalog(db,reference) if r['id']<=reference]
    pairs,hold=pairs_for(releases)
    train,ctx=collect(db,pairs);year=int(hold[1][:4]);groups=defaultdict(list)
    for r in compare(db,*hold)['changes']:
        if r['status']=='revised':groups[r['indicator']].append(r)
    outcomes=[]
    for code,rows in sorted(groups.items()):
        history=train.get(code,[])
        if len(history)<100 or len(rows)<100:continue
        rng=np.random.default_rng(seed)
        rows=[rows[int(i)] for i in rng.permutation(len(rows))]
        originals=[ctx.features(r,year) for r in rows]
        scale=max(median([abs(Decimal(r['new'])-Decimal(r['old'])) for r,_ in history]),Decimal('1e-12'))
        training=[f for _,f in history]; scenarios={};m=len(rows)
        for scenario in ('spike','decimal_shift','sign_reversal'):
            labels=np.zeros(m,dtype=int);altered=[dict(r) for r in rows]
            for pos in rng.choice(m,size=max(1,m//10),replace=False):
                row=altered[pos];old,new=Decimal(row['old']),Decimal(row['new'])
                if scenario=='sign_reversal':candidate=dict(row,new=str(old-(new-old)))
                else:candidate=inject(row,scale,int(rng.choice([-1,1])),scenario)
                if Decimal(candidate['new'])==new:candidate=inject(row,scale,1,'spike')
                if Decimal(candidate['new'])==new:raise ValueError('No fault introduced')
                altered[pos]=candidate;labels[pos]=1
            test=[ctx.features(r,year) for r in altered]
            baseline=score_model(training,test,FEATURES,seed)
            extended=score_model(training,test,FEATURES+CONTEXT,seed)
            # Fixed interpretable comparator, not tuned on the reused holdout.
            direction_rule=[f['key_direction_disagreement']+0.5*f['neighbor_direction_disagreement'] for f in test]
            magnitude=[abs(f['signed_symmetric_change']) for f in test]
            k=int(labels.sum())
            scenarios[scenario]={name:metrics(labels,scores,k) for name,scores in
                [('original_buildml',baseline),('contextual_buildml',extended),('direction_rule',direction_rule),('magnitude',magnitude)]}
        outcomes.append({'indicator':code,'training_rows':len(training),'test_rows':m,
                         'prior_key_coverage':sum(f['prior_key_count']>0 for f in originals)/m,
                         'prior_neighbor_coverage':sum(f['prior_neighbor_count']>0 for f in originals)/m,
                         'scenarios':scenarios})
    if not outcomes:raise ValueError('No eligible indicators')
    macro={scenario:{name:{metric:sum(r['scenarios'][scenario][name][metric] for r in outcomes)/len(outcomes)
             for metric in outcomes[0]['scenarios'][scenario][name]}
             for name in outcomes[0]['scenarios'][scenario]} for scenario in outcomes[0]['scenarios']}
    return {'protocol':'exploratory ablation on reused chronological holdout','seed':seed,'buildml_version':version('buildml'),
            'releases':[r['id'] for r in releases],'snapshot_sha256':[r['sha256'] for r in releases],
            'training_pairs':pairs,'test_pair':hold,'features':list(FEATURES+CONTEXT),'per_indicator':outcomes,'macro_average':macro,
            'limitations':'April 2026 was already examined; this is development evidence, not independent final validation. Context uses only prior numeric revisions, not unchanged observations, and coverage varies. Earlier rows are scored using only preceding release pairs. Faults are synthetic and neither original controls nor source revisions are verified correct. Adjacent years are historical context, not causal explanations.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',default='releases.sqlite')
    p.add_argument('--reference',default='2026-04-09');p.add_argument('--output',default='artifacts/contextual.json')
    a=p.parse_args()
    with closing(readonly(a.db)) as db:r=run(db,a.reference)
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,allow_nan=False))
    print(json.dumps({'macro_average':r['macro_average'],'indicators':len(r['per_indicator']),
                      'coverage':[{'indicator':x['indicator'],'key':x['prior_key_coverage'],'neighbor':x['prior_neighbor_coverage']} for x in r['per_indicator']]},indent=2))
if __name__=='__main__':main()
