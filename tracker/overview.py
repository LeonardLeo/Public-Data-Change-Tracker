"""Revision prevalence, magnitude and drill-down summaries from exact source joins."""
from collections import Counter,defaultdict
from decimal import Decimal
from statistics import median

def magnitude(old,new):
    a,b=Decimal(old),Decimal(new)
    denom=abs(a)+abs(b)
    return float(2*abs(b-a)/denom) if denom else 0.

def build_overview(db,before,after,changes):
    # Denominator: numeric values present in both releases, including unchanged values.
    pairs=Counter()
    for row in db.execute("""SELECT a.indicator,a.year/10*10 AS decade,count(*) AS n
        FROM observations a JOIN observations b ON a.economy=b.economy AND a.indicator=b.indicator AND a.year=b.year
        WHERE a.release_id=? AND b.release_id=? AND a.value IS NOT NULL AND b.value IS NOT NULL
        GROUP BY a.indicator,decade""",(before,after)):
        pairs[(row['indicator'],row['decade'])]=row['n']
    revised=Counter(); statuses=defaultdict(Counter); distribution=defaultdict(Counter)
    economy_counts=Counter(); indicator_names={}
    bins=['<0.01%','0.01–0.1%','0.1–1%','1–10%','≥10%']
    for row in changes:
        code=row['indicator']; decade=row['year']//10*10
        statuses[code][row['status']]+=1
        for source in row.get('lineage') or []:
            if source:indicator_names[code]=source.get('indicator_name',code)
        if row['status']!='revised':continue
        revised[(code,decade)]+=1;economy_counts[(row['economy'],code)]+=1
        m=magnitude(row['old'],row['new'])
        idx=sum(m>=limit for limit in (0.0001,.001,.01,.1))
        distribution[code][bins[idx]]+=1
    if any(n>pairs[key] for key,n in revised.items()):
        raise ValueError('Revised numerator exceeds numeric comparison denominator')
    indicators=sorted({k[0] for k in pairs}|set(statuses))
    decades=sorted({k[1] for k in pairs})
    cells=[]
    for code in indicators:
        for decade in decades:
            n=pairs[code,decade];r=revised[code,decade]
            cells.append({'indicator':code,'decade':decade,'revised':r,'comparable':n,'rate':r/n if n else None})
    return {'indicators':[{'code':c,'name':indicator_names.get(c,c),'statuses':dict(statuses[c]),
                          'distribution':{b:distribution[c][b] for b in bins}} for c in indicators],
            'decades':decades,'cells':cells,'magnitude_bins':bins,
            'economies':[{'economy':e,'indicator':c,'revised':n} for (e,c),n in economy_counts.most_common()],
            'limitations':'Rates use comparable numeric cells, not all potential observations. Magnitudes use absolute symmetric relative change. Counts include published aggregate series; do not sum indicator values across economies.'}
