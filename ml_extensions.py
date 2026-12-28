"""Optional, explicitly experimental ML extension preserved from the previous project."""
from retail import DataError,records
import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestRegressor,IsolationForest
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler

def _daily(d): return d.resample('D',on='InvoiceDate').Revenue.sum()

def ml_report(tool,d):
    if tool=='forecast':
        y=_daily(d)
        if len(y)<84 or int((y!=0).sum())<28: raise DataError('Forecast needs at least 84 calendar days and 28 active days.')
        x=pd.DataFrame({str(n):y.rolling(n).sum() for n in [7,14,28]}).dropna(); target=y.rolling(28).sum().shift(-28); cut=y.index[-29]
        models={'Linear Regression':LinearRegression(),'Random Forest':RandomForestRegressor(n_estimators=80,random_state=42,n_jobs=1)}
        def fit(date,model):
            train=x.loc[:date-pd.Timedelta(days=28)]; train=train[target.loc[train.index].notna()]
            if len(train)<2: raise DataError('Not enough complete historical forecast training windows.')
            return float(model.fit(train,target.loc[train.index]).predict(x.loc[[date]])[0])
        estimates={k:fit(cut,m) for k,m in models.items()}; estimates['Persistence']=float(x.at[cut,'28'])
        actual=float(target.at[cut]); best=min(estimates,key=lambda k:abs(estimates[k]-actual)); pred=fit(y.index[-1],models[best]) if best in models else float(x.iloc[-1]['28'])
        rows=[{'model':k,'validation_estimate':round(v,2),'actual':round(actual,2),'absolute_error':round(abs(v-actual),2),'next_28_days':round(pred,2) if k==best else None} for k,v in estimates.items()]
        return {'title':'Experimental 28-day forecast','rows':rows,'explanation':f'Selected {best}; validation absolute error £{abs(estimates[best]-actual):,.2f}. Experimental next 28-day estimate: £{pred:,.2f}. One trailing validation block is not sufficient to establish production reliability.','chart':{'type':'bar','label':'model','value':'absolute_error'},'meta':{'validation_cutoff':str(cut.date()),'selected_model':best}}
    if tool=='segments':
        a=d[(d.Type=='Sale')&(d.Revenue>0)].groupby('CustomerID').agg(Last=('InvoiceDate','max'),Orders=('InvoiceNo','nunique'),Spend=('Revenue','sum'))
        a['Days since purchase']=(d.InvoiceDate.max()-a.pop('Last')).dt.days
        if len(a.drop_duplicates())<3: raise DataError('Segmentation needs three distinct identified-customer profiles.')
        a['Group']=KMeans(n_clusters=3,n_init=10,random_state=42).fit_predict(StandardScaler().fit_transform(np.log1p(a)))
        frame=a.groupby('Group').agg(customers=('Orders','size'),mean_orders=('Orders','mean'),mean_spend=('Spend','mean'),mean_recency_days=('Days since purchase','mean')).round(2).reset_index().rename(columns={'Group':'cluster'})
        return {'title':'Experimental KMeans segments','rows':records(frame),'explanation':f'{len(a)} identified positive-sale customers grouped into three exploratory clusters; cluster IDs are arbitrary and are not verified customer classes.','chart':{'type':'bar','label':'cluster','value':'customers'}}
    if tool=='anomalies':
        a=_daily(d).to_frame()
        if len(a)<14: raise DataError('Anomaly detection needs 14 calendar days.')
        a['score']=-IsolationForest(random_state=42,n_jobs=1).fit(a[['Revenue']]).score_samples(a[['Revenue']]); a=a.nlargest(10,'score').round(4).reset_index(); a['InvoiceDate']=a.InvoiceDate.dt.strftime('%Y-%m-%d')
        return {'title':'Experimental unusual days','rows':records(a),'explanation':'Isolation Forest ranked daily revenue for review. Anomaly scores are not evidence of fraud or confirmed errors.','chart':{'type':'bar','label':'InvoiceDate','value':'score'}}
    raise DataError('Unknown optional ML tool.')
