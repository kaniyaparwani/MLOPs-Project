"""Dependency-light local web fallback. Same real engine; no mock application."""
from __future__ import annotations
import argparse,base64,binascii,json,os,secrets,threading,time,webbrowser
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlsplit
from retail import DataError,MAX_BYTES,demo_dataset,load_dataset
from agent import run
from reports import dashboard,with_charts,report_zip,cleaned_csv
from analytics import run_tool
from charts import chart_bytes
from runlog import event

PORT=8501
ROOT=Path(__file__).resolve().parent
MAX_BODY=MAX_BYTES*4//3+100_000
SESSIONS={}; LOCK=threading.RLock(); TTL=3600

def new_session(): return {'dataset':None,'run':None,'touched':time.monotonic(),'lock':threading.RLock()}

class Handler(BaseHTTPRequestHandler):
    server_version='RetailAnalyst/2.0'
    def log_message(self,*args): pass # raw request details not recorded
    def _session(self,create=True):
        cookies=SimpleCookie(); token=''
        try: cookies.load(self.headers.get('Cookie','')); token=cookies['retail_session'].value if 'retail_session' in cookies else ''
        except Exception: pass
        with LOCK:
            now=time.monotonic()
            for k,v in list(SESSIONS.items()):
                if now-v['touched']>TTL: SESSIONS.pop(k,None)
            if token in SESSIONS:
                s=SESSIONS[token];s['touched']=now;return token,s,False
            if not create: return '',None,False
            if len(SESSIONS)>=6:
                stale=min(SESSIONS,key=lambda k:SESSIONS[k]['touched']);SESSIONS.pop(stale,None)
            token=secrets.token_urlsafe(24);s=new_session();SESSIONS[token]=s;return token,s,True
    def _send(self,status,body=None,content_type='application/json; charset=utf-8',cookie=None,filename=None):
        if not isinstance(body,(bytes,bytearray)): body=json.dumps(body or {},ensure_ascii=False,allow_nan=False).encode('utf-8')
        self.send_response(status);self.send_header('Content-Type',content_type);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        if cookie: self.send_header('Set-Cookie','retail_session='+cookie+'; Path=/; HttpOnly; SameSite=Strict')
        if filename: self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
        self.end_headers();self.wfile.write(body)
    def _origin_ok(self):
        host=self.headers.get('Host','').split(':')[0]
        if host not in ('localhost','127.0.0.1'):return False
        origin=self.headers.get('Origin')
        if origin:
            p=urlsplit(origin)
            return p.scheme=='http' and p.netloc==self.headers.get('Host')
        return True
    def _json(self):
        try: length=int(self.headers.get('Content-Length','0'))
        except ValueError: raise DataError('Invalid request length.')
        if length<0 or length>MAX_BODY: raise DataError('Request exceeds the upload limit.')
        try: obj=json.loads(self.rfile.read(length))
        except Exception as e: raise DataError('Invalid request body.') from e
        if not isinstance(obj,dict): raise DataError('Request must contain a JSON object.')
        return obj
    def do_GET(self):
        if not self._origin_ok(): return self._send(403,{'error':'Local origin required.'})
        path=urlsplit(self.path).path
        if path=='/api/health': return self._send(200,{'status':'ok','application':'Autonomous Retail Data Analyst','interface':'local browser'})
        token,s,fresh=self._session(); cookie=token if fresh else None
        if path in ('/','/index.html','/styles.css','/app.js'):
            name={'/':'index.html','/index.html':'index.html','/styles.css':'styles.css','/app.js':'app.js'}[path]; ct={'index.html':'text/html; charset=utf-8','styles.css':'text/css; charset=utf-8','app.js':'application/javascript; charset=utf-8'}[name]
            return self._send(200,(ROOT/'web'/name).read_bytes(),ct,cookie=cookie)
        if path=='/api/state':
            with s['lock']:
                return self._send(200,{'dataset':dashboard(s['dataset']) if s['dataset'] else None,'run':with_charts(s['run']) if s['run'] else None,'gemini_key_configured':bool(os.getenv('GEMINI_API_KEY'))},cookie=cookie)
        if path in ('/api/export','/api/cleaned','/api/dashboard-chart'):
            with s['lock']:
                if not s['dataset']: return self._send(409,{'error':'Load a dataset first.'},cookie=cookie)
                if path=='/api/cleaned': return self._send(200,cleaned_csv(s['dataset']),'text/csv; charset=utf-8',cookie,'cleaned_retail.csv')
                if path=='/api/dashboard-chart':
                    r=run_tool(s['dataset'],{'tool':'monthly','metric':'net_revenue','filters':{},'limit':10}); chart=chart_bytes(r)
                    return self._send(200,chart[1],chart[0],cookie=cookie) if chart else self._send(404,{'error':'No chart data.'},cookie=cookie)
                if not s['run']: return self._send(409,{'error':'Run an analysis before downloading a report.'},cookie=cookie)
                return self._send(200,report_zip(s['dataset'],s['run']),'application/zip',cookie,'retail_analysis_report.zip')
        return self._send(404,{'error':'Not found.'},cookie=cookie)
    def do_POST(self):
        if not self._origin_ok():return self._send(403,{'error':'Local origin required.'})
        token,s,fresh=self._session();cookie=token if fresh else None;path=urlsplit(self.path).path
        try:
            obj=self._json()
            with s['lock']:
                if path in ('/api/demo','/api/upload'):
                    opts={'deduplicate':obj.get('deduplicate') is True,'day_first':obj.get('day_first') is True}
                    if path=='/api/demo': ds=demo_dataset(**opts)
                    else:
                        filename=obj.get('filename'); encoded=obj.get('data')
                        if not isinstance(filename,str) or not isinstance(encoded,str) or len(filename)>250: raise DataError('Provide a valid file name and content.')
                        try: data=base64.b64decode(encoded,validate=True)
                        except (ValueError,binascii.Error) as e: raise DataError('Invalid encoded file.') from e
                        ds=load_dataset(data,filename,**opts)
                    s['dataset']=ds;s['run']=None;event('file_validated',file_type=Path(ds.source).suffix,row_count=len(ds.data),duplicates_removed=ds.audit['duplicates_removed'],invalid_rows_removed=ds.audit['invalid_rows_removed'])
                    return self._send(200,{'dataset':dashboard(ds)},cookie=cookie)
                if path=='/api/ask':
                    if not s['dataset']: raise DataError('Load a dataset first.')
                    q=obj.get('question'); key=obj.get('key'); model=obj.get('model')
                    if not isinstance(q,str) or len(q)>800 or (key is not None and (not isinstance(key,str) or len(key)>300)) or (model is not None and (not isinstance(model,str) or len(model)>80)): raise DataError('Invalid question or model settings.')
                    prev=s['run']['plan'] if s['run'] and s['run']['results'] else None
                    output=run(s['dataset'],q,key=key,model=model,use_gemini=obj.get('use_gemini') is True,allow_ml=obj.get('allow_ml') is True,previous=prev)
                    s['run']=output;return self._send(200,{'run':with_charts(output)},cookie=cookie)
                if path=='/api/reset':s['dataset']=None;s['run']=None;return self._send(200,{'status':'ok'},cookie=cookie)
                return self._send(404,{'error':'Not found.'},cookie=cookie)
        except DataError as e:
            event('request_validation_failed',error_type=type(e).__name__); return self._send(400,{'error':str(e)},cookie=cookie)
        except Exception as e:
            event('request_failed',error_type=type(e).__name__); return self._send(500,{'error':'The request could not be completed. Review your data and try again.'},cookie=cookie)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=PORT);parser.add_argument('--open',action='store_true');args=parser.parse_args()
    try:server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    except OSError:
        print('Cannot start the local web server. The port may be busy or local sockets may be blocked. Use start.ps1 -Desktop or -Cli.',flush=True);return 1
    event('app_startup',backend='local browser')
    url=f'http://127.0.0.1:{server.server_port}';print(f'Autonomous Retail Data Analyst is running at {url}',flush=True)
    if args.open: threading.Timer(.6,lambda:webbrowser.open(url)).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
    return 0

if __name__=='__main__':raise SystemExit(main())
