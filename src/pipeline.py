from pathlib import Path
import pandas as pd
import numpy as np
import logging

def read(folder, name):
    return pd.read_csv(Path(folder)/f'{name}.csv', dtype=str).apply(lambda s:s.str.strip())

def dates(s):
    result = pd.Series(pd.NaT,index=s.index,dtype='datetime64[ns]')
    for fmt in ['%Y-%m-%d %H:%M:%S','%Y-%m-%dT%H:%M:%S','%d/%m/%Y %H:%M','%d-%m-%Y %H:%M:%S','%Y-%m-%d','%d/%m/%Y','%d-%b-%y','%B %d, %Y','%Y/%m/%d']:
        mask=result.isna() & s.notna(); result.loc[mask]=pd.to_datetime(s[mask],format=fmt,errors='coerce')
    return result

def num(s): return pd.to_numeric(s,errors='coerce')

def run_all(raw, output, team=None):
    raw, output=Path(raw),Path(output); output.mkdir(parents=True,exist_ok=True)
    team=Path(team) if team else raw
    logging.basicConfig(filename=output/'pipeline.log',level=logging.INFO,force=True)
    audit=[]; profiles=[]
    def record(table,rule,mask): audit.append(dict(table=table,rule=rule,affected=int(mask.sum())))
    def profile(name):
        d=read(raw,name)
        for c in d: profiles.append(dict(table=name,column=c,rows=len(d),missing=int(d[c].isna().sum()),unique=d[c].nunique(),examples=' | '.join(d[c].dropna().unique()[:5])))
        record(name,'Exact duplicate rows',d.duplicated()); return d
    for f in sorted(raw.glob('*.csv')): profile(f.stem)
    def load(name): return read(team if (team/f'{name}.csv').exists() else raw,name)
    p=load('fact_production').drop_duplicates(); p['date']=dates(p.date); p['shift_id']=p.shift_id.str.lower().replace({'morning':'1','m':'1','evening':'2','eve':'2','e':'2','night':'3','n':'3'}); p=p.drop_duplicates('production_id',keep=False)
    keys=['date','shift_id','machine_id']; lookup=p.dropna(subset=keys); lookup=lookup[~lookup.duplicated(keys,keep=False)].set_index(keys).production_id
    parent=p.set_index('production_id'); reasons=load('dim_downtime_reason').drop_duplicates('reason_id'); machines=load('dim_machine');
    d=read(raw,'fact_downtime'); d=d.drop_duplicates().copy(); original=d.copy(); t='fact_downtime'
    d['date']=dates(d.date); d['start_time']=dates(d.start_time); d['end_time']=dates(d.end_time); duration=num(d.duration_min.str.replace(r'\s*min$','',regex=True)); valid=duration.between(1,450)
    swap=d.end_time.lt(d.start_time); record(t,'Swap reversed timestamps',swap); d.loc[swap,['start_time','end_time']]=d.loc[swap,['end_time','start_time']].to_numpy()
    for missing,other,sign in [('end_time','start_time',1),('start_time','end_time',-1)]:
        mask=d[missing].isna() & d[other].notna() & valid; record(t,'Infer '+missing+' from recorded duration (review)',mask); d.loc[mask,missing]=d.loc[mask,other]+pd.to_timedelta(sign*duration[mask],unit='m')
    elapsed=(d.end_time-d.start_time).dt.total_seconds()/60; record(t,'Recompute duration from timestamps',elapsed.notna() & elapsed.round().ne(duration)); d['duration_min']=elapsed.round().astype('Int64'); d['is_micro_stop']=d.duration_min.lt(5)
    badparent=~d.production_id.isin(parent.index); candidate=pd.Series(lookup.reindex(pd.MultiIndex.from_frame(d[keys])).to_numpy(),index=d.index); fix=badparent & candidate.notna(); record(t,'Recover parent using unique date/shift/machine',fix); d.loc[fix,'production_id']=candidate[fix]
    for c in keys:
        expected=d.production_id.map(parent[c]); mask=expected.notna() & d[c].ne(expected); record(t,'Align '+c+' with parent',mask); d.loc[mask,c]=expected[mask]
    badreason=~d.reason_id.isin(reasons.reason_id); comments=d.operator_comment.str.lower(); mapping=reasons.set_index(reasons.reason_name.str.lower()).reason_id; inferred=comments.map(mapping); fix=badreason & inferred.notna(); record(t,'Recover reason from exact comment match',fix); d.loc[fix,'reason_id']=inferred[fix]
    badreason=~d.reason_id.isin(reasons.reason_id); record(t,'Unknown reason retained as null',badreason); d.loc[badreason,'reason_id']=None
    start=d.date+pd.to_timedelta(d.shift_id.map({'1':6,'2':14,'3':22}),unit='h'); bad=~d.production_id.isin(parent.index)|~d.machine_id.isin(machines.machine_id)|~d.duration_min.between(1,450).fillna(False)|start.isna()|d.start_time.lt(start)|d.end_time.gt(start+pd.Timedelta(hours=8))|d.downtime_id.duplicated(keep=False)
    record(t,'Quarantine unresolved parent/time/key',bad); original.loc[bad].to_csv(output/'downtime_quarantine.csv',index=False); d=d.loc[~bad].copy()
    ordered=d.sort_values(['machine_id','start_time']); prior=ordered.groupby('machine_id').end_time.transform(lambda s:s.cummax().shift()); overlap=ordered.start_time.lt(prior); record(t,'Overlapping stops: retained for review, do not sum blindly',overlap); ordered.loc[overlap].to_csv(output/'downtime_overlap_review.csv',index=False)
    d.to_csv(output/'fact_downtime.csv',index=False)
    m=read(raw,'fact_maintenance').drop_duplicates().copy(); original=m.copy(); t='fact_maintenance'; m['wo_type']=m.wo_type.str.lower().map({'pm':'Preventive','preventive':'Preventive','cm':'Corrective','corrective':'Corrective','breakdown':'Corrective'}); m['status']=m.status.str.lower().map({'completed':'Completed','closed':'Completed','done':'Completed','skipped':'Skipped'});
    for c in ['opened_at','closed_at']: m[c]=dates(m[c])
    invalid=m.closed_at.lt(m.opened_at); record(t,'Invalid close timestamp set null (not invented)',invalid); m.loc[invalid,'closed_at']=pd.NaT; record(t,'Completed without valid close time',m.status.eq('Completed') & m.closed_at.isna())
    for c in ['parts_cost_usd','labor_hours','downtime_min']:
        m[c]=num(m[c].str.replace('$','',regex=False)); invalid=m[c].lt(0); record(t,'Negative '+c+' set null',invalid); m.loc[invalid,c]=np.nan
    linked=d.set_index('downtime_id'); expected=m.downtime_id.map(linked.duration_min); machine=m.downtime_id.map(linked.machine_id); correct=m.wo_type.eq('Corrective') & machine.eq(m.machine_id); fix=correct & expected.notna() & m.downtime_min.ne(expected); record(t,'Align corrective downtime with linked event',fix); m.loc[fix,'downtime_min']=expected[fix]; invalid=m.downtime_id.notna() & ~correct; record(t,'Unverified downtime link set null',invalid); m.loc[invalid,'downtime_id']=None
    bad=~m.machine_id.isin(machines.machine_id)|m.work_order_id.duplicated(keep=False)|m.wo_type.isna()|m.status.isna()|m.opened_at.isna(); record(t,'Quarantine unresolved required fields',bad); original.loc[bad].to_csv(output/'maintenance_quarantine.csv',index=False); m=m.loc[~bad].copy(); m.to_csv(output/'fact_maintenance.csv',index=False)
    pd.DataFrame(profiles).to_csv(output/'profiling.csv',index=False); pd.DataFrame(audit).to_csv(output/'issue_register.csv',index=False)
    assert d.downtime_id.is_unique and m.work_order_id.is_unique and d.duration_min.gt(0).all(); assert m.downtime_id.dropna().isin(d.downtime_id).all()
    logging.info('Downtime %s; maintenance %s; team inputs %s',len(d),len(m),team)
    return d,m,pd.DataFrame(audit)
