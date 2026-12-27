import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler

cols='InvoiceNo StockCode Description Quantity InvoiceDate UnitPrice CustomerID Country'.split()

def clean(raw,dedup=False):
    raw=raw.rename(columns=lambda c:str(c).strip())
    missing=set(cols)-set(raw)
    if missing: raise ValueError('Missing columns '+', '.join(sorted(missing)))
    d=raw[cols].copy()
    for c in ['InvoiceNo','StockCode','Description','Country','CustomerID']:
        d[c]=d[c].astype('string').str.strip().replace('',pd.NA)
    d.InvoiceDate=pd.to_datetime(d.InvoiceDate,errors='coerce',format='mixed')
    for c in ['Quantity','UnitPrice']:
        d[c]=pd.to_numeric(d[c],errors='coerce').replace([np.inf,-np.inf],np.nan)
    audit={'Rows':len(d),'Duplicates':int(d.duplicated().sum()),'Missing or invalid':d.isna().sum().to_dict()}
    if dedup: d=d.drop_duplicates().copy()
    d=d.dropna(subset=['InvoiceDate','Quantity','UnitPrice','InvoiceNo','StockCode']).copy()
    if d.empty: raise ValueError('No valid transactions')
    d.Country=d.Country.fillna('Unknown')
    d['Revenue']=d.Quantity*d.UnitPrice
    d['Type']=np.select([d.UnitPrice<0,d.InvoiceNo.str.upper().str.startswith('C').to_numpy(bool)|(d.Quantity<0)],['Adjustment','Return'],'Sale')
    audit.update({'Retained':len(d),'Excluded':len(raw)-len(d),'Line types':d.Type.value_counts().to_dict()})
    return d,audit

def daily(d):
    return d.resample('D',on='InvoiceDate').Revenue.sum()

def forecast(d):
    y=daily(d)
    if len(y)<84 or (y!=0).sum()<28: raise ValueError('Need 84 calendar days and 28 active days')
    # Direct 28-day total from trailing windows, with a held-out final period
    x=pd.DataFrame({str(n):y.rolling(n).sum() for n in [7,14,28]}).dropna()
    target=y.rolling(28).sum().shift(-28)
    def fit(cut,model):
        train=x.loc[:cut-pd.Timedelta(days=28)]
        return model.fit(train,target.loc[train.index]).predict(x.loc[[cut]])[0]
    cut=y.index[-29]
    models={'Linear':LinearRegression(),'Forest':RandomForestRegressor(n_estimators=80,random_state=42)}
    estimates={k:fit(cut,m) for k,m in models.items()}
    estimates['Repeat last 28 days']=x.at[cut,'28']
    errors={k:abs(v-target.at[cut]) for k,v in estimates.items()}
    best=min(errors,key=errors.get)
    pred=fit(y.index[-1],models[best]) if best in models else x.iloc[-1]['28']
    return pd.DataFrame({'Validation estimate':estimates,'Absolute error':errors,'Actual':target.at[cut],'Next 28 days':{k:pred if k==best else np.nan for k in estimates}}).round(2)

def segments(d):
    a=d[(d.Type=='Sale')&(d.Revenue>0)].groupby('CustomerID').agg(Last=('InvoiceDate','max'),Orders=('InvoiceNo','nunique'),Spend=('Revenue','sum'))
    a['Days since purchase']=(d.InvoiceDate.max()-a.pop('Last')).dt.days
    if len(a.drop_duplicates())<3: raise ValueError('Need three distinct customer profiles')
    a['Group']=KMeans(3,n_init=10,random_state=42).fit_predict(StandardScaler().fit_transform(np.log1p(a)))
    return a.groupby('Group').agg(Customers=('Orders','size'),MeanOrders=('Orders','mean'),MeanSpend=('Spend','mean'),MeanDays=('Days since purchase','mean')).round(2)

def anomalies(d):
    a=daily(d).to_frame()
    if len(a)<14: raise ValueError('Need 14 calendar days')
    a['Score']=-IsolationForest(random_state=42).fit(a).score_samples(a)
    return a.nlargest(10,'Score').round(4)

def summary(d):
    return d.groupby('Type').Revenue.agg(['size','sum']).round(2)

tools={'summary':summary,'products':lambda d:d.groupby('StockCode').agg(Product=('Description','first'),Revenue=('Revenue','sum')).nlargest(10,'Revenue').round(2),
'countries':lambda d:d.groupby('Country').Revenue.sum().nlargest(10).round(2).to_frame(),
'monthly':lambda d:d.groupby(d.InvoiceDate.dt.strftime('%Y-%m')).Revenue.sum().round(2).to_frame(),
'forecast':forecast,'segments':segments,'anomalies':anomalies}
