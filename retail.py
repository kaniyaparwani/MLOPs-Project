"""Validated retail dataset and deterministic analysis engine (no network or LLM)."""
from __future__ import annotations
import io, re, zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd

COLUMNS = ['InvoiceNo','StockCode','Description','Quantity','InvoiceDate','UnitPrice','CustomerID','Country']
TEXT = ['InvoiceNo','StockCode','Description','CustomerID','Country']
MAX_BYTES = 35 * 1024 * 1024
MAX_ROWS = 1_000_000
MAX_UNPACKED = 350 * 1024 * 1024
METRICS = {
    'net_revenue': 'Signed Quantity × UnitPrice for all retained lines (including returns and adjustments).',
    'gross_sales': 'Revenue from ordinary sale lines only; excludes returns and adjustments.',
    'return_revenue': 'Signed revenue of cancellation or negative-quantity lines (excluding negative-price adjustments).',
    'units': 'Signed quantity across retained lines.',
    'invoices': 'Distinct invoice numbers in the selected data; non-additive across groups.',
    'return_lines': 'Count of retained return/cancellation lines.',
}
MONEY = {'net_revenue','gross_sales','return_revenue'}

class DataError(ValueError):
    """A user-correctable dataset/analysis error."""

def nice_scalar(v: Any) -> Any:
    if v is None or v is pd.NA: return None
    if isinstance(v, (pd.Timestamp, np.datetime64)): return str(v)
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, float) and not np.isfinite(v): return None
    if pd.isna(v): return None
    return v

def records(frame: pd.DataFrame, limit: int | None = None) -> list[dict]:
    if limit is not None: frame = frame.head(limit)
    return [{str(k): nice_scalar(v) for k,v in row.items()} for row in frame.to_dict(orient='records')]

def _canonical_header(v: Any) -> str:
    key = re.sub(r'[^a-z0-9]','',str(v).strip().lower())
    mapping = {re.sub(r'[^a-z0-9]','',c.lower()):c for c in COLUMNS}
    mapping.update({'invoice':'InvoiceNo','invoicenumber':'InvoiceNo','productcode':'StockCode','customerid':'CustomerID','price':'UnitPrice','date':'InvoiceDate'})
    return mapping.get(key,str(v).strip())

