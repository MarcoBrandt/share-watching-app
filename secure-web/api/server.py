# SPDX-License-Identifier: Apache-2.0
"""Local-only, read-only HTTP API. The browser never receives provider credentials."""
import datetime as dt
import hashlib, http.client, json, math, os, re, sqlite3, ssl, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, urlencode, quote

WEB=Path(__file__).resolve().parent.parent/'web'
MODE=os.environ.get('SWA_MODE','demo')
DB=Path(os.environ.get('SWA_DB','/data/cache.db'))
SYMBOL=re.compile(r'[A-Z0-9][A-Z0-9._-]{0,31}\Z',re.ASCII)
FIELDS=('open','high','low','close','volume')
MAX_RESPONSE=2_000_000
HOSTS={'localhost:8088','127.0.0.1:8088'}
CACHE_TTL=3600

def synthetic(symbol,days):
    seed=int.from_bytes(hashlib.sha256(symbol.encode()).digest()[:4],'big')
    today=dt.date.today(); dates=[]; day=today-dt.timedelta(days=1)
    while len(dates)<days:
        if day.weekday()<5: dates.append(day)
        day-=dt.timedelta(days=1)
    out=[]; prev=40+seed%150
    for i,d in enumerate(reversed(dates)):
        op=prev; close=round(max(1,op*(1+0.006*math.sin(i*1.7+seed%13)+0.002*math.cos(i*0.19))),4)
        out.append(dict(date=d.isoformat(),open=op,high=round(max(op,close)*1.006,4),low=round(min(op,close)*0.994,4),close=close,volume=10000+(seed+i*7919)%50000)); prev=close
    return out

def valid_bars(data):
    if not isinstance(data,list) or len(data)>1000: raise ValueError('bad response')
    result={}
    for item in data:
        if not isinstance(item,dict): raise ValueError('bad row')
        date=dt.date.fromisoformat(item['date']).isoformat()
        if date in result: raise ValueError('duplicate date')
        row={'date':date}
        for field in FIELDS:
            v=item[field]
            if type(v) not in (int,float) or not math.isfinite(v) or v<0 or v>1e15: raise ValueError('bad number')
            row[field]=v
        if not (0<row['low']<=min(row['open'],row['close'])<=max(row['open'],row['close'])<=row['high']<=1e12): raise ValueError('bad OHLC')
        result[date]=row
    return [result[d] for d in sorted(result)]

def provider(symbol,days):
    # Fixed host and path. No URL redirects and no API key in URLs/logs.
    key=Path('/run/secrets/eodhd_key').read_text().strip()
    if not key or len(key)>512 or not re.fullmatch(r'[A-Za-z0-9._-]+',key): raise ValueError('invalid key')
    end=dt.date.today()-dt.timedelta(days=1); start=end-dt.timedelta(days=days*2+30)
    conn=http.client.HTTPSConnection('eodhd.com',timeout=12,context=ssl.create_default_context())
    try:
        conn.request('GET','/api/eod/'+quote(symbol,safe='')+'?'+urlencode({'from':start,'to':end,'fmt':'json','period':'d'}),headers={'Authorization':'Bearer '+key,'Accept':'application/json','User-Agent':'SWA-Secure-Web/0.1'})
        resp=conn.getresponse()
        if resp.status!=200: raise ValueError('provider rejected request')
        raw=resp.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE: raise ValueError('oversize response')
        bars=valid_bars(json.loads(raw))[-days:]
        if not bars: raise ValueError('no data')
        return bars
    finally: conn.close()

def live_bars(symbol,days):
    DB.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(DB,timeout=3) as db:
        db.execute('CREATE TABLE IF NOT EXISTS quotes(symbol TEXT, days INTEGER, fetched INTEGER, body TEXT, PRIMARY KEY(symbol,days))')
        now=int(time.time()); row=db.execute('SELECT fetched,body FROM quotes WHERE symbol=? AND days=?',(symbol,days)).fetchone()
        if row and now-row[0]<CACHE_TTL: return valid_bars(json.loads(row[1])),row[0],False
        # Global budget: at most one upstream attempt per 5 seconds and 100 attempts per rolling 24 hours.
        db.execute('CREATE TABLE IF NOT EXISTS requests(ts INTEGER NOT NULL)')
        db.execute('DELETE FROM requests WHERE ts<?',(now-86400,))
        count,last=db.execute('SELECT COUNT(*),MAX(ts) FROM requests').fetchone()
        if count>=100 or (last and now-last<5):
            if row: return valid_bars(json.loads(row[1])),row[0],True
            raise ValueError('request budget')
        db.execute('INSERT INTO requests VALUES(?)',(now,)); db.commit()
        try: bars=provider(symbol,days)
        except (OSError,ValueError,KeyError,TypeError,http.client.HTTPException):
            if row: return valid_bars(json.loads(row[1])),row[0],True
            raise
        db.execute('INSERT OR REPLACE INTO quotes VALUES(?,?,?,?)',(symbol,days,now,json.dumps(bars,allow_nan=False)))
        db.execute('DELETE FROM quotes WHERE fetched<?',(now-30*86400,))
        return bars,now,False

