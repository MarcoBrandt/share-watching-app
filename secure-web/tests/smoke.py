import json, math, urllib.request
url='http://127.0.0.1:8088/api/v1/bars?symbol=NOKIA.HE&days=120'
with urllib.request.urlopen(urllib.request.Request(url,headers={'X-SWA-Request':'1'}),timeout=30) as r:d=json.load(r)
assert d['synthetic'] is True and len(d['bars'])==120 and d['warning'] is None
c=[b['close'] for b in d['bars']];a=d['indicators']
assert a['sma20'][:19]==[None]*19
assert math.isclose(a['sma20'][-1],sum(c[-20:])/20,rel_tol=1e-10)
assert a['ema50'][:49]==[None]*49 and a['ema50'][-1] is not None
assert a['rsi14'][:14]==[None]*14 and 0<=a['rsi14'][-1]<=100
assert math.isclose(a['histogram'][-1],a['macd'][-1]-a['signal'][-1],abs_tol=1e-10)
print('Native NTF container integration passed')
