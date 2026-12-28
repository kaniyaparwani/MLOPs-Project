import io,json,zipfile,unittest,importlib.util
import pandas as pd
from retail import COLUMNS,DataError,load_dataset,prepare,demo_dataset,kpis,metric_value,grouped,compare_months,filter_data
from planner import local_plan,validate_plan,PlanningError
from analytics import run_tool,verify_result
from agent import run
from reports import dashboard,report_zip,cleaned_csv,with_charts
from charts import chart_bytes

def fixture():
    return pd.DataFrame([
        ['001','A','Tea',2,'2025-01-01',10,'0001','France'],
        ['002','B','Coffee',3,'2025-01-15',5,'0002','UK'],
        ['C003','A','Tea',-1,'2025-01-20',10,'0001','France'],
        ['004','A','Tea',1,'2025-02-01',20,'','France'],
        ['005','B','Coffee',1,'2025-02-02',-3,'0002','UK'],
        ['006','B','Coffee','bad','2025-02-03',3,'0002','UK'],
        ['007','C','=danger',1,'invalid',4,'0003','UK'],
        ['001','A','Tea',2,'2025-01-01',10,'0001','France'],
        ['008','C','=SUM(1,1)',0,'2025-02-03',0,'0003','UK'],
    ],columns=COLUMNS)

class DataTests(unittest.TestCase):
    def setUp(self):self.raw=fixture();self.ds=prepare(self.raw,deduplicate=True)
    def test_audit_reconciles(self):
        a=self.ds.audit;self.assertEqual((a['input_rows'],a['duplicates_detected'],a['duplicates_removed'],a['invalid_rows_removed'],a['retained_rows']),(9,1,1,2,6));self.assertEqual(a['missing_customer_ids'],1)
    def test_signed_revenue(self):
        self.assertEqual(kpis(self.ds.data)['net_revenue'],42);self.assertEqual(metric_value(self.ds.data,'gross_sales'),55);self.assertEqual(metric_value(self.ds.data,'return_revenue'),-10);self.assertEqual(kpis(self.ds.data)['adjustment_revenue'],-3)
    def test_duplicates_opt_in(self): self.assertEqual(kpis(prepare(self.raw).data)['net_revenue'],62)
    def test_cancellation_priority(self):
        f=fixture().iloc[:1].copy();f.InvoiceNo='C001';f.Quantity=1;f.UnitPrice=-2;d=prepare(f).data;self.assertEqual(str(d.Type.iloc[0]),'Adjustment');self.assertTrue(d.Cancellation.iloc[0])
    def test_csv(self):
        d=load_dataset(self.raw.to_csv(index=False).encode(),'retail.csv',deduplicate=True);self.assertEqual(kpis(d.data)['net_revenue'],42);self.assertEqual(str(d.data.InvoiceNo.iloc[0]),'001')
    def test_excel(self):
        b=io.BytesIO();self.raw.to_excel(b,index=False,engine='openpyxl');d=load_dataset(b.getvalue(),'retail.xlsx',deduplicate=True);self.assertEqual(kpis(d.data)['net_revenue'],42)
    def test_empty_unsupported_malformed(self):
        for data,name in [(b'','x.csv'),(b'a','x.pdf'),(b'garbage','x.xlsx'),(b'InvoiceNo\n','x.csv')]:
            with self.subTest(name=name),self.assertRaises(DataError):load_dataset(data,name)
    def test_missing_columns(self):
        with self.assertRaisesRegex(DataError,'UnitPrice'):prepare(self.raw.drop(columns='UnitPrice'))
    def test_invalid_all(self):
        with self.assertRaisesRegex(DataError,'No valid'):prepare(self.raw.iloc[5:7])
    def test_header_normalization(self):
        x=self.raw.rename(columns={'InvoiceNo':'Invoice No','CustomerID':' customer id ','StockCode':' Stock Code '});self.assertEqual(len(prepare(x,deduplicate=True).data),6)
    def test_zero_unusual_retained(self):
        self.assertEqual(self.ds.audit['unusual_quantity_lines'],1);self.assertGreaterEqual(self.ds.audit['unusual_price_lines'],2)
    def test_missing_optional_values(self):
        x=self.raw.iloc[:1].copy();x.Country=None;x.Description=None;x.CustomerID=None;d=prepare(x).data;self.assertEqual(d.Country.iloc[0],'Unknown');self.assertEqual(d.Description.iloc[0],'A');self.assertTrue(pd.isna(d.CustomerID.iloc[0]))
    def test_filter_exact_and_date(self):
        d=filter_data(self.ds,{'countries':['france'],'start':'2025-01-01','end':'2025-01-31'});self.assertEqual(metric_value(d,'net_revenue'),10)
    def test_compare_zero_and_missing(self):
        r=compare_months(self.ds.data,['2025-01','2025-02'],'net_revenue');self.assertEqual(r['absolute_change'],-8);self.assertEqual(r['percent_change'],-32);m=compare_months(self.ds.data,['2025-01','2025-03'],'net_revenue');self.assertIsNone(m['absolute_change'])
    def test_demo_totals(self):
        d=demo_dataset();self.assertEqual(kpis(d.data)['net_revenue'],2769);self.assertEqual(kpis(d.data)['return_lines'],9);self.assertEqual(sum(r['net_revenue'] for r in grouped(d.data,'month','net_revenue')),2769)
    def test_formula_safe_export(self):self.assertIn("'=SUM(1,1)",cleaned_csv(self.ds).decode('utf-8-sig'))

