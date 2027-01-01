"""Audit source separation and create a backward-compatible stream of frame records."""
import csv
import json
import sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/smotri-design/scripts'))
import fieldwork

def records():
    for key,g in fieldwork.load('screens').items():
        for i,p in enumerate(g['pictures'],1):
            yield dict(schema='smotri-frame-7',id=key,number=i,source=p['source'],file=p['file'],
                       seen=p['seen'],region='full',checked=None,transfer=g.get('transfer'),limit=g.get('test'))
    for key,r in fieldwork.cards().items():
        if r['observation']:
            yield dict(schema='smotri-frame-7',id=key,number=1,source=r['region']['url'],file=None,
                       seen=r['observation'],region=r['region'],checked=r['checked'],transfer=r['transfer'],limit=r['limit'])

def check():
    active=fieldwork.load('fieldwork')
    hold=json.loads(Path(__file__).with_name('holdout.json').read_text(encoding='utf8'))
    allrows=active+hold
    assert len({r['domain']for r in allrows})==len({r['id']for r in allrows})==360
    assert len(active)==288 and len(hold)==72
    assert sorted(Counter(r['section']for r in allrows).values())==[30]*12
    for arm in (active,hold):
        byid={r['id']:r for r in arm}
        for row in arm:
            assert row['schema']=='smotri-field-7'
            other=byid[row['compare']]
            assert other['compare']==row['id'] and other['cohort']==row['cohort']
            assert row['entry']['text'] and row['transfer'] and row['limit'] and row['question']
            if row['observation']:assert row['region']['url'] and len(row['tonalGrid'])==9
            else:assert 'tonalGrid' not in row and row['editorialTest']
    frames=list(records())
    assert len({(r['id'],r['number'])for r in frames})==len(frames)
    assert all(r['seen'] and r['source']for r in frames)
    with Path(__file__).with_name('migration.tsv').open(encoding='utf8') as file:
        notes=list(csv.DictReader(file,delimiter='\t'))
    keys={(r['id'],r['number']) for r in frames}
    assert len({r['id'] for r in notes})==30
    assert all((r['id'],int(r['frame']))in keys and r['use'] and r['recheck'] for r in notes)
    assert not {fieldwork.field_id(r)for r in hold}&{f['id']for f in frames}
    return dict(total=len(allrows),active=len(active),pilot=sum(r['cohort']=='Пилот'for r in active),
       reserved=len(hold),frames=len(frames),preview=sum(r['region']['kind']=='превью публикации'for r in allrows),
       studied=sum(bool(r['observation'])for r in allrows),filmstrips=sum('filmstripDelta'in r for r in allrows),
       html=sum('html'in r for r in allrows),states=sum(len(set(r['capture'])-{'motion'})for r in allrows),
       responsive=sum({'d0','m0'}<=r['capture'].keys() for r in allrows),
       six=sum({'d0','m0','d1','m1','d2','m2'}<=r['capture'].keys() for r in allrows),
       reduced=sum('motion'in r['capture']for r in allrows))
if __name__=='__main__':
    data=check()
    if '--migrate' in sys.argv:
        for row in records():print(json.dumps(row,ensure_ascii=False))
    else:print(json.dumps(data,ensure_ascii=False,indent=2))
