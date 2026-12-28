"""Real local HTTP endpoint integration with the production handler."""
import unittest,threading,json,urllib.request,urllib.error,http.cookiejar,base64,io,zipfile,http.client
from http.server import ThreadingHTTPServer
from local_app import Handler,SESSIONS

class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start();cls.url='http://127.0.0.1:'+str(cls.server.server_port)
            with urllib.request.urlopen(cls.url+'/api/health',timeout=3):pass
        except (PermissionError,urllib.error.URLError) as e:
            if getattr(cls,'server',None):
                if getattr(cls,'thread',None):cls.server.shutdown();cls.thread.join(3)
                cls.server.server_close()
            reason=getattr(e,'reason',e)
            if isinstance(reason,PermissionError) or getattr(reason,'winerror',None)==10013:raise unittest.SkipTest('Loopback sockets blocked by environment; in-memory handler tests run separately.') from e
            raise
    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join(3)
    def setUp(self):self.client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def request(self,path,data=None,raw=False):
        body=json.dumps(data).encode() if data is not None else None;req=urllib.request.Request(self.url+path,data=body,headers={'Content-Type':'application/json'} if body else {})
        with self.client.open(req,timeout=30) as r:
            value=r.read();return value if raw else json.loads(value)
    def test_health_and_assets(self):
        self.assertEqual(self.request('/api/health')['status'],'ok');self.assertIn(b'Ask the agent',self.request('/',raw=True));self.assertIn(b'renderDataset',self.request('/app.js',raw=True))
    def test_real_upload_analysis_download(self):
        csv=b'InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,CustomerID,Country\n1,A,Tea,2,2025-01-01,10,1,France\n2,B,Coffee,3,2025-02-01,5,2,UK\n'
        loaded=self.request('/api/upload',{'filename':'fixture.csv','data':base64.b64encode(csv).decode()});self.assertEqual(loaded['dataset']['kpis']['net_revenue'],35)
        r=self.request('/api/ask',{'question':'revenue for France only'})['run'];self.assertEqual(r['status'],'completed');self.assertEqual(r['results'][0]['meta']['selected_value'],20)
        z=zipfile.ZipFile(io.BytesIO(self.request('/api/export',raw=True)));self.assertIsNone(z.testzip());self.assertIn('report.json',z.namelist());self.assertIn(b'CustomerID',self.request('/api/cleaned',raw=True))
    def test_demo_and_chart(self):
        self.assertEqual(self.request('/api/demo',{})['dataset']['kpis']['net_revenue'],2769);r=self.request('/api/ask',{'question':'monthly trend and top products'})['run'];self.assertEqual(r['status'],'completed');self.assertTrue(all('chart_data' in x for x in r['results']));self.assertGreater(len(self.request('/api/dashboard-chart',raw=True)),100)
    def test_invalid_upload(self):
        with self.assertRaises(urllib.error.HTTPError) as ex:self.request('/api/upload',{'filename':'bad.csv','data':base64.b64encode(b'x,y\n1,2\n').decode()})
        self.assertEqual(ex.exception.code,400);self.assertIn('Missing required',json.loads(ex.exception.read())['error'])
    def test_isolated_sessions(self):
        self.request('/api/demo',{});other=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()));self.assertIsNone(json.load(other.open(self.url+'/api/state'))['dataset'])
    def test_reject_cross_origin(self):
        req=urllib.request.Request(self.url+'/api/demo',data=b'{}',headers={'Content-Type':'application/json','Origin':'https://example.net'})
        with self.assertRaises(urllib.error.HTTPError) as ex:self.client.open(req)
        self.assertEqual(ex.exception.code,403)

class MemorySocket:
    def __init__(self,request):self.request=request;self.response=io.BytesIO()
    def makefile(self,*a,**kw):return io.BytesIO(self.request)
    def sendall(self,data):self.response.write(data)

class ResponseSocket:
    def __init__(self,data):self.data=data
    def makefile(self,*a,**kw):return io.BytesIO(self.data)

class HandlerTests(unittest.TestCase):
    """Production request parser, handler and application logic with an in-memory transport.
    No TCP connection or browser is claimed by these tests."""
    def setUp(self):self.cookie=''
    def request(self,path,body=None,origin=None,new_session=False):
        data=json.dumps(body).encode() if body is not None else b''
        headers=['Host: 127.0.0.1:8501','Connection: close']
        if body is not None:headers.extend(['Content-Type: application/json',f'Content-Length: {len(data)}'])
        if self.cookie and not new_session:headers.append('Cookie: '+self.cookie)
        if origin:headers.append('Origin: '+origin)
        req=(('POST' if body is not None else 'GET')+' '+path+' HTTP/1.1\r\n'+'\r\n'.join(headers)+'\r\n\r\n').encode()+data
        sock=MemorySocket(req);Handler(sock,('127.0.0.1',12345),None);response=http.client.HTTPResponse(ResponseSocket(sock.response.getvalue()));response.begin();out=response.read()
        if response.getheader('Set-Cookie') and not new_session:self.cookie=response.getheader('Set-Cookie').split(';')[0]
        return response.status,out
    def unpack(self,path,body=None):
        code,data=self.request(path,body);self.assertEqual(code,200,data[:200]);return json.loads(data)
    def test_assets_and_health(self):
        self.assertEqual(self.unpack('/api/health')['status'],'ok');self.assertIn(b'Ask the agent',self.request('/')[1]);self.assertIn(b'renderDataset',self.request('/app.js')[1])
    def test_demo_agent_chart_export(self):
        self.assertEqual(self.unpack('/api/demo',{})['dataset']['kpis']['net_revenue'],2769);r=self.unpack('/api/ask',{'question':'monthly trend and top products'})['run'];self.assertEqual(r['status'],'completed');self.assertTrue(all('chart_data' in x for x in r['results']));status,data=self.request('/api/export');self.assertEqual(status,200);z=zipfile.ZipFile(io.BytesIO(data));self.assertIsNone(z.testzip());self.assertIn('report.html',z.namelist());self.assertEqual(self.request('/api/dashboard-chart')[0],200)
    def test_upload_and_filter(self):
        csv=b'InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,CustomerID,Country\n1,A,Tea,2,2025-01-01,10,1,France\n2,B,Coffee,3,2025-02-01,5,2,UK\n'
        self.assertEqual(self.unpack('/api/upload',{'filename':'test.csv','data':base64.b64encode(csv).decode()})['dataset']['kpis']['net_revenue'],35);r=self.unpack('/api/ask',{'question':'revenue for France only'})['run'];self.assertEqual(r['results'][0]['meta']['selected_value'],20);self.assertIn(b'CustomerID',self.request('/api/cleaned')[1])
    def test_bad_upload(self):
        code,data=self.request('/api/upload',{'filename':'bad.csv','data':base64.b64encode(b'x,y\n1,2\n').decode()});self.assertEqual(code,400);self.assertIn('Missing required',json.loads(data)['error'])
    def test_sessions_isolated(self):self.unpack('/api/demo',{});status,data=self.request('/api/state',new_session=True);self.assertEqual(status,200);self.assertIsNone(json.loads(data)['dataset'])
    def test_foreign_origin(self):self.assertEqual(self.request('/api/demo',{},origin='https://example.net')[0],403)
