"""Scoped comparison of archived observation and series annotations."""
from collections import Counter,defaultdict
import json
import re

SPECS={'footnote':('economy','indicator','year'),
       'series-time':('indicator','year'),'country-series':('economy','indicator')}
ALIASES={'economy':{'countrycode','economycode','country','economy'},
         'indicator':{'seriescode','indicatorcode','series','indicator'},
         'year':{'year','yearcode','time','timecode','timeperiod'}}
def header(value):
    return re.sub(r'[^a-z0-9]','',str(value or '').casefold())
def normalized(value):
    return re.sub(r'\s+',' ',str(value if value is not None else '').strip()).casefold()
def observation_year(value):
    match=re.fullmatch(r'(?:YR)?(\d{4})(?:\s*\[YR\1\])?',str(value).strip(),re.I)
    return int(match[1]) if match else None

def read_notes(wb,table,economies,indicators,start,end):
    keys=SPECS[table]
    sheets=[s for s in wb.sheetnames if header(s)==header(table)]
    if len(sheets)!=1:return {'available':False,'reason':'Missing or ambiguous sheet','records':{}}
    sheet=wb[sheets[0]]
    iterator=sheet.iter_rows(values_only=True)
    for idx,row in enumerate(iterator,1):
        if idx>20:break
        labels=[header(v) for v in row]
        candidates={k:[i for i,l in enumerate(labels) if l in ALIASES[k]] for k in keys}
        if not all(len(v)==1 for v in candidates.values()):continue
        cols={k:v[0] for k,v in candidates.items()}
        fields={i:str(v).strip() for i,v in enumerate(row) if labels[i] and i not in cols.values()}
        if not fields or len(set(header(v) for v in fields.values()))!=len(fields):
            return {'available':False,'reason':'Missing or duplicate annotation fields','records':{}}
        records=defaultdict(list);invalid_year=0;scoped_rows=0
        for number,raw in enumerate(iterator,idx+1):
            def cell(i):return raw[i] if i<len(raw) else None
            key={k:str(cell(i) if cell(i) is not None else '').strip() for k,i in cols.items()}
            if 'economy' in key and key['economy'] not in economies:continue
            if 'indicator' in key and key['indicator'] not in indicators:continue
            if 'year' in key:
                y=observation_year(key['year'])
                if y is None:
                    invalid_year+=1;continue
                if not start<=y<=end:continue
                key['year']=y
            data={header(name):str(cell(i)).strip() if cell(i) is not None else None for i,name in fields.items()}
            records[tuple(key[k] for k in keys)].append({'row':number,'fields':data})
            scoped_rows+=1
        return {'available':True,'sheet':sheet.title,'records':dict(records),'keys':keys,
                'scoped_rows':scoped_rows,'unparsed_year_rows':invalid_year,'fields':list(fields.values())}
    return {'available':False,'reason':'Recognized composite header not found','records':{}}

def signature(rows):
    return Counter(json.dumps({k:normalized(v) for k,v in sorted(r['fields'].items())},sort_keys=True) for r in rows)

def compare_notes(a,b):
    if not a['available'] or not b['available']:
        return {'comparable':False,'earlier_reason':a.get('reason'),'later_reason':b.get('reason'),'changes':[]}
    if a['keys']!=b['keys']:raise ValueError('Annotation key mismatch')
    changes=[]
    for key in sorted(a['records'].keys()|b['records'].keys()):
        old=a['records'].get(key,[]);new=b['records'].get(key,[])
        if signature(old)==signature(new):continue
        identity=dict(zip(a['keys'],key))
        changes.append(dict(identity,kind='record added' if not old else 'record removed' if not new else 'text changed',
                            field='Source annotations',code=' / '.join(map(str,key)),
                            old=json.dumps([r['fields'] for r in old],ensure_ascii=False),
                            new=json.dumps([r['fields'] for r in new],ensure_ascii=False),
                            old_rows=[r['row'] for r in old],new_rows=[r['row'] for r in new],
                            old_sheet=a['sheet'],new_sheet=b['sheet']))
    return {'comparable':True,'earlier_rows':a['scoped_rows'],'later_rows':b['scoped_rows'],
            'earlier_keys':len(a['records']),'later_keys':len(b['records']),
            'unparsed_year_rows':[a['unparsed_year_rows'],b['unparsed_year_rows']],
            'earlier_fields':a['fields'],'later_fields':b['fields'],'changes':changes}
