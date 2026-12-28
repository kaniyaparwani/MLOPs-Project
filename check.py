"""CLI dataset verification and representative end-to-end local agent check."""
import sys,json
from pathlib import Path
from retail import demo_dataset,load_dataset,kpis,metric_value
from agent import run

if __name__=='__main__':
    if len(sys.argv)>1:
        p=Path(sys.argv[1]);ds=load_dataset(p.read_bytes(),p.name)
    else:ds=demo_dataset()
    print(json.dumps({'profile':ds.profile,'audit':ds.audit,'kpis':kpis(ds.data)},indent=2,ensure_ascii=False))
    result=run(ds,'Show monthly revenue and top five products and countries')
    print(result['answer']);print('Backend:',result['backend']);assert result['status']=='completed',result['errors']
    assert abs(metric_value(ds.data,'net_revenue')-sum(r['net_revenue'] for r in next(x for x in result['results'] if x['tool']=='monthly')['rows']))<.2
    print('Verification complete.')
