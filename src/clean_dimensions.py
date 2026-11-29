from pathlib import Path
import pandas as pd


def clean_dimensions(raw_dir, clean_dir):
    raw_dir, clean_dir = Path(raw_dir), Path(clean_dir)
    clean_dir.mkdir(parents=True, exist_ok=True)
    tables = {f.stem: pd.read_csv(f, dtype='string').apply(lambda s: s.str.strip())
              for f in sorted(raw_dir.rglob('dim_*.csv'))}
    audit = []
    def note(table, rule, count):
        audit.append({'table': table, 'rule': rule, 'affected': int(count)})
    def date_column(s):
        result = pd.Series(pd.NaT, index=s.index)
        for fmt in ['%Y-%m-%d', '%d/%m/%Y', '%d-%b-%y', '%B %d, %Y', '%Y/%m/%d', '%d-%m-%Y']:
            result = result.fillna(pd.to_datetime(s, format=fmt, errors='coerce'))
        if (s.notna() & result.isna()).any():
            raise ValueError('Unrecognized dimension date format')
        return result.dt.strftime('%Y-%m-%d')
    def boolean(s):
        return s.str.lower().map({'true':True,'false':False,'yes':True,'no':False,'y':True,'n':False,'1':True,'0':False,'certified':True}).astype('boolean')
    for name, df in tables.items():
        note(name, 'Exact duplicates after trimming', df.duplicated().sum())
        tables[name] = df.drop_duplicates().copy()
    p = tables['dim_product']
    p['product_family'] = p.product_family.str.title().replace({'Meduim':'Medium'})
    for c in ['unit_cost','selling_price','rate_factor']:
        p[c] = pd.to_numeric(p[c].str.replace(',', '.', regex=False), errors='raise')
    note('dim_product','Unknown selling price retained',p.selling_price.isna().sum())
    m = tables['dim_machine']
    m['manufacturer'] = m.manufacturer.str.replace(r'^Vendor\s*([A-Z])$', r'Vendor \1', regex=True)
    m['install_date'] = date_column(m.install_date)
    m['ideal_rate_per_hour'] = pd.to_numeric(m.ideal_rate_per_hour, errors='raise')
    production = pd.read_csv(next(raw_dir.rglob('fact_production.csv')), dtype='string')
    rates = production.merge(p[['product_id','line_id','rate_factor']],on='product_id',how='inner').merge(m[['machine_id','line_id']],on=['machine_id','line_id'],how='inner')
    rates['base_rate'] = (pd.to_numeric(rates.ideal_rate_per_hour,errors='coerce') / rates.rate_factor).round(0)
    for idx in m.index[m.ideal_rate_per_hour.isna()]:
        candidates = rates.loc[(rates.machine_id == m.loc[idx,'machine_id']) & (rates.base_rate > 0),'base_rate'].value_counts()
        if not candidates.empty and candidates.iloc[0] > candidates.sum()/2:
            m.loc[idx,'ideal_rate_per_hour'] = candidates.index[0]
            note('dim_machine',f'Machine {m.loc[idx,"machine_id"]}: inferred modal base rate {candidates.index[0]}',1)
    o = tables['dim_operator']
    o['operator_name'] = o.operator_name.str.replace(r'\s+', ' ',regex=True).str.title()
    for c in ['hire_date','certification_date']: o[c] = date_column(o[c])
    o['is_certified'] = boolean(o.is_certified)
    missing = o.is_certified.isna()
    o.loc[missing,'is_certified'] = o.loc[missing,'certification_date'].notna()
    note('dim_operator','Missing certification flag inferred from certification date',missing.sum())
    note('dim_operator','Normalized duplicate rows',o.duplicated().sum())
    tables['dim_operator'] = o.drop_duplicates()
    b = tables['dim_material_batch']
    b['received_date'] = date_column(b.received_date)
    b['quality_grade'] = b.quality_grade.str.upper()
    supplier = tables['dim_supplier'].set_index('supplier_code')
    b['supplier'] = b.supplier_code.map(supplier.supplier_name)
    b = b.drop_duplicates().copy()
    conflict = b.batch_id.duplicated(False)
    b.loc[conflict].to_csv(clean_dir/'batch_conflict_review.csv',index=False)
    for key, group in b.loc[conflict].groupby('batch_id'):
        if len(group.drop(columns='quality_grade').drop_duplicates()) != 1:
            raise ValueError(f'Unresolved batch conflict: {key}')
        b.loc[group.index,'quality_grade'] = pd.NA
    note('dim_material_batch','Conflicting grade set unknown; original candidates saved',b.loc[conflict,'batch_id'].nunique())
    tables['dim_material_batch'] = b.drop_duplicates()
    r = tables['dim_downtime_reason']
    r['category'] = r.category.str.replace('Setup / Changeover','Setup/Changeover',regex=False)
    r['is_planned'] = boolean(r.is_planned)
    tables['dim_defect_type']['is_reworkable'] = boolean(tables['dim_defect_type'].is_reworkable)
    keys = {'dim_date':'date','dim_line':'line_id','dim_machine':'machine_id','dim_product':'product_id','dim_shift':'shift_id','dim_operator':'operator_id','dim_downtime_reason':'reason_id','dim_defect_type':'defect_id','dim_supplier':'supplier_id','dim_material_batch':'batch_id'}
    for name, key in keys.items():
        df = tables[name]
        assert df[key].notna().all() and df[key].is_unique, name
    for child,parent,key in [('dim_machine','dim_line','line_id'),('dim_product','dim_line','line_id'),('dim_operator','dim_line','line_id'),('dim_operator','dim_shift','shift_id'),('dim_material_batch','dim_supplier','supplier_code')]:
        assert tables[child][key].isin(tables[parent][key]).all(), (child,key)
    for name, df in tables.items():
        df.to_csv(clean_dir/f'{name}.csv',index=False)
        print(f'{name}: {len(df)} rows; {df.isna().sum().sum()} missing values')
    pd.DataFrame(audit).to_csv(clean_dir/'dimension_cleaning_log.csv',index=False)
    return tables
