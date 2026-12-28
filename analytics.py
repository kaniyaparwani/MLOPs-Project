"""Allowlisted tools; each result has explicit scope, evidence, and chart metadata."""
from __future__ import annotations
from retail import RetailDataset, DataError, METRICS, MONEY, filter_data, metric_value, kpis, grouped, compare_months, records
import pandas as pd
import numpy as np

TOOL_NAMES={'profile','quality','revenue','products','countries','monthly','compare_months','transactions','forecast','segments','anomalies'}
ML_TOOLS={'forecast','segments','anomalies'}

def _value(v, metric):
    if v is None: return 'unavailable'
    if metric in MONEY: return f'£{v:,.2f}'
    return f'{v:,.2f}'.rstrip('0').rstrip('.') if isinstance(v,float) else f'{v:,}'

def scope_text(f):
    if not f: return 'All retained transactions'
    parts=[]
    for key,label in [('countries','Country'),('products','Product')]:
        if f.get(key): parts.append(label+': '+', '.join(map(str,f[key])))
    if f.get('start') or f.get('end'): parts.append('Date: '+str(f.get('start','any'))+' to '+str(f.get('end','any'))+' (inclusive)')
    if f.get('line_type'): parts.append('Line type: '+f['line_type'])
    return '; '.join(parts) or 'All retained transactions'

def result(tool, title, rows, explanation, *, metric=None, scope='All retained transactions', chart=None, meta=None):
    return {'tool':tool,'title':title,'rows':rows,'explanation':explanation,'metric':metric,
            'definition':METRICS.get(metric,''),'scope':scope,'chart':chart,'meta':meta or {}}

def run_tool(ds: RetailDataset, step: dict) -> dict:
    tool=step['tool']; metric=step.get('metric','net_revenue'); filters=step.get('filters',{}); scope=scope_text(filters)
    if tool not in TOOL_NAMES: raise DataError('Tool is not approved.')
    if tool=='profile':
        p=ds.profile
        rows=[{'field':c,'input_type':p['input_types'].get(c,'—'),'cleaned_type':p['cleaned_types'].get(c,'—')} for c in p['fields']]
        return result(tool,'Dataset profile',rows,f"{p['input_rows']:,} input rows, {p['input_columns']} input fields; {p['retained_rows']:,} rows retained. Coverage {p['date_start']} to {p['date_end']}.",meta={'statistics':p['stats']})
    if tool=='quality':
        a=ds.audit; rows=[{'check':'Input rows','count':a['input_rows']},{'check':'Duplicate rows detected','count':a['duplicates_detected']},{'check':'Duplicates removed','count':a['duplicates_removed']},{'check':'Invalid rows removed','count':a['invalid_rows_removed']},{'check':'Retained rows','count':a['retained_rows']},{'check':'Missing CustomerID (retained)','count':a['missing_customer_ids']},{'check':'Cancellation invoice lines','count':a['cancelled_invoice_lines']},{'check':'Unusual quantity lines','count':a['unusual_quantity_lines']},{'check':'Unusual price lines','count':a['unusual_price_lines']}]
        rows.extend({'check':'Missing or invalid '+k,'count':v} for k,v in a['missing_or_invalid_critical'].items())
        rows.extend({'check':'Input missing '+k,'count':v} for k,v in a['raw_missing'].items())
        return result(tool,'Data quality and cleaning audit',rows,f"{a['duplicates_detected']:,} duplicate rows detected; {a['invalid_rows_removed']:,} invalid rows removed; {a['missing_customer_ids']:,} retained lines have missing CustomerID.",scope='Entire uploaded dataset',meta={'rules':a['rules']})
    d=filter_data(ds,filters)
    if not len(d): raise DataError('No retained transactions match the requested filters.')
    if tool=='revenue':
        info=kpis(d); val=metric_value(d,metric)
        rows=[{'metric':k,'value':v} for k,v in info.items()]
        if metric not in info: rows.insert(0,{'metric':metric,'value':val})
        detail=f"{metric.replace('_',' ').title()}: {_value(val,metric)} across {len(d):,} matching lines."
        return result(tool,'Revenue and sales KPIs',rows,detail,metric=metric,scope=scope,meta={'row_count':len(d),'selected_value':val})
    if tool in {'products','countries','monthly'}:
        dimension={'products':'product','countries':'country','monthly':'month'}[tool]
        rows=grouped(d,dimension,metric,step.get('limit',10)); key={'products':'product','countries':'country','monthly':'month'}[tool]
        if not rows: raise DataError('The selected grouping returned no data.')
        if tool=='monthly':
            detail=f"{len(rows)} represented month(s). Highest: {max(rows,key=lambda r:r[metric])[key]} ({_value(max(r[metric] for r in rows),metric)}). The first and last months may be partial."
        else:
            detail=f"Showing {len(rows)} result(s), ranked by {metric.replace('_',' ')}. Highest: {rows[0][key]} ({_value(rows[0][metric],metric)})."
        chart={'type':'line' if tool=='monthly' else 'bar','label':key,'value':metric}
        return result(tool,{'products':'Product ranking','countries':'Country ranking','monthly':'Monthly trend'}[tool],rows,detail,metric=metric,scope=scope,chart=chart,meta={'row_count':len(d)})
    if tool=='compare_months':
        computed=compare_months(d,step.get('periods',[]),metric); rows=computed['rows']; x,y=rows; delta=computed['absolute_change']; percent=computed['percent_change']
        if delta is None:
            detail='One or both requested months have no matching transactions. A change cannot be calculated.'
        else:
            detail=f"{x['month']}: {_value(x[metric],metric)}; {y['month']}: {_value(y[metric],metric)}. Change: {_value(delta,metric)}"+(f' ({percent:+.2f}%).' if percent is not None else '; percentage unavailable because baseline is zero.')
        for r in rows:
            p=pd.Period(r['month'],freq='M')
            if (ds.start.normalize()>p.start_time.normalize() and ds.start.to_period('M')==p) or (ds.end.normalize()<p.end_time.normalize() and ds.end.to_period('M')==p):
                detail+=' Dataset boundary makes '+r['month']+' potentially incomplete; compare with caution.'
        return result(tool,'Month-to-month comparison',rows,detail,metric=metric,scope=scope,chart={'type':'bar','label':'month','value':metric},meta={k:v for k,v in computed.items() if k!='rows'})
    if tool=='transactions':
        flagged=step.get('flag','returns'); subset={'returns':d.Type.eq('Return'),'cancellations':d.Cancellation,'unusual_quantity':d.UnusualQuantity,'unusual_price':d.UnusualPrice,'adjustments':d.Type.eq('Adjustment')}[flagged]
        selected=d[subset]; total=len(selected)
        # Show no raw CustomerID: the result may subsequently be summarized by the LLM.
        rows=records(selected[['InvoiceNo','StockCode','Description','Quantity','UnitPrice','Revenue','InvoiceDate','Country','Type']],min(int(step.get('limit',10)),50))
        return result(tool,flagged.replace('_',' ').title()+' review',rows,f'{total:,} matching line(s); showing up to {min(int(step.get("limit",10)),50)} records. Flags are not proof of an error or fraud.',scope=scope,meta={'matching_lines':total,'shown_lines':len(rows),'sensitive':True})
    if tool in ML_TOOLS:
        try:
            from ml_extensions import ml_report
            output=ml_report(tool,d)
        except ImportError as e: raise DataError('Optional ML extensions require scikit-learn. Install requirements-ml.txt, or ask a core retail-analysis question.') from e
        return result(tool,output['title'],output['rows'],output['explanation'],scope=scope,chart=output.get('chart'),meta={'experimental':True,**output.get('meta',{})})
    raise DataError('Unsupported tool.')

