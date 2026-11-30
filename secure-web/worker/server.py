# SPDX-License-Identifier: Apache-2.0
import json, math, os, subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer

MAX_BODY = 262144
class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup(); self.connection.settimeout(8)
    def log_message(self, *_): pass
    def reply(self, status, obj):
        body = json.dumps(obj, allow_nan=False).encode()
        self.send_response(status); self.send_header('Content-Type','application/json')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        self.reply(200, {'status':'ok'}) if self.path == '/health' else self.reply(404, {'error':'not found'})
    def do_POST(self):
        if self.path != '/indicators': return self.reply(404, {'error':'not found'})
        try:
            if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length', [])) != 1: raise ValueError()
            size = int(self.headers['Content-Length'])
            if not 0 < size <= MAX_BODY: raise ValueError()
            data = json.loads(self.rfile.read(size))
            if not isinstance(data,list) or not 1 <= len(data) <= 1000: raise ValueError()
            if any(v is not None and (type(v) not in (int,float) or not math.isfinite(v) or not 0 < v <= 1e12) for v in data): raise ValueError()
        except (ValueError,TypeError,OverflowError,TimeoutError): return self.reply(400, {'error':'invalid close series'})
        try:
            p = subprocess.run(['/usr/local/bin/swa_web_indicators'], input=json.dumps(data).encode()+b'\n', capture_output=True, timeout=5, check=True, env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
            return self.reply(200,json.loads(p.stdout))
        except (subprocess.SubprocessError,OSError,ValueError): return self.reply(503, {'error':'indicator worker unavailable'})
if __name__ == '__main__': HTTPServer(('0.0.0.0',8090),Handler).serve_forever()
