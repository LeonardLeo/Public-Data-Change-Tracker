"""Evaluate frozen revision detectors on a genuinely later release pair."""
import argparse
import json
from collections import defaultdict
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from importlib.metadata import version
from .history import readonly, catalog
from .core import compare
from .intelligence import FEATURES, feature_row
from .benchmark import metrics, inject

def pairs_for(releases):
    if len(releases)<4: raise ValueError('At least four compatible releases required')
    ids=[r['id'] for r in releases]
    if ids!=sorted(set(ids)): raise ValueError('Releases must be unique and chronological')
    pairs=list(zip(ids,ids[1:]))
    return pairs[:-1],pairs[-1]

def load_revisions(db,pairs):
    groups=defaultdict(list); audit=[]
    for before,after in pairs:
        result=compare(db,before,after)
        rows=[r for r in result['changes'] if r['status']=='revised']
        for row in rows: groups[row['indicator']].append((row,int(after[:4])))
        audit.append({'before':before,'after':after,'numeric_revisions':len(rows)})
    return groups,audit

def run(db,reference,seed=42):
    import numpy as np
    import pandas as pd
    from sklearn.ensemble import IsolationForest
    from buildml import Session
    releases=[r for r in catalog(db,reference) if r['id']<=reference]
    training_pairs,test_pair=pairs_for(releases)
    train,train_audit=load_revisions(db,training_pairs)
    test,test_audit=load_revisions(db,[test_pair])
    outcomes=[]; skipped=[]
    for indicator,held in sorted(test.items()):
        earlier=train.get(indicator,[])
        if len(earlier)<100 or len(held)<100:
            skipped.append({'indicator':indicator,'train':len(earlier),'test':len(held)});continue
        rng=np.random.default_rng(seed)
        # Randomize held-out row order only; never mix release pairs.
        held=[held[int(i)] for i in rng.permutation(len(held))]
        training_features=[feature_row(r,year) for r,year in earlier]
        untouched=[feature_row(r,year) for r,year in held]
        magnitude=sorted(abs(Decimal(r['new'])-Decimal(r['old'])) for r,_ in earlier)
        scale=max(magnitude[len(magnitude)//2],Decimal('1e-12'))
        n=len(earlier); m=len(held)
        outcomes_for_faults={}
        for scenario in ('spike','decimal_shift','sign_reversal'):
            labels=np.zeros(m,dtype=int)
            altered=[dict(r) for r,_ in held]
            chosen=rng.choice(m,size=max(1,m//10),replace=False)
            for pos in chosen:
                row=altered[pos];old,new=Decimal(row['old']),Decimal(row['new'])
                if scenario=='sign_reversal':
                    candidate=dict(row,new=str(old-(new-old)))
                else:
                    candidate=inject(row,scale,int(rng.choice([-1,1])),scenario)
                if Decimal(candidate['new'])==new:
                    candidate=inject(row,scale,1,'spike')
                if Decimal(candidate['new'])==new:raise ValueError('Unchanged seeded fault')
                altered[pos]=candidate;labels[pos]=1
            features=[feature_row(row,year) for row,(_,year) in zip(altered,held)]
            # Model fit and threshold are strictly earlier-release only.
            frame=pd.DataFrame(training_features+untouched+features,columns=FEATURES)
            session=Session.ingest(frame).set_roles({c:'feature' for c in FEATURES})
            session.inject_split(train_indices=list(range(n)),test_indices=list(range(n,n+2*m)))
            fit=session.anomaly.fit(method='isolation_forest',mode='unsupervised',contamination=.05,random_state=seed)
            scored=session.anomaly.score(partition='test')
            clean=np.asarray(scored.scores[:m]); faults=np.asarray(scored.scores[m:])
            if len(faults)!=m:raise ValueError('Score alignment mismatch')
            x=frame.iloc[:n]; x_test=frame.iloc[n+m:]
            direct=IsolationForest(contamination=.05,random_state=seed,n_estimators=100).fit(x)
            sklearn_scores=-direct.score_samples(x_test)
            baseline=np.abs(x_test['signed_symmetric_change'].to_numpy())
            # Robust contextual baseline: train-only median/MAD of signed revision.
            a=x['signed_symmetric_change'].to_numpy()
            med=np.median(a); mad=np.median(np.abs(a-med))
            robust=np.abs(x_test['signed_symmetric_change'].to_numpy()-med)/max(float(mad),1e-12)
            k=int(labels.sum())
            outcomes_for_faults[scenario]={'seeded_faults':k,'review_budget':k,
                'unmodified_alert_rate':float((clean>=fit.threshold).mean()),
                'buildml':metrics(labels,faults,k),'sklearn':metrics(labels,sklearn_scores,k),
                'magnitude':metrics(labels,baseline,k),'robust':metrics(labels,robust,k)}
        outcomes.append({'indicator':indicator,'train_rows':n,'test_rows':m,'scenarios':outcomes_for_faults})
    if not outcomes:raise ValueError('No eligible indicators')
    macro={}
    for scenario in ('spike','decimal_shift','sign_reversal'):
        macro[scenario]={method:{metric:sum(r['scenarios'][scenario][method][metric] for r in outcomes)/len(outcomes)
            for metric in outcomes[0]['scenarios'][scenario][method]} for method in ('buildml','sklearn','magnitude','robust')}
    return {'protocol':'chronological release holdout','seed':seed,'buildml_version':version('buildml'),
            'releases':[r['id'] for r in releases],'snapshot_sha256':[r['sha256'] for r in releases],
            'training_pairs':train_audit,'test_pair':test_audit[0],'per_indicator':outcomes,
            'macro_average':macro,'skipped':skipped,
            'limitations':'Scores prioritize observed revisions after publication, not future-value forecasts. Positives are injected faults; unchanged controls are not independently certified error-free. Repeated economy/year keys may occur across earlier and later releases. Sign reversal preserves absolute revision magnitude and may be indistinguishable to magnitude-only methods. Regional aggregates overlap countries.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',default='releases.sqlite')
    p.add_argument('--reference',default='2026-04-09');p.add_argument('--output',default='artifacts/temporal.json')
    a=p.parse_args()
    with closing(readonly(a.db)) as db: result=run(db,a.reference)
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps({k:result[k] for k in ('training_pairs','test_pair','macro_average','skipped')},indent=2))
    print(json.dumps({'models':len(result['per_indicator']),'training_rows':sum(r['train_rows'] for r in result['per_indicator']),
                      'test_rows':sum(r['test_rows'] for r in result['per_indicator'])}))
if __name__=='__main__':main()
