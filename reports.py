"""Shared reporting payloads and safe downloadable ZIP/CSV/HTML."""
from __future__ import annotations
import io,zipfile,json,html,base64
import pandas as pd
from retail import records,kpis,grouped,METRICS
from charts import chart_bytes

def _safe_csv(df):
    df=df.copy()
    # Prevent spreadsheet formula execution on untrusted text cells.
    for col in df.columns:
        if pd.api.types.is_string_dtype(df[col].dtype):
            df[col]=df[col].map(lambda v: "'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@','\t','\r','\n')) else v)
    return df.to_csv(index=False).encode('utf-8-sig')

def cleaned_csv(ds): return _safe_csv(ds.data)

def dashboard(ds):
    data=ds.data
    preview=records(data.head(15).drop(columns=['CustomerID']))
    return {'profile':ds.profile,'audit':ds.audit,'kpis':kpis(data),'preview':preview,'metrics':METRICS,
            'products':grouped(data,'product','net_revenue',10),'countries':grouped(data,'country','net_revenue',10),'monthly':grouped(data,'month','net_revenue')}

def with_charts(run_result):
    out={**run_result,'results':[]}
    for r in run_result['results']:
        copy=dict(r); chart=chart_bytes(r)
        if chart: copy['chart_data']={'mime':chart[0],'base64':base64.b64encode(chart[1]).decode('ascii'),'extension':chart[2]}
        out['results'].append(copy)
    return out

def report_zip(ds,run_result):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('report.json',json.dumps(run_result,ensure_ascii=False,indent=2,allow_nan=False)); z.writestr('data_quality.json',json.dumps(ds.audit,ensure_ascii=False,indent=2)); z.writestr('dataset_profile.json',json.dumps(ds.profile,ensure_ascii=False,indent=2)); z.writestr('verified_summary.txt',run_result['answer']+ ('\n\nOptional AI note: '+run_result['model_note'] if run_result.get('model_note') else ''))
        body=['<h1>Autonomous Retail Data Analyst</h1>',f'<p>Run {html.escape(run_result["run_id"])} · {html.escape(run_result["status"])}</p>', '<pre>'+html.escape(run_result['answer'])+'</pre>']
        for i,r in enumerate(run_result['results'],1):
            name=f'{i:02d}_{r["tool"]}'; frame=pd.DataFrame(r['rows']); z.writestr(name+'.csv',_safe_csv(frame)); body.append('<h2>'+html.escape(r['title'])+'</h2><p>'+html.escape(r['scope'])+'</p>');body.append(frame.to_html(index=False,escape=True) if not frame.empty else '<p>No matching rows to display.</p>')
            chart=chart_bytes(r)
            if chart:
                fn=name+'.'+chart[2];z.writestr(fn,chart[1]);body.append(f'<img src="{fn}" alt="Verified result chart" style="max-width:100%">')
        z.writestr('report.html','<!doctype html><html><meta charset="utf-8"><title>Retail report</title><style>body{font:16px Arial;max-width:1100px;margin:32px auto;padding:20px;color:#24354a}pre{white-space:pre-wrap}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccd5df;padding:7px;text-align:left}th{background:#e8f1f5}</style>'+'\n'.join(body)+'</html>')
    return buf.getvalue()