def _check_excel(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNPACKED: raise DataError('Excel workbook expands beyond the safety limit.')
            if 'xl/workbook.xml' not in z.namelist(): raise DataError('This is not a valid .xlsx workbook.')
    except zipfile.BadZipFile as e: raise DataError('Invalid or damaged .xlsx workbook.') from e

def _check_raw_headers(frame: pd.DataFrame) -> None:
    # Pandas disambiguates duplicate headers by adding .1, .2, etc. Inspect the
    # unmodified first row to avoid silently choosing one of two required fields.
    if frame.empty: return
    labels=[_canonical_header(x) for x in frame.iloc[0].tolist() if not pd.isna(x) and str(x).strip()]
    if len(labels)!=len(set(labels)): raise DataError('Duplicate or ambiguous column names after normalization.')

def load_table(data: bytes, filename: str) -> pd.DataFrame:
    if not data: raise DataError('The uploaded file is empty.')
    if len(data)>MAX_BYTES: raise DataError('The uploaded file exceeds 35 MB; split it into smaller files.')
    ext=Path(filename).suffix.lower()
    if ext not in {'.csv','.xlsx'}: raise DataError('Only CSV and Excel .xlsx files are supported.')
    try:
        if ext=='.xlsx':
            _check_excel(data)
            _check_raw_headers(pd.read_excel(io.BytesIO(data),header=None,nrows=1,dtype=object,engine='openpyxl',keep_default_na=False))
            frame=pd.read_excel(io.BytesIO(data),dtype=object,engine='openpyxl',nrows=MAX_ROWS+1)
        else:
            def read_csv(encoding):
                _check_raw_headers(pd.read_csv(io.BytesIO(data),header=None,nrows=1,dtype=str,encoding=encoding,keep_default_na=False))
                return pd.read_csv(io.BytesIO(data),dtype=str,encoding=encoding,nrows=MAX_ROWS+1)
            try: frame=read_csv('utf-8-sig')
            except UnicodeDecodeError: frame=read_csv('cp1252')
    except DataError: raise
    except Exception as e: raise DataError(f'Unable to read the {ext[1:].upper()} file. Check its format and header row.') from e
    if len(frame)>MAX_ROWS: raise DataError('Maximum supported rows: 1,000,000.')
    if frame.empty: raise DataError('The file has no transaction rows.')
    return frame

@dataclass
class RetailDataset:
    data: pd.DataFrame
    audit: dict
    profile: dict
    source: str

    @property
    def start(self) -> pd.Timestamp: return self.data.InvoiceDate.min()
    @property
    def end(self) -> pd.Timestamp: return self.data.InvoiceDate.max()

def prepare(frame: pd.DataFrame, *, deduplicate: bool=False, day_first: bool=False, source: str='dataset') -> RetailDataset:
    if frame.empty: raise DataError('The dataset has no transaction rows.')
    if len(frame)>MAX_ROWS: raise DataError('Maximum supported rows: 1,000,000.')
    df=frame.rename(columns=_canonical_header).copy()
    if df.columns.duplicated().any(): raise DataError('Duplicate or ambiguous column names after normalization.')
    missing=[c for c in COLUMNS if c not in df.columns]
    if missing: raise DataError('Missing required columns: '+', '.join(missing))
    original_columns=list(map(str,frame.columns)); original_types={str(k):str(v) for k,v in frame.dtypes.items()}
    df=df[COLUMNS].copy()
    for c in TEXT:
        df[c]=df[c].astype('string').str.strip().replace('',pd.NA)
        if c in ('InvoiceNo','StockCode','CustomerID'): df[c]=df[c].str.replace(r'^([0-9]+)\.0$',r'\1',regex=True)
    raw_missing = {c:int(df[c].isna().sum() + (df[c].astype('string').str.strip()=='').fillna(False).sum()) for c in COLUMNS}
    parsed=pd.to_datetime(df.InvoiceDate,errors='coerce',format='mixed',dayfirst=day_first,utc=True)
    df.InvoiceDate=parsed.dt.tz_localize(None)
    for c in ('Quantity','UnitPrice'): df[c]=pd.to_numeric(df[c],errors='coerce').replace([np.inf,-np.inf],np.nan)
    invalid={c:int(df[c].isna().sum()) for c in ('InvoiceNo','StockCode','InvoiceDate','Quantity','UnitPrice')}
    duplicates=int(df.duplicated().sum()); n_input=len(df)
    if deduplicate: df=df.drop_duplicates().copy()
    valid=df.dropna(subset=['InvoiceNo','StockCode','InvoiceDate','Quantity','UnitPrice']).copy()
    with np.errstate(over='ignore',invalid='ignore'):
        valid['Revenue']=valid.Quantity.astype(float)*valid.UnitPrice.astype(float)
    valid=valid[np.isfinite(valid.Revenue)].copy()
    removed_invalid=len(df)-len(valid)
    if valid.empty: raise DataError('No valid transactions remain after validation; check dates, numeric values and invoice/product codes.')
    # A pathological file could contain finite cells but overflowing aggregates/variance.
    # Retail data does not need astronomical magnitudes; fail explicitly rather than emit NaN/Inf JSON.
    if any(float(valid[c].abs().max())>1e100 for c in ('Quantity','UnitPrice','Revenue')): raise DataError('Transaction magnitude exceeds the supported numeric range.')
    valid.Country=valid.Country.fillna('Unknown')
    valid.Description=valid.Description.fillna(valid.StockCode)
    cancelled=valid.InvoiceNo.str.upper().str.startswith('C').fillna(False).to_numpy(dtype=bool)
    valid['Type']=np.select([valid.UnitPrice.lt(0).to_numpy(bool), cancelled|valid.Quantity.lt(0).to_numpy(bool)],['Adjustment','Return'],default='Sale')
    valid['Cancellation']=cancelled
    valid['UnusualQuantity']=valid.Quantity.abs().ge(max(100.,float(valid.Quantity.abs().quantile(.99)))) | valid.Quantity.eq(0)
    valid['UnusualPrice']=valid.UnitPrice.le(0) | valid.UnitPrice.abs().ge(max(1000.,float(valid.UnitPrice.abs().quantile(.99))))
    valid=valid.reset_index(drop=True)
    audit={'input_rows':n_input,'input_columns':len(original_columns),'duplicates_detected':duplicates,'duplicates_removed':duplicates if deduplicate else 0,
           'invalid_rows_removed':removed_invalid,'retained_rows':len(valid),'raw_missing':raw_missing,'missing_or_invalid_critical':invalid,
           'missing_customer_ids':int(valid.CustomerID.isna().sum()),'unknown_country_rows':int((valid.Country=='Unknown').sum()),
           'line_types':{str(k):int(v) for k,v in valid.Type.value_counts().items()},'cancelled_invoice_lines':int(cancelled.sum()),
           'unusual_quantity_lines':int(valid.UnusualQuantity.sum()),'unusual_price_lines':int(valid.UnusualPrice.sum()),
           'rules':['Required invoice, product, date, quantity and price must be valid; invalid lines are excluded.',
                    'Duplicate removal is optional; counts refer to normalized transaction fields.',
                    'Missing CustomerID stays anonymous; missing country becomes Unknown; missing description uses StockCode.',
                    'Signed revenue includes returns and adjustments. Negative price has adjustment priority; C invoice or negative quantity is a return.',
                    'Unusual quantity = zero or |quantity| ≥ max(100, 99th percentile); unusual price = nonpositive or |price| ≥ max(1000, 99th percentile). Flags do not remove lines.']}
    stats=[]
    for c in ('Quantity','UnitPrice','Revenue'):
        s=valid[c].astype(float); stats.append({'field':c,'count':len(s),'mean':round(float(s.mean()),2),'min':float(s.min()),'median':round(float(s.median()),2),'max':float(s.max()),'std':round(float(s.std(ddof=0)),2)})
    profile={'source':source,'input_rows':n_input,'input_columns':len(original_columns),'retained_rows':len(valid),'fields':original_columns,
             'input_types':original_types,'cleaned_types':{str(k):str(v) for k,v in valid.dtypes.items()},'stats':stats,
             'date_start':str(valid.InvoiceDate.min().date()),'date_end':str(valid.InvoiceDate.max().date()),'unique_products':int(valid.StockCode.nunique()),'unique_countries':int(valid.Country.nunique())}
    return RetailDataset(valid,audit,profile,source)

def load_dataset(data: bytes, filename: str, *, deduplicate: bool=False, day_first: bool=False) -> RetailDataset:
    return prepare(load_table(data,filename),deduplicate=deduplicate,day_first=day_first,source=Path(filename).name)

def demo_dataset(**kwargs) -> RetailDataset:
    p=Path(__file__).with_name('demo.csv')
    return load_dataset(p.read_bytes(),p.name,**kwargs)

def filter_data(ds: RetailDataset, filters: dict | None=None) -> pd.DataFrame:
    f=filters or {}; d=ds.data
    if f.get('countries'):
        values={str(v).casefold() for v in f['countries']}; d=d[d.Country.str.casefold().isin(values)]
    if f.get('products'):
        vals={str(v).casefold() for v in f['products']}; d=d[d.StockCode.str.casefold().isin(vals)|d.Description.str.casefold().isin(vals)]
    if f.get('start'): d=d[d.InvoiceDate>=pd.Timestamp(f['start'])]
    if f.get('end'): d=d[d.InvoiceDate<pd.Timestamp(f['end'])+pd.Timedelta(days=1)]
    if f.get('line_type'): d=d[d.Type==f['line_type']]
    return d

def metric_value(d: pd.DataFrame, metric: str) -> float | int:
    if metric=='net_revenue': return round(float(d.Revenue.sum()),2)
    if metric=='gross_sales': return round(float(d.loc[d.Type=='Sale','Revenue'].sum()),2)
    if metric=='return_revenue': return round(float(d.loc[d.Type=='Return','Revenue'].sum()),2)
    if metric=='units': return round(float(d.Quantity.sum()),2)
    if metric=='invoices': return int(d.InvoiceNo.nunique())
    if metric=='return_lines': return int(d.Type.eq('Return').sum())
    raise DataError('Unsupported metric.')

def kpis(d: pd.DataFrame) -> dict:
    return {'net_revenue':metric_value(d,'net_revenue'),'gross_sales':metric_value(d,'gross_sales'),
            'return_revenue':metric_value(d,'return_revenue'),'adjustment_revenue':round(float(d.loc[d.Type=='Adjustment','Revenue'].sum()),2),
            'invoices':int(d.InvoiceNo.nunique()),'customers':int(d.CustomerID.nunique()),'return_lines':int(d.Type.eq('Return').sum()),
            'cancelled_lines':int(d.Cancellation.sum()),'rows':len(d)}

def grouped(d: pd.DataFrame, dimension: str, metric: str, limit: int=10) -> list[dict]:
    if dimension=='product':
        group=d.groupby('StockCode',sort=True,dropna=False); label='product'
        values=[{'stock_code':str(k),label:str(v.Description.iloc[0]),metric:metric_value(v,metric)} for k,v in group]
    elif dimension=='country':
        values=[{'country':str(k),metric:metric_value(v,metric)} for k,v in d.groupby('Country',sort=True,dropna=False)]
    elif dimension=='month':
        # Include only months represented by valid retained rows; no invented zero-activity months.
        return [{'month':str(k),metric:metric_value(v,metric)} for k,v in d.groupby(d.InvoiceDate.dt.to_period('M'),sort=True)]
    else: raise DataError('Unsupported grouping dimension.')
    return sorted(values,key=lambda x:(-x[metric],str(x.get('stock_code',x.get('country','')))))[:limit]

def compare_months(d: pd.DataFrame, periods: list[str], metric: str) -> dict:
    if len(periods)!=2 or periods[0]==periods[1]: raise DataError('Select two different YYYY-MM periods.')
    a,b=periods; rows=[]
    for m in (a,b):
        selected=d[d.InvoiceDate.dt.strftime('%Y-%m')==m]
        rows.append({'month':m,'rows':len(selected),metric:metric_value(selected,metric) if len(selected) else None})
    x,y=[r[metric] for r in rows]; delta=round(y-x,2) if x is not None and y is not None else None
    return {'rows':rows,'absolute_change':delta,'percent_change':round(100*delta/abs(x),2) if delta is not None and x else None,
            'note':'Change is second period minus first; percentage uses the absolute first-period value. Missing periods are not treated as zero.'}
