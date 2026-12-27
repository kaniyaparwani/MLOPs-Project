import os,io
import pandas as pd
import streamlit as st
from agent import run
from retail import clean,tools

st.set_page_config(page_title='Autonomous Data Analysis System',layout='wide')
st.title('Autonomous Data Analysis System')
st.caption('Retail analytics  /  Net sales include returns and adjustments · GBP')
f=st.sidebar.file_uploader('Retail transactions',type=['xlsx','csv'])
dedup=st.sidebar.checkbox('Remove duplicate lines')
use=st.sidebar.checkbox('Enable Gemini')
key=None
model='gemini-2.5-flash'
if use:
    st.sidebar.caption('Sends your question and selected report tables to Google.')
    key=os.getenv('GEMINI_API_KEY') or st.sidebar.text_input('Gemini API key',type='password')
    model=st.sidebar.text_input('Model',os.getenv('GEMINI_MODEL',model))
    if not key: st.sidebar.warning('Local mode active')
@st.cache_data(max_entries=2)
def load(blob,excel,remove):
    read=pd.read_excel if excel else pd.read_csv
    return clean(read(io.BytesIO(blob),dtype={'StockCode':str,'InvoiceNo':str}),remove)
if f is None:
    st.info('Upload Online Retail.xlsx in the sidebar or try the included sample.')
    if not st.checkbox('Use demo data'): st.stop()
    blob=open('demo.csv','rb').read()
else: blob=f.getvalue()
try:
    d,a=load(blob,bool(f and f.name.lower().endswith('.xlsx')),dedup)
except Exception as e:
    st.error(str(e))
    st.stop()
st.caption(f'{d.InvoiceDate.min():%d %b %Y} – {d.InvoiceDate.max():%d %b %Y} · First and last months may be incomplete')
for col,(label,val) in zip(st.columns(4),[('Net revenue',f'£{d.Revenue.sum():,.2f}'),('Invoices',f'{d.InvoiceNo.nunique():,}'),('Known customers',f'{d.CustomerID.nunique():,}'),('Return lines',f'{(d.Type=="Return").sum():,}')]):
    col.metric(label,val)
tab,agent,quality=st.tabs(['Overview','Ask the analyst','Data quality'])
with tab:
    st.subheader('Monthly net revenue')
    st.line_chart(tools['monthly'](d),color='#098579')
    for col,k in zip(st.columns(2),['products','countries']):
        col.subheader('Top '+k)
        col.dataframe(tools[k](d))
with quality:
    st.json(a)
    st.dataframe(d.head(100))
    st.text(d.dtypes.to_string())
    if st.checkbox('Prepare cleaned CSV'):
        st.download_button('Download CSV',d.to_csv(index=False).encode('utf-8-sig'),'cleaned.csv')
with agent:
    st.caption('Available across the full dataset · summary, top products, countries, monthly trends, customer segments, unusual days and a 28-day forecast')
    q=st.text_input('Business question','Show top products and forecast sales')
    if st.button('Run analysis',type='primary') and q.strip():
        with st.spinner('Running tools…'):
            result=run(d,q,key,model)
        st.write(result['answer'])
        with st.expander('Execution log'): st.write(result['trace'])
        report=[q,result['answer']]
        for name,t in result['results'].items():
            st.subheader(name.title())
            st.dataframe(t)
            report.extend([name,t.to_string()])
            if name=='forecast': st.caption('Only the winner has a projection. Selected on one historical 28-day window. Missing dates count as zero. Treat as experimental.')
            if name=='anomalies': st.caption('Highest anomaly scores by daily net revenue. Review before drawing conclusions.')
            if name=='segments': st.caption('Groups use purchase recency, invoice count and spend. Anonymous purchases excluded.')
        st.download_button('Download analysis','\n\n'.join(report),'analysis.txt')