def indicators(closes):
    conn=http.client.HTTPConnection('indicator-worker',8090,timeout=8)
    try:
        conn.request('POST','/indicators',json.dumps(closes),{'Content-Type':'application/json'})
        r=conn.getresponse(); raw=r.read(MAX_RESPONSE+1)
        if r.status!=200 or len(raw)>MAX_RESPONSE: raise ValueError('worker response')
        result=json.loads(raw)
        for k in ('sma20','ema50','rsi14','macd','signal','histogram'):
            if not isinstance(result[k],list) or len(result[k])!=len(closes) or any(v is not None and (type(v) not in (int,float) or not math.isfinite(v)) for v in result[k]): raise ValueError('worker values')
        return result
    finally: conn.close()

class Handler(BaseHTTPRequestHandler):
    server_version='SWA'; sys_version=''
    def setup(self): super().setup(); self.connection.settimeout(15)
    def log_message(self,*_): pass
    def send(self,status,body,mime='application/json'):
        if not isinstance(body,bytes): body=json.dumps(body,allow_nan=False).encode()
        self.send_response(status); self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer'); self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        # Host allowlist mitigates DNS rebinding; cross-origin requests cannot read or initiate API fetches.
        if self.headers.get_all('Host',[]) not in [[h] for h in HOSTS]: return self.send(403,{'error':'invalid host'})
        origin=self.headers.get('Origin'); host=self.headers['Host']
        # Permit a top-level browser navigation to the public HTML shell only.
        # API calls and cross-site embedding/fetching remain blocked.
        navigation = (self.path == '/' and not origin
                      and self.headers.get('Sec-Fetch-Mode') == 'navigate'
                      and self.headers.get('Sec-Fetch-Dest') == 'document')
        if ((origin and origin!='http://'+host) or self.headers.get('Sec-Fetch-Site')=='cross-site') and not navigation:
            return self.send(403,{'error':'cross-origin denied'})
        if self.headers.get('Transfer-Encoding') or self.headers.get('Content-Length','0')!='0': return self.send(400,{'error':'unexpected body'})
        if len(self.path)>1024: return self.send(414,{'error':'request too long'})
        u=urlsplit(self.path)
        if u.scheme or u.netloc: return self.send(400,{'error':'invalid request target'})
        static={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','application/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
        if u.path in static and not u.query:
            file,mime=static[u.path]; return self.send(200,(WEB/file).read_bytes(),mime)
        if u.path=='/api/health' and not u.query: return self.send(200,{'status':'ok','mode':MODE})
        if u.path!='/api/v1/bars': return self.send(404,{'error':'not found'})
        if self.headers.get('X-SWA-Request')!='1': return self.send(403,{'error':'missing request header'})
        try:
            q=parse_qs(u.query,strict_parsing=True,max_num_fields=2)
            if set(q)!={'symbol','days'} or any(len(x)!=1 for x in q.values()): raise ValueError()
            symbol=q['symbol'][0]; days=int(q['days'][0]);
            if not SYMBOL.fullmatch(symbol) or not 60<=days<=500: raise ValueError()
        except (ValueError,KeyError): return self.send(400,{'error':'invalid symbol or days (60–500)'})
        try:
            if MODE=='demo': bars=synthetic(symbol,days); fetched=int(time.time()); stale=False
            elif MODE=='eodhd': bars,fetched,stale=live_bars(symbol,days)
            else: raise ValueError('invalid mode')
        except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,http.client.HTTPException): return self.send(503,{'error':'data unavailable or request budget reached'})
        try: studies=indicators([b['close'] for b in bars]); warning=None
        except (OSError,ValueError,TypeError,KeyError,http.client.HTTPException): studies=None; warning='Indicator service unavailable'
        self.send(200,{'symbol':symbol,'source':MODE,'synthetic':MODE=='demo','interval':'1D','fetched_at':fetched,'stale':stale,'bars':bars,'indicators':studies,'warning':warning,'coverage':'Observed daily rows only; missing trading sessions not independently verified.'})
    def do_POST(self): self.send(405,{'error':'read-only API'})
    do_PUT=do_PATCH=do_DELETE=do_OPTIONS=do_POST

if __name__=='__main__':
    if MODE not in ('demo','eodhd'): raise SystemExit('Invalid SWA_MODE')
    HTTPServer(('0.0.0.0',8088),Handler).serve_forever()