class AgentTests(unittest.TestCase):
    def setUp(self):self.ds=demo_dataset()
    def runq(self,q,**opts):return run(self.ds,q,force_local=True,**opts)
    def test_top_five(self):
        r=self.runq('Show top five products by revenue as a bar chart');self.assertEqual(r['status'],'completed');self.assertEqual(r['plan'][0]['limit'],5);self.assertEqual(r['results'][0]['rows'][0]['product'],'Milk');self.assertEqual(r['results'][0]['rows'][0]['net_revenue'],1087)
    def test_country_filter(self):
        r=self.runq('Revenue for France only');self.assertEqual(r['results'][0]['meta']['selected_value'],1603);self.assertEqual(r['plan'][0]['filters'],{'countries':['France']})
    def test_country_unknown_clarification(self): self.assertEqual(self.runq('Revenue for Atlantis')['status'],'clarification_required')
    def test_mixed_unknown_country(self):self.assertEqual(self.runq('Revenue for France and Atlantis')['status'],'clarification_required')
    def test_top_two_by_metric(self):
        r=self.runq('Top two products by gross sales');self.assertEqual(r['plan'][0]['metric'],'gross_sales');self.assertEqual(len(r['results'][0]['rows']),2)
    def test_multiple_steps(self): self.assertEqual({x['tool'] for x in self.runq('Show monthly trend and top products and countries')['results']},{'monthly','products','countries'})
    def test_multiple_flags(self): self.assertEqual([s['flag'] for s in self.runq('cancellations and unusual quantities')['plan']],['cancellations','unusual_quantity'])
    def test_profile(self): self.assertEqual(self.runq('dataset profile and descriptive statistics')['results'][0]['meta']['statistics'][0]['field'],'Quantity')
    def test_quality(self): self.assertEqual(self.runq('missing CustomerID and duplicate rows')['results'][0]['tool'],'quality')
    def test_monthly_and_comparison(self):
        r=self.runq('compare with previous month');self.assertEqual(r['plan'][0]['periods'],['2025-05','2025-06']);self.assertEqual(r['results'][0]['meta']['absolute_change'],-210)
    def test_explicit_months(self):self.assertEqual(self.runq('Compare January and February 2025 revenue')['plan'][0]['periods'],['2025-01','2025-02'])
    def test_date_range(self):
        r=self.runq('Revenue from 2025-02-01 to 2025-02-28');self.assertEqual(r['results'][0]['meta']['selected_value'],461)
    def test_followup(self):
        first=self.runq('Revenue for France only');r=self.runq('compare it with previous month',previous=first['plan']);self.assertEqual(r['plan'][0]['filters']['countries'],['France'])
    def test_no_rows(self): self.assertEqual(self.runq('Revenue in 2020-01')['status'],'failed')
    def test_unsupported(self):self.assertEqual(self.runq('Write me a poem')['status'],'unsupported')
    def test_custom_filters(self):self.assertEqual(self.runq('Show revenue where quantity greater than 10')['status'],'clarification_required')
    def test_ml_disabled(self):self.assertEqual(self.runq('Forecast next 28 days')['status'],'unsupported')
    def test_ml_wrong_horizon(self):self.assertEqual(self.runq('forecast next year',allow_ml=True)['status'],'clarification_required')
    def test_plan_invalid(self):
        for p in [[{'tool':'shell'}],[{'tool':'revenue','filters':{'countries':['Atlantis']}}],[{'tool':'products','limit':500}],[{'tool':'revenue','filters':{'start':'2025-02-30'}}]]:
            with self.subTest(plan=p),self.assertRaises(PlanningError):validate_plan(p,self.ds)
    def test_bounded_retry(self):
        attempts=[]
        def broken(ds,step):attempts.append(1);raise RuntimeError('private details')
        r=self.runq('top products',tool_runner=broken);self.assertEqual(len(attempts),2);self.assertEqual(r['status'],'failed');self.assertNotIn('private details',r['answer'])
    def test_partial_result(self):
        def one_bad(ds,step):
            if step['tool']=='products':raise DataError('Product report unavailable.')
            return run_tool(ds,step)
        r=self.runq('top products and countries',tool_runner=one_bad);self.assertEqual(r['status'],'partial');self.assertEqual([x['tool'] for x in r['results']],['countries'])
    def test_reject_wrong_gemini_scope(self):
        class Fake:
            def plan(self,q,local,allow):return [{'tool':'revenue','filters':{}}]
            def explain(self,q,results):return 'Review period coverage.'
        r=self.runq('revenue for France only',use_gemini=True,client=Fake());self.assertEqual(r['mode'],'local fallback');self.assertEqual(r['results'][0]['meta']['selected_value'],1603)
    def test_gemini_failure(self):
        class Fake:
            def plan(self,*a):raise ConnectionError('SECRET')
            def explain(self,*a):raise ConnectionError('SECRET')
        r=self.runq('top products',use_gemini=True,client=Fake());self.assertEqual(r['status'],'completed');self.assertEqual(r['mode'],'local fallback');self.assertNotIn('SECRET',json.dumps(r))
    def test_verified_plan_with_optional_client(self):
        class Fake:
            def plan(self,q,local,allow):return local
            def explain(self,q,r):return 'Consider the concentration of revenue.'
        r=self.runq('top products',use_gemini=True,client=Fake());self.assertEqual(r['mode'],'Gemini-assisted planning');self.assertTrue(r['model_note'])
    def test_export_and_chart(self):
        r=self.runq('top products');self.assertIsNotNone(chart_bytes(r['results'][0]));self.assertIn('chart_data',with_charts(r)['results'][0]);z=zipfile.ZipFile(io.BytesIO(report_zip(self.ds,r)));self.assertIn('report.html',z.namelist());self.assertIn('report.json',z.namelist());self.assertIsNone(z.testzip())
    def test_profile_payload(self): self.assertEqual(dashboard(self.ds)['profile']['retained_rows'],170)

@unittest.skipUnless(importlib.util.find_spec('langgraph'),'LangGraph is not installed')
class FullGraphTests(unittest.TestCase):
    def test_actual_langgraph(self):
        r=run(demo_dataset(),'monthly trend and top products');self.assertEqual(r['backend'],'LangGraph');self.assertEqual(r['status'],'completed');self.assertEqual(len(r['results']),2)

@unittest.skipUnless(importlib.util.find_spec('sklearn'),'scikit-learn optional extension is not installed')
class OptionalMLTests(unittest.TestCase):
    def test_extensions(self):
        for q in ['forecast next 28 days','customer segments','unusual days']:
            with self.subTest(question=q):
                r=run(demo_dataset(),q,allow_ml=True,force_local=True);self.assertEqual(r['status'],'completed',r['errors']);self.assertTrue(r['results'][0]['meta']['experimental'])

if __name__=='__main__':unittest.main()
