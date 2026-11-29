from pipeline import read, num, dates
import pandas as pd
from pathlib import Path

def analyze(team, output):
    team,output=Path(team),Path(output)
    required=['fact_production','dim_machine','dim_material_batch','dim_date']
    missing=[n for n in required if not (team/f'{n}.csv').exists()]
    if missing: print('Waiting for team files:',missing); return
    p=read(team,'fact_production'); assert p.production_id.is_unique, 'Production IDs must be unique'
    for c in ['planned_time_min','run_time_min','downtime_min','ideal_rate_per_hour','total_units','good_units','defective_units']:
        p[c]=num(p[c]); assert p[c].notna().all() and p[c].ge(0).all(), f'Invalid {c}'
    assert p.good_units.le(p.total_units).all() and p.run_time_min.eq(p.planned_time_min-p.downtime_min).all()
    p['ideal_units']=p.run_time_min/60*p.ideal_rate_per_hour
    p['defect_rate']=p.defective_units/p.total_units.replace(0,float('nan'))
    p=p.merge(read(team,'dim_machine')[['machine_id','line_id']],on='machine_id',how='left',validate='many_to_one')
    p=p.merge(read(team,'dim_material_batch')[['batch_id','supplier_code']],on='batch_id',how='left',validate='many_to_one')
    p=p.merge(read(team,'dim_date')[['date','avg_ambient_temp_c']],on='date',how='left',validate='many_to_one'); p['avg_ambient_temp_c']=num(p.avg_ambient_temp_c)
    p['factory']='All'; p['month']=dates(p.date).dt.to_period('M').astype(str)
    cols=['run_time_min','planned_time_min','total_units','good_units','ideal_units','defective_units','downtime_min']
    for key in ['factory','line_id','machine_id','shift_id','month','supplier_code','operator_id']:
        g=p.groupby(key,dropna=False)[cols].sum(); g['availability']=g.run_time_min/g.planned_time_min; g['performance']=g.total_units/g.ideal_units; g['quality']=g.good_units/g.total_units; g['oee']=g.availability*g.performance*g.quality; g['defect_rate']=g.defective_units/g.total_units; g.to_csv(output/f'kpi_{key}.csv')
    corr=p[['downtime_min','defect_rate','avg_ambient_temp_c']].corr(); corr.to_csv(output/'correlations.csv'); print(corr)
    factory=pd.read_csv(output/'kpi_factory.csv'); print(factory.to_string(index=False))
    v=factory[['availability','performance','quality','oee']].T.reset_index(); v.columns=['metric','python']; v['answer_key_rounded']=[.878,.910,.985,.787]; v['sql']=None; v['power_bi']=None; v['status']='Pending external comparison'; v.to_csv(output/'validation.csv',index=False)
    return p
