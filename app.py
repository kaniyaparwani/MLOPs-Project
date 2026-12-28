"""Full proposal interface. Run: python -m streamlit run app.py."""
from __future__ import annotations
import os
import pandas as pd
import streamlit as st
from retail import DataError,demo_dataset,load_dataset
from agent import run
from analytics import run_tool
from charts import chart_bytes
from reports import dashboard,cleaned_csv,report_zip
from runlog import event

st.set_page_config(page_title='Autonomous Retail Data Analyst',page_icon='📊',layout='wide')
st.title('Autonomous Retail Data Analyst')
st.caption('Validated retail data · Deterministic calculations · Agent-directed tools · GBP assumed')
if 'dataset' not in st.session_state:
    st.session_state.dataset=None;st.session_state.latest=None;event('app_startup',backend='Streamlit')

def show_error(e): st.error(str(e) if isinstance(e,DataError) else 'The request could not be completed. Please check the dataset and try again.')
def frame(rows):
    if rows: st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
    else: st.info('No matching rows.')
def metrics(items):
    for col,(label,value) in zip(st.columns(len(items)),items): col.metric(label,value)
def chart(r):
    c=chart_bytes(r)
    if c:
        if c[0]=='image/png': st.image(c[1],use_container_width=True)
        else: st.download_button('Download SVG chart',c[1],file_name=r['tool']+'.svg',mime=c[0],key='chart_'+r['tool']+'_'+str(len(r['rows'])))
def load_demo():
    return demo_dataset(deduplicate=dedup,day_first=day_first)

with st.sidebar:
    st.header('Dataset')
    upload=st.file_uploader('Retail transactions',type=['csv','xlsx'])
    dedup=st.checkbox('Remove normalized duplicates');day_first=st.checkbox('Parse dates day-first')
    load=st.button('Validate uploaded file',type='primary');demo=st.button('Load sample data')
    st.divider();st.header('Agent settings');use_gemini=st.checkbox('Enable Gemini')
    key=None;model='gemini-2.5-flash'
    if use_gemini:
        st.caption('Opt-in: sends question, local plan, and limited aggregates; no raw transaction rows or customer IDs.')
        key=st.text_input('API key (or GEMINI_API_KEY env)',type='password');model=st.text_input('Model',value=os.getenv('GEMINI_MODEL','gemini-2.5-flash'))
    allow_ml=st.checkbox('Experimental ML extensions',help='Outside the original proposal; optional forecast, customer segmentation and anomaly scoring.')
    st.caption('No key is required for local intent routing.')
if load or demo:
    try:
        if load and not upload: raise DataError('Choose a CSV or XLSX file first.')
        with st.spinner('Validating and cleaning transaction data…'):
            ds=load_demo() if demo else load_dataset(upload.getvalue(),upload.name,deduplicate=dedup,day_first=day_first)
        st.session_state.dataset=ds;st.session_state.latest=None;event('file_validated',row_count=len(ds.data),duplicates_removed=ds.audit['duplicates_removed'],invalid_rows_removed=ds.audit['invalid_rows_removed']);st.success(f'Loaded {len(ds.data):,} valid transactions.')
    except Exception as e: event('file_validation_failed',error_type=type(e).__name__);show_error(e)

tabs=st.tabs(['Home / Upload','Data Overview','Data Quality','Sales Analysis','Ask the Agent','Agent Activity','Download Results'])
ds=st.session_state.dataset
with tabs[0]:
    st.header('Analyze your retail data')
    st.write('Upload a supported file or load the included synthetic demo. Ask natural-language questions about revenue, products, countries, monthly trends, quality, returns and cancellations.')
    st.code('InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice, CustomerID, Country',language=None)
    st.caption('UCI Online Retail: https://archive.ics.uci.edu/dataset/352/online-retail · CC BY 4.0. Download the original workbook separately.')
    if ds: st.success(f'{ds.source} — {len(ds.data):,} retained rows; {ds.start.date()} to {ds.end.date()}.')
