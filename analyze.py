"""No-socket command-line analysis, using the same verified agent and report exporter."""
import argparse,sys
from pathlib import Path
from retail import demo_dataset,load_dataset,DataError
from agent import run
from reports import report_zip

def main():
    p=argparse.ArgumentParser();p.add_argument('--file');p.add_argument('--question',default='Show monthly revenue and top five products');p.add_argument('--output',default='retail_analysis_report.zip');p.add_argument('--dedup',action='store_true');p.add_argument('--day-first',action='store_true');p.add_argument('--gemini',action='store_true');p.add_argument('--ml',action='store_true');args=p.parse_args()
    try:
        opts={'deduplicate':args.dedup,'day_first':args.day_first};ds=load_dataset(Path(args.file).read_bytes(),Path(args.file).name,**opts) if args.file else demo_dataset(**opts)
        result=run(ds,args.question,use_gemini=args.gemini,allow_ml=args.ml);print(result['answer']);print('\nWorkflow: '+result['backend']+' / '+result['status']);
        if result['results']:Path(args.output).write_bytes(report_zip(ds,result));print('Report saved to '+str(Path(args.output).resolve()));return 0
        return 2
    except DataError as e:print(str(e),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