def verify_result(ds: RetailDataset, step: dict, output: dict) -> None:
    """Independent structural and selected numerical checks before returning a tool result."""
    if output.get('tool')!=step['tool'] or not isinstance(output.get('rows'),list) or not isinstance(output.get('explanation'),str): raise DataError('Invalid tool result structure.')
    metric=step.get('metric','net_revenue'); tool=step['tool']; rows=output['rows']
    if tool in {'revenue','products','countries','monthly','compare_months'}:
        d=filter_data(ds,step.get('filters',{}))
        if tool=='revenue':
            expected=metric_value(d,metric); actual=output['meta']['selected_value']
            if not np.isclose(expected,actual,atol=.01,rtol=0): raise DataError('Revenue reconciliation failed.')
        elif tool=='monthly':
            if not rows or any(not isinstance(r.get(metric),(int,float)) or not np.isfinite(r[metric]) for r in rows): raise DataError('Monthly result is invalid.')
            if metric!='invoices' and not np.isclose(sum(r[metric] for r in rows),metric_value(d,metric),atol=max(.02,len(rows)*.01),rtol=0): raise DataError('Monthly revenue reconciliation failed.')
        elif tool in {'products','countries'}:
            if not rows or len(rows)>step.get('limit',10) or any(not np.isfinite(r[metric]) for r in rows): raise DataError('Ranking output is invalid.')
            if any(rows[i][metric]<rows[i+1][metric] for i in range(len(rows)-1)): raise DataError('Ranking is not descending.')
        elif len(rows)!=2: raise DataError('A comparison must include exactly two periods.')
    elif tool=='quality':
        a=ds.audit
        if a['input_rows']!=a['duplicates_removed']+a['invalid_rows_removed']+a['retained_rows']: raise DataError('Data-quality counts do not reconcile.')
    if output.get('chart'):
        cfg=output['chart'];
        if any(cfg['label'] not in r or cfg['value'] not in r for r in rows): raise DataError('Chart output fields missing.')