if not ds:
    for tab in tabs[1:]:
        with tab:st.info('Load a dataset in the sidebar first.')
    st.stop()
info=dashboard(ds);p=info['profile'];a=info['audit'];k=info['kpis']
with tabs[1]:
    metrics([('Input rows',f"{p['input_rows']:,}"),('Retained rows',f"{p['retained_rows']:,}"),('Input fields',p['input_columns']),('Products',p['unique_products'])]);st.subheader('Preview (customer identifiers hidden)');frame(info['preview']);st.subheader('Field types');frame([{'field':x,'input_type':p['input_types'].get(x),'cleaned_type':p['cleaned_types'].get(x)} for x in p['fields']]);st.subheader('Descriptive statistics');frame(p['stats'])
with tabs[2]:
    metrics([('Duplicates detected',a['duplicates_detected']),('Duplicates removed',a['duplicates_removed']),('Invalid rows removed',a['invalid_rows_removed']),('Missing customer IDs',a['missing_customer_ids'])]);st.subheader('Validation and flags');frame(run_tool(ds,{'tool':'quality'})['rows']);st.subheader('Cleaning rules');
    for rule in a['rules']:st.write('• '+rule)
with tabs[3]:
    metrics([('Net revenue',f"£{k['net_revenue']:,.2f}"),('Gross sales',f"£{k['gross_sales']:,.2f}"),('Signed returns',f"£{k['return_revenue']:,.2f}"),('Invoices',f"{k['invoices']:,}")]);st.caption('Signed revenue includes returns/adjustments; the first and last calendar periods may be partial.');
    chart(run_tool(ds,{'tool':'monthly','metric':'net_revenue','limit':10}));frame(info['monthly']);left,right=st.columns(2)
    with left:st.subheader('Top products');frame(info['products'])
    with right:st.subheader('Top countries');frame(info['countries'])
with tabs[4]:
    st.header('Ask the agent');st.caption('Examples: top five products by revenue; compare countries; compare with previous month; missing CustomerID; unusual quantities.')
    q=st.text_area('Business question',max_chars=800,placeholder='Show monthly net revenue and top five products',height=100)
    if st.button('Run analysis',type='primary'):
        if not q.strip():st.warning('Enter a business question.')
        else:
            try:
                previous=st.session_state.latest['plan'] if st.session_state.latest and st.session_state.latest['results'] else None
                with st.spinner('Planning, executing and checking results…'):
                    st.session_state.latest=run(ds,q,key=key,model=model,use_gemini=use_gemini,allow_ml=allow_ml,previous=previous)
            except Exception as e:show_error(e)
    latest=st.session_state.latest
    if latest:
        st.write(f"**{latest['status'].replace('_',' ').title()}** — {latest['backend']} / {latest['mode']}");st.text(latest['answer'])
        if latest['model_note']:st.info('Optional AI interpretation: '+latest['model_note'])
        for r in latest['results']:
            st.subheader(r['title']);st.caption(r['scope']+' · '+r['definition']);st.write(r['explanation']);frame(r['rows']);
            if r['meta'].get('statistics'):frame(r['meta']['statistics'])
            chart(r)
with tabs[5]:
    latest=st.session_state.latest
    if latest:
        st.write('Run ID: '+latest['run_id']);st.subheader('Approved plan');st.json(latest['plan']);st.subheader('Execution trace');frame(latest['trace'])
    else:st.info('Run an analysis to see its workflow.')
with tabs[6]:
    st.download_button('Download cleaned CSV',cleaned_csv(ds),'cleaned_retail.csv','text/csv')
    if st.session_state.latest:st.download_button('Download verified report ZIP',report_zip(ds,st.session_state.latest),'retail_analysis_report.zip','application/zip')
    else:st.info('Run an analysis to export the full report, charts, tables and quality audit.')
