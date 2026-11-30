import importlib.util, json, pathlib, tempfile, threading, unittest, http.client
from unittest.mock import patch
from http.server import HTTPServer
p=pathlib.Path(__file__).resolve().parents[1]/'api'/'server.py'
spec=importlib.util.spec_from_file_location('api',p); api=importlib.util.module_from_spec(spec); spec.loader.exec_module(api)
class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api.MODE='demo'; cls.server=HTTPServer(('127.0.0.1',0),api.Handler); cls.port=cls.server.server_port
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls): cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def request(self,path,headers=None,method='GET'):
        h={'Host':'127.0.0.1:8088','X-SWA-Request':'1'};h.update(headers or {});c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=3)
        try: c.request(method,path,headers=h);r=c.getresponse();return r.status,dict(r.getheaders()),r.read()
        finally:c.close()
    def test_demo_label_and_indicators(self):
        with patch.object(api,'indicators',return_value={'sma20':[None]*60}):
            status,headers,body=self.request('/api/v1/bars?symbol=NOKIA.HE&days=60');d=json.loads(body)
            self.assertEqual(status,200);self.assertTrue(d['synthetic']);self.assertEqual(len(d['bars']),60);self.assertEqual(d['source'],'demo');self.assertEqual(headers['Cache-Control'],'no-store')
    def test_bad_symbol(self):self.assertEqual(self.request('/api/v1/bars?symbol=..%2Fetc%2Fpasswd&days=60')[0],400)
    def test_duplicate_query(self):self.assertEqual(self.request('/api/v1/bars?symbol=AAPL.US&symbol=MSFT.US&days=60')[0],400)
    def test_rebinding(self):self.assertEqual(self.request('/api/health',{'Host':'evil.example'})[0],403)
    def test_cross_origin(self):self.assertEqual(self.request('/api/health',{'Origin':'https://evil.example'})[0],403)
    def test_cross_site_top_level_navigation(self):
        h={'Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'navigate','Sec-Fetch-Dest':'document'}
        self.assertEqual(self.request('/',h)[0],200)
        self.assertEqual(self.request('/api/health',h)[0],403)
        self.assertEqual(self.request('/api/v1/bars?symbol=NOKIA.HE&days=60',h)[0],403)
        self.assertEqual(self.request('/',dict(h,Host='evil.example'))[0],403)
    def test_cross_site_embedding_blocked(self):
        self.assertEqual(self.request('/',{'Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'navigate','Sec-Fetch-Dest':'iframe'})[0],403)
        self.assertEqual(self.request('/',{'Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'cors','Sec-Fetch-Dest':'empty'})[0],403)
    def test_csrf_header(self):self.assertEqual(self.request('/api/v1/bars?symbol=AAPL.US&days=60',{'X-SWA-Request':''})[0],403)
    def test_post_denied(self):self.assertEqual(self.request('/api/v1/bars',method='POST')[0],405)
    def test_no_traversal(self):self.assertEqual(self.request('/../../etc/passwd')[0],404)
    def test_csp(self):
        status,h,_=self.request('/');self.assertEqual(status,200);self.assertIn("script-src 'self'",h['Content-Security-Policy'])
    def test_worker_failure_is_explicit(self):
        with patch.object(api,'indicators',side_effect=OSError()):
            d=json.loads(self.request('/api/v1/bars?symbol=NOKIA.HE&days=60')[2]);self.assertIsNone(d['indicators']);self.assertTrue(d['warning'])
    def test_invalid_bar(self):
        with self.assertRaises(ValueError):api.valid_bars([dict(date='2026-01-01',open=10,close=11,low=12,high=13,volume=100)])
    def test_nan_rejected(self):
        with self.assertRaises(ValueError):api.valid_bars([dict(date='2026-01-01',open=10,close=float('nan'),low=9,high=13,volume=100)])
    def test_demo_order(self):
        a=api.synthetic('NOKIA.HE',60);self.assertEqual(a,api.synthetic('NOKIA.HE',60));self.assertEqual(a,api.valid_bars(a))
    def test_live_cache_and_no_fake_fallback(self):
        with tempfile.TemporaryDirectory() as d,patch.object(api,'DB',pathlib.Path(d)/'cache.db'),patch.object(api,'provider',return_value=api.synthetic('NOKIA.HE',60)) as provider:
            a=api.live_bars('NOKIA.HE',60);b=api.live_bars('NOKIA.HE',60);self.assertEqual(a,b);self.assertEqual(provider.call_count,1)
            with self.assertRaises(ValueError):api.live_bars('OTHER.HE',60)
if __name__=='__main__':unittest.main()
