"""AI Trading Lab v4 single-file launcher. Paper trading only.
Run: python trade_ai.py
Cloud: set TRADING_WEB_MODE=1, TRADING_PASSWORD (20+ characters),
TRADING_USERNAME=owner, TRADING_DATA_DIR to a writable directory.
Render supplies RENDER_EXTERNAL_URL and PORT. Never commit secrets.
"""
import os, runpy, sys, tempfile
from pathlib import Path

ASSETS = {'app.py': 'import json, sqlite3, threading, math, os, base64, hmac\n'
           'from urllib.parse import urlsplit, parse_qs\n'
           'from http.cookies import SimpleCookie, CookieError\n'
           'import secrets, time\n'
           'from pathlib import Path\n'
           'from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer\n'
           'from engine import demo_data, parse_csv, backtest\n'
           'import market\n'
           'ROOT=Path(__file__).parent\n'
           "STATE=Path(os.environ.get('TRADING_DATA_DIR',str(ROOT))); STATE.mkdir(parents=True,exist_ok=True)\n"
           "PUBLIC_URL=os.environ.get('TRADING_PUBLIC_URL',os.environ.get('RENDER_EXTERNAL_URL','')).rstrip('/')\n"
           "WEB_MODE=os.environ.get('TRADING_WEB_MODE')=='1'\n"
           "USER=os.environ.get('TRADING_USERNAME','owner')\n"
           "PASSWORD=os.environ.get('TRADING_PASSWORD','')\n"
           "DB=STATE/'paper.db'; LOCK=threading.Lock(); DATA=demo_data(); SOURCE='Synthetic demo (not real market "
           "data)'\n"
           "DATA_FILE=STATE/'market_data.json'\n"
           'SESSIONS={}; LOGIN_LOCK=threading.Lock(); FAILURES=[]; SESSION_TTL=8*3600\n'
           'if DATA_FILE.exists():\n'
           "    saved=json.loads(DATA_FILE.read_text()); DATA=saved['rows']; SOURCE=saved['source']\n"
           '\n'
           'def connect():\n'
           '    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row\n'
           "    c.executescript('CREATE TABLE IF NOT EXISTS account(id INTEGER PRIMARY KEY CHECK(id=1),cash REAL NOT "
           'NULL,qty INTEGER NOT NULL); INSERT OR IGNORE INTO account VALUES(1,100000,0); CREATE TABLE IF NOT EXISTS '
           'orders(id INTEGER PRIMARY KEY, time TEXT DEFAULT CURRENT_TIMESTAMP, side TEXT, qty INTEGER, price REAL, '
           "fee REAL, source TEXT);'); return c\n"
           '\n'
           'def account(c,price):\n'
           "    r=c.execute('SELECT cash,qty FROM account').fetchone(); orders=[dict(x) for x in c.execute('SELECT * "
           "FROM orders ORDER BY id DESC LIMIT 100')]; return "
           "dict(cash=round(r['cash'],2),quantity=r['qty'],equity=round(r['cash']+r['qty']*price,2),price=price,orders=orders)\n"
           '\n'
           'def paper_order(side,qty):\n'
           "    if side not in ('BUY','SELL') or type(qty) is not int or not 1<=qty<=100000: raise ValueError('Use BUY "
           "or SELL and a positive integer quantity.')\n"
           "    p=DATA[-1]['close']; fee=qty*p*.001\n"
           '    with connect() as c:\n'
           "        r=c.execute('SELECT cash,qty FROM account').fetchone(); cash=r['cash']; held=r['qty']\n"
           "        if side=='BUY':\n"
           "            if qty*p+fee>cash: raise ValueError('Insufficient paper cash.')\n"
           "            if (held+qty)*p>.25*(cash+held*p): raise ValueError('Paper position limit: 25% of equity.')\n"
           '            cash-=qty*p+fee; held+=qty\n'
           '        else:\n'
           "            if qty>held: raise ValueError('Cannot sell more than paper holdings.')\n"
           '            cash+=qty*p-fee; held-=qty\n'
           "        c.execute('UPDATE account SET cash=?,qty=? WHERE id=1',(cash,held)); c.execute('INSERT INTO "
           "orders(side,qty,price,fee,source) VALUES(?,?,?,?,?)',(side,qty,p,fee,SOURCE)); return account(c,p)\n"
           '\n'
           'class Handler(BaseHTTPRequestHandler):\n'
           '    def setup(self):\n'
           '        super().setup(); self.connection.settimeout(20)\n'
           '    def end_headers(self):\n'
           "        self.send_header('X-Content-Type-Options','nosniff')\n"
           "        self.send_header('X-Frame-Options','DENY')\n"
           "        self.send_header('Referrer-Policy','no-referrer')\n"
           "        self.send_header('Cache-Control','no-store')\n"
           '        self.send_header(\'Content-Security-Policy\',"default-src \'self\'; script-src \'self\'; style-src '
           "'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; "
           'frame-ancestors \'none\'; form-action \'self\'")\n'
           '        super().end_headers()\n'
           '    def session_valid(self):\n'
           '        if not WEB_MODE: return True\n'
           '        try:\n'
           "            cookie=SimpleCookie(self.headers.get('Cookie',''))\n"
           "            token=cookie['__Host-trade_session'].value\n"
           '        except (KeyError,CookieError): return False\n'
           '        with LOGIN_LOCK:\n'
           '            return SESSIONS.get(token,0)>time.monotonic()\n'
           '    def redirect(self,where,cookie=None):\n'
           "        self.send_response(303); self.send_header('Location',where)\n"
           "        if cookie: self.send_header('Set-Cookie',cookie)\n"
           "        self.send_header('Content-Length','0'); self.end_headers()\n"
           "    def login_page(self,error='',status=200):\n"
           '        # Only fixed, server-controlled error messages are inserted here.\n'
           '        html=\'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
           'content="width=device-width,initial-scale=1"><title>AI Trading Lab | Sign '
           'in</title><style>body{margin:0;background:#0b1220;color:#e5eefc;font:16px '
           'system-ui;display:grid;min-height:100vh;place-items:center}main{box-sizing:border-box;width:min(92vw,420px);padding:28px;background:#152237;border:1px '
           'solid #31415a;border-radius:16px}h1{font-size:26px}p{color:#b5c4d8}label{display:block;margin:16px 0 '
           '6px}input,button{box-sizing:border-box;width:100%;padding:13px;border-radius:8px;border:1px solid '
           '#63728a;font:inherit}input{background:#0b1220;color:white}button{margin-top:20px;background:#55d6aa;color:#10221b;font-weight:700;cursor:pointer}.error{color:#ffb4b4}</style></head><body><main><h1>AI '
           'Trading Lab</h1><p>Secure sign in · Paper trading only</p><p class="error" role="alert">{ERROR}</p><form '
           'method="post" action="/login"><label for="user">Username</label><input id="user" name="username" '
           'autocomplete="username" value="owner" required><label for="pass">Password</label><input id="pass" '
           'name="password" type="password" autocomplete="current-password" required><button type="submit">Sign '
           "in</button></form></main></body></html>'\n"
           "        body=html.replace('{ERROR}',error).encode(); self.send_response(status); "
           "self.send_header('Content-Type','text/html; charset=utf-8'); "
           "self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)\n"
           '    def authorized(self):\n'
           '        if self.session_valid(): return True\n'
           "        if self.path.startswith('/api/'): self.send({'error':'Please sign in again.'},401)\n"
           "        else: self.redirect('/login')\n"
           '        return False\n'
           '    def login(self):\n'
           "        if not WEB_MODE: self.redirect('/'); return\n"
           "        if self.headers.get('Origin')!=PUBLIC_URL:\n"
           "            self.login_page('Open the login page directly and try again.',403); return\n"
           '        try:\n'
           "            size=int(self.headers.get('Content-Length','0'))\n"
           '            if not 0<size<=4096 or '
           "self.headers.get('Content-Type','').split(';')[0]!='application/x-www-form-urlencoded': raise "
           'ValueError()\n'
           '            form=parse_qs(self.rfile.read(size).decode(),max_num_fields=4)\n'
           "            u=form.get('username',[''])[0]; p=form.get('password',[''])[0]\n"
           "        except (ValueError,UnicodeError): self.login_page('Invalid login request.',400); return\n"
           '        now=time.monotonic()\n'
           '        with LOGIN_LOCK:\n'
           '            FAILURES[:]=[t for t in FAILURES if now-t<60]\n'
           '            if len(FAILURES)>=10:\n'
           "                self.login_page('Too many attempts. Try again in one minute.',429); return\n"
           '            valid=hmac.compare_digest(u.encode(),USER.encode()) & '
           'hmac.compare_digest(p.encode(),PASSWORD.encode())\n'
           '            if not valid:\n'
           "                FAILURES.append(now); self.login_page('Username or password is incorrect.',401); return\n"
           '            for old in list(SESSIONS):\n'
           '                if SESSIONS[old]<=now: del SESSIONS[old]\n'
           '            if len(SESSIONS)>=128: del SESSIONS[min(SESSIONS,key=SESSIONS.get)]\n'
           '            token=secrets.token_urlsafe(32); SESSIONS[token]=now+SESSION_TTL\n'
           "        self.redirect('/','__Host-trade_session='+token+'; Path=/; Secure; HttpOnly; SameSite=Strict; "
           "Max-Age='+str(SESSION_TTL))\n"
           '    def logout(self):\n'
           "        if self.headers.get('Origin')!=PUBLIC_URL: self.send({'error':'Invalid origin'},403); return\n"
           '        try:\n'
           "            token=SimpleCookie(self.headers.get('Cookie',''))['__Host-trade_session'].value\n"
           '            with LOGIN_LOCK: SESSIONS.pop(token,None)\n'
           '        except (KeyError,CookieError): pass\n'
           "        self.redirect('/login','__Host-trade_session=; Path=/; Secure; HttpOnly; SameSite=Strict; "
           "Max-Age=0')\n"
           '    def do_HEAD(self):\n'
           "        self.send_response(200 if urlsplit(self.path).path=='/healthz' else 303); "
           "self.send_header('Content-Length','0')\n"
           "        if urlsplit(self.path).path!='/healthz': self.send_header('Location','/login')\n"
           '        self.end_headers()\n'
           '\n'
           '    def send(self,obj,status=200):\n'
           '        body=json.dumps(obj,allow_nan=False).encode(); self.send_response(status); '
           "self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(body))); "
           "self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(body)\n"
           '    def do_GET(self):\n'
           '        self.path=urlsplit(self.path).path\n'
           "        if self.path=='/login':\n"
           "            if self.session_valid(): self.redirect('/')\n"
           '            else: self.login_page()\n'
           '            return\n'
           "        if self.path=='/healthz': self.send({'status':'ok'}); return\n"
           '        if not self.authorized(): return\n'
           "        if self.path in ('/','/app.js','/style.css'):\n"
           '            '
           "file=ROOT/'static'/({'/':'index.html','/app.js':'app.js','/style.css':'style.css'}[self.path]); "
           'body=file.read_bytes(); self.send_response(200); '
           "self.send_header('Content-Type',{'/':'text/html','/app.js':'application/javascript','/style.css':'text/css'}[self.path]); "
           "self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body); return\n"
           "        if self.path=='/api/market/history-demo': self.send(market.historical_demo()); return\n"
           "        if self.path=='/api/market/status': self.send({'configured':market.configured()}); return\n"
           '        with LOCK:\n'
           "            if self.path=='/api/data': self.send(dict(source=SOURCE,rows=DATA)); return\n"
           "            if self.path=='/api/account':\n"
           "                with connect() as c: self.send(account(c,DATA[-1]['close'])); return\n"
           "        self.send({'error':'Not found'},404)\n"
           '    def do_POST(self):\n'
           '        self.path=urlsplit(self.path).path\n'
           "        if self.path=='/login': self.login(); return\n"
           "        if self.path=='/logout': self.logout(); return\n"
           '        if not self.authorized(): return\n'
           '        global DATA,SOURCE\n'
           '        try:\n'
           "            size=int(self.headers.get('Content-Length','0'))\n"
           "            if not 0<size<=5_000_000: raise ValueError('Invalid request size.')\n"
           '            # Local-only application; require JSON to prevent cross-origin form submissions.\n'
           "            if self.headers.get('Content-Type','').split(';')[0]!='application/json': raise "
           "ValueError('JSON required.')\n"
           "            origin=self.headers.get('Origin'); host=self.headers.get('Host','')\n"
           "            if WEB_MODE and origin!=PUBLIC_URL: raise ValueError('Same-origin HTTPS browser request "
           "required.')\n"
           "            if not WEB_MODE and origin and origin!=f'http://{host}': raise ValueError('Cross-origin "
           "request rejected.')\n"
           '            body=json.loads(self.rfile.read(size))\n'
           "            if self.path=='/api/market/quotes': self.send(market.quotes(body['keys'])); return\n"
           "            if self.path=='/api/market/analyze': self.send(market.analyze(body['key'])); return\n"
           '            with LOCK:\n'
           "                if self.path=='/api/backtest':\n"
           '                    args={k:float(body[k]) for k in '
           "('capital','allocation','threshold','cost_bps','stop')}; self.send(backtest(DATA,**args)); return\n"
           "                if self.path in ('/api/import','/api/demo'):\n"
           "                    rows=parse_csv(body['csv']) if self.path=='/api/import' else demo_data(); "
           "source='Uploaded daily CSV (unverified)' if self.path=='/api/import' else 'Synthetic demo (not real market "
           "data)'\n"
           '                    with connect() as c:\n'
           "                        r=c.execute('SELECT qty FROM account').fetchone();\n"
           "                        if r['qty']: raise ValueError('Close your paper position before changing data.')\n"
           "                    tmp=DATA_FILE.with_suffix('.tmp'); "
           'tmp.write_text(json.dumps(dict(rows=rows,source=source))); tmp.replace(DATA_FILE)\n'
           '                    DATA,SOURCE=rows,source; self.send(dict(source=SOURCE,rows=DATA)); return\n'
           "                if self.path=='/api/order': self.send(paper_order(body['side'],body['qty'])); return\n"
           "                if self.path=='/api/reset':\n"
           '                    with connect() as c:\n'
           "                        c.execute('DELETE FROM orders'); c.execute('UPDATE account SET cash=100000,qty=0 "
           "WHERE id=1'); self.send(account(c,DATA[-1]['close'])); return\n"
           "                self.send({'error':'Not found'},404)\n"
           "        except market.MarketError as e: self.send({'error':str(e)},503)\n"
           "        except (ValueError,KeyError,TypeError,OverflowError) as e: self.send({'error':str(e)},400)\n"
           "        except Exception as e: self.log_error('%s',e); self.send({'error':'Internal error; check "
           "terminal.'},500)\n"
           '\n'
           "if __name__=='__main__':\n"
           "    if WEB_MODE and (len(PASSWORD)<20 or not USER or ':' in USER or urlsplit(PUBLIC_URL).scheme!='https' "
           'or not urlsplit(PUBLIC_URL).netloc):\n'
           "        raise SystemExit('Web mode requires a 20+ character TRADING_PASSWORD, valid username, and HTTPS "
           "public URL.')\n"
           "    bind='0.0.0.0' if WEB_MODE else '127.0.0.1'\n"
           "    port=int(os.environ.get('PORT','8000'))\n"
           "    print(f'AI Trading Lab listening on {bind}:{port} (paper trading only)',flush=True)\n"
           '    ThreadingHTTPServer((bind,port),Handler).serve_forever()\n',
 'engine.py': '"""Educational daily-bar model and cash-only simulator. No external dependencies."""\n'
              'import csv, io, math, random, statistics\n'
              'from datetime import date, timedelta\n'
              '\n'
              'def demo_data(n=520):\n'
              '    rng=random.Random(42); rows=[]; p=100.; d=date(2024,1,1)\n'
              '    while len(rows)<n:\n'
              '        if d.weekday()<5:\n'
              '            o=p*(1+rng.gauss(0,.003)); drift=.0015*math.sin(len(rows)/30)\n'
              '            c=max(1.,o*(1+drift+rng.gauss(0,.012)))\n'
              '            '
              'rows.append(dict(date=d.isoformat(),open=round(o,4),high=round(max(o,c)*1.008,4),low=round(min(o,c)*.992,4),close=round(c,4),volume=rng.randint(100000,500000))); '
              'p=c\n'
              '        d+=timedelta(days=1)\n'
              '    return rows\n'
              '\n'
              'def parse_csv(raw):\n'
              "    reader=csv.DictReader(io.StringIO(raw.lstrip('\\ufeff')))\n"
              "    if not reader.fieldnames: raise ValueError('CSV is empty.')\n"
              '    rows=[]\n'
              '    for r in reader:\n'
              '        r={k.strip().lower():v for k,v in r.items() if k is not None}\n'
              "        d=date.fromisoformat(r['date'].strip()).isoformat()\n"
              "        vals={k:float(r[k]) for k in ('open','high','low','close','volume')}\n"
              '        if not all(math.isfinite(v) for v in vals.values()) or min(vals[k] for k in '
              "('open','high','low','close'))<=0 or vals['volume']<0: raise ValueError('Invalid price or volume.')\n"
              "        if vals['high']<max(vals['open'],vals['close']) or vals['low']>min(vals['open'],vals['close']): "
              "raise ValueError('Invalid OHLC range.')\n"
              '        rows.append(dict(date=d,**vals))\n'
              "    rows.sort(key=lambda r:r['date'])\n"
              "    if len(rows)<150 or len(rows)>20000: raise ValueError('Provide 150–20,000 daily bars.')\n"
              "    if len({r['date'] for r in rows})!=len(rows): raise ValueError('Duplicate dates.')\n"
              '    return rows\n'
              '\n'
              'def features(rows,i):\n'
              "    c=[r['close'] for r in rows[i-19:i+1]]\n"
              '    p=c[-1]; prev=c[-2]; returns=[c[j]/c[j-1]-1 for j in range(1,len(c))]\n'
              '    up=sum(max(x,0) for x in returns[-14:]); down=sum(max(-x,0) for x in returns[-14:]); '
              'rsi=(up/(up+down)-.5) if up+down else 0\n'
              '    return '
              '[p/prev-1,p/c[-6]-1,p/statistics.mean(c[-5:])-1,p/statistics.mean(c)-1,statistics.pstdev(returns),rsi]\n'
              '\n'
              'def sigmoid(x): return 1/(1+math.exp(-max(-35,min(35,x))))\n'
              '\n'
              'def train(xs,ys):\n'
              '    means=[statistics.mean(col) for col in zip(*xs)]; scales=[max(statistics.pstdev(col),1e-8) for col '
              'in zip(*xs)]\n'
              '    xx=[[1]+[(v-m)/s for v,m,s in zip(x,means,scales)] for x in xs]; w=[0.]*len(xx[0]); n=len(xx)\n'
              '    for _ in range(100):\n'
              '        g=[0.]*len(w)\n'
              '        for x,y in zip(xx,ys):\n'
              '            e=sigmoid(sum(a*b for a,b in zip(x,w)))-y\n'
              '            for j,v in enumerate(x): g[j]+=e*v\n'
              '        w=[v-.15*(g[j]/n+(.02*v if j else 0)) for j,v in enumerate(w)]\n'
              '    return means,scales,w\n'
              '\n'
              'def predict(model,x):\n'
              '    m,s,w=model; return sigmoid(w[0]+sum(a*(v-b)/c for a,v,b,c in zip(w[1:],x,m,s)))\n'
              '\n'
              'def model_at(rows,i,cache):\n'
              '    # Target is next session open-to-close direction. All labels precede prediction date or end on that '
              'date.\n'
              '    start=max(19,i-250); ids=range(start,i)\n'
              "    return train([cache[j] for j in ids],[int(rows[j+1]['close']>rows[j+1]['open']) for j in ids])\n"
              '\n'
              'def backtest(rows,capital=100000,allocation=.2,threshold=.55,cost_bps=10,stop=.02,training_bars=None):\n'
              '    if not (100<=capital<=1e9 and .01<=allocation<=1 and .5<=threshold<=.9 and 0<=cost_bps<=100 and '
              ".005<=stop<=.2): raise ValueError('Parameters outside allowed ranges.')\n"
              "    if len(rows)<150: raise ValueError('At least 150 bars required.')\n"
              '    cache={i:features(rows,i) for i in range(19,len(rows))}; equity=capital; peak=capital; maxdd=0.; '
              'trades=[]; curve=[]; accuracy=[]; fee=cost_bps/10000; start=max(100,int(len(rows)*.65)) if '
              'training_bars is None else training_bars; model=None; prior=capital; daily=[]\n'
              '    if type(start) is not int or not 100<=start<len(rows)-1: raise ValueError("Invalid training '
              'window.")\n'
              '    for i in range(start,len(rows)-1):\n'
              '        if model is None or (i-start)%20==0: model=model_at(rows,i,cache)\n'
              "        prob=predict(model,cache[i]); r=rows[i+1]; actual=int(r['close']>r['open']); "
              'accuracy.append(int((prob>=.5)==bool(actual)))\n'
              '        if prob>=threshold:\n'
              "            qty=int(equity*allocation/(r['open']*(1+fee)))\n"
              '            if qty>0:\n'
              "                entry=r['open']; stop_price=entry*(1-stop); exit_price=stop_price if "
              "r['low']<=stop_price else r['close']; reason='stop' if r['low']<=stop_price else 'session close'\n"
              '                pnl=qty*(exit_price-entry)-qty*(entry+exit_price)*fee; equity+=pnl\n'
              '                '
              "trades.append(dict(date=r['date'],quantity=qty,entry=round(entry,2),exit=round(exit_price,2),pnl=round(pnl,2),probability=round(prob,4),reason=reason))\n"
              '        peak=max(peak,equity); maxdd=max(maxdd,1-equity/peak); daily.append(equity/prior-1); '
              'prior=equity\n'
              '        '
              "curve.append(dict(date=r['date'],equity=round(equity,2),benchmark=round(capital*r['close']/rows[start]['close'],2),probability=round(prob,4)))\n"
              "    wins=sum(t['pnl']>0 for t in trades); sd=statistics.pstdev(daily) if daily else 0\n"
              '    latest=len(rows)-1; p=predict(model_at(rows,latest,cache),cache[latest]);\n'
              '    return '
              'dict(metrics=dict(capital=capital,equity=round(equity,2),return_pct=round((equity/capital-1)*100,2),max_drawdown=round(maxdd*100,2),trades=len(trades),win_rate=round(wins/len(trades)*100,2) '
              'if trades else '
              '0,accuracy=round(statistics.mean(accuracy)*100,2),sharpe=round(statistics.mean(daily)/sd*math.sqrt(252),2) '
              'if sd else '
              "None,benchmark_return=round((curve[-1]['benchmark']/capital-1)*100,2)),curve=curve,trades=trades,signal=dict(probability=round(p,4),action='LONG "
              "CANDIDATE' if p>=threshold else "
              "'HOLD',date=rows[-1]['date']),bars=len(rows),test_start=rows[start+1]['date'])\n",
 'market.py': '"""Read-only Upstox market data integration. Never sends orders."""\n'
              'import os, re, json, math, statistics, csv, io\n'
              'from datetime import datetime, timedelta, timezone\n'
              'from urllib.request import Request, urlopen\n'
              'from urllib.parse import quote, urlencode\n'
              'from urllib.error import HTTPError, URLError\n'
              'from engine import parse_csv, backtest, demo_data\n'
              '\n'
              'IST=timezone(timedelta(hours=5,minutes=30))\n'
              "BASE='https://api.upstox.com'\n"
              "KEY=re.compile(r'(?:NSE_EQ|BSE_EQ)\\|[A-Z]{2}[A-Z0-9]{9}[0-9]')\n"
              "DEFAULT='NSE_EQ|INE002A01018'\n"
              'class MarketError(Exception): pass\n'
              '\n'
              "def configured(): return bool(os.environ.get('UPSTOX_ACCESS_TOKEN','').strip())\n"
              'def instrument(key):\n'
              "    if not isinstance(key,str) or not KEY.fullmatch(key): raise ValueError('Use NSE_EQ|ISIN or "
              "BSE_EQ|ISIN (12-character ISIN).')\n"
              '    return key\n'
              '\n'
              'def request(path):\n'
              "    token=os.environ.get('UPSTOX_ACCESS_TOKEN','').strip()\n"
              "    if not token: raise MarketError('Set UPSTOX_ACCESS_TOKEN locally and restart the app. No real "
              "quotes are available without credentials.')\n"
              '    try:\n'
              "        with urlopen(Request(BASE+path,headers={'Authorization':'Bearer "
              "'+token,'Accept':'application/json'}),timeout=12) as response:\n"
              '            data=json.loads(response.read(8_000_001))\n'
              '    except HTTPError as e:\n'
              "        messages={401:'Access token invalid or expired. Renew it and restart.',403:'Market data access "
              "denied. Check account permissions.',429:'Provider rate limit reached. Try again later.',404:'Instrument "
              "or endpoint unavailable.'}\n"
              "        raise MarketError(messages.get(e.code,f'Market provider returned HTTP {e.code}.')) from None\n"
              "    except (URLError,TimeoutError,ValueError,OSError): raise MarketError('Market provider unavailable "
              "or returned invalid data.') from None\n"
              "    if not isinstance(data,dict) or data.get('status')!='success' or not "
              "isinstance(data.get('data'),dict): raise MarketError('Market provider did not return successful "
              "data.')\n"
              "    return data['data']\n"
              '\n'
              'def number(value):\n'
              '    try: v=float(value); return v if math.isfinite(v) else None\n'
              '    except (ValueError,TypeError,OverflowError): return None\n'
              '\n'
              'def stamp(value):\n'
              '    try:\n'
              '        if isinstance(value,(int,float)) or str(value).isdigit():\n'
              '            v=float(value); return datetime.fromtimestamp(v/1000 if v>1e11 else v,tz=timezone.utc)\n'
              "        t=datetime.fromisoformat(str(value).replace('Z','+00:00')); return t if t.tzinfo else "
              't.replace(tzinfo=IST)\n'
              '    except (ValueError,TypeError,OverflowError,OSError): return None\n'
              '\n'
              'def quotes(keys):\n'
              "    if not isinstance(keys,list) or not 1<=len(keys)<=10: raise ValueError('Request 1–10 "
              "instruments.')\n"
              '    keys=list(dict.fromkeys(instrument(k) for k in keys))\n'
              "    raw=request('/v2/market-quote/quotes?'+urlencode({'instrument_key':','.join(keys)}))\n"
              '    now=datetime.now(timezone.utc); rows=[]\n'
              '    for k in keys:\n'
              "        q=next((v for v in raw.values() if isinstance(v,dict) and v.get('instrument_token')==k),None)\n"
              "        if q is None: rows.append({'key':k,'error':'No matching quote returned'}); continue\n"
              "        ltp=number(q.get('last_price')); change=number(q.get('net_change')); prev=ltp-change if ltp is "
              'not None and change is not None else None\n'
              "        ts=stamp(q.get('timestamp')); trade=stamp(q.get('last_trade_time')); "
              'age=(now-ts).total_seconds() if ts else None\n'
              "        rows.append(dict(key=k,symbol=q.get('symbol') or "
              'k,last_price=ltp,change=change,change_pct=round(change/prev*100,2) if prev and prev>0 else '
              "None,volume=number(q.get('volume')),quote_time=ts.astimezone(IST).isoformat() if ts else "
              'None,last_trade_time=trade.astimezone(IST).isoformat() if trade else None,age_seconds=round(age) if age '
              "is not None else None,freshness='Recent provider timestamp' if age is not None and -5<=age<=90 else "
              "'Old or unknown timestamp'))\n"
              "    return dict(source='Upstox REST quote "
              "snapshots',received_at=now.astimezone(IST).isoformat(),quotes=rows)\n"
              '\n'
              'def history_window(today=None):\n'
              '    today=today or datetime.now(IST).date()\n'
              '    end=today-timedelta(days=1)\n'
              '    try: start=today.replace(year=today.year-5)\n'
              '    except ValueError: start=today.replace(year=today.year-5,day=28)\n'
              '    return start,end\n'
              '\n'
              'def history(key):\n'
              '    key=instrument(key); start,end=history_window()\n'
              "    raw=request('/v3/historical-candle/'+quote(key,safe='')+f'/days/1/{end}/{start}')\n"
              "    candles=raw.get('candles'); rows=[]\n"
              "    if not isinstance(candles,list): raise MarketError('Missing candle data.')\n"
              '    for c in candles:\n'
              "        if not isinstance(c,list) or len(c)<6: raise MarketError('Invalid candle format.')\n"
              '        t=stamp(c[0]);\n'
              "        if t is None: raise MarketError('Invalid candle timestamp.')\n"
              '        day=t.astimezone(IST).date()\n'
              '        if start<=day<=end: '
              "rows.append(dict(zip(('date','open','high','low','close','volume'),[day.isoformat(),*c[1:6]])))\n"
              "    f=io.StringIO(); w=csv.DictWriter(f,fieldnames=['date','open','high','low','close','volume']); "
              'w.writeheader(); w.writerows(rows)\n'
              '    try: return parse_csv(f.getvalue())\n'
              "    except (ValueError,TypeError,KeyError) as e: raise MarketError('Historical data insufficient or "
              "invalid: '+str(e)) from None\n"
              '\n'
              'def daily_analysis(rows):\n'
              '    out=[]; closes=[]; returns=[]; years={}\n'
              '    for i,r in enumerate(rows):\n'
              "        o,h,l,c=(r[k] for k in ('open','high','low','close'))\n"
              '        prev=closes[-1] if closes else None\n'
              '        closes.append(c)\n'
              '        if prev is not None: returns.append(c/prev-1)\n'
              '        span=h-l; body=abs(c-o); lower=min(o,c)-l; upper=h-max(o,c)\n'
              "        pattern='Doji' if span and body<=.1*span else 'Long lower wick' if span and lower>=2*body and "
              "upper<=body else 'Long upper wick' if span and upper>=2*body and lower<=body else 'Bullish' if c>o else "
              "'Bearish' if c<o else 'Flat'\n"
              '        changes=[b-a for a,b in zip(closes[-15:-1],closes[-14:])] if i>=14 else []\n'
              '        up=sum(max(x,0) for x in changes); down=sum(max(-x,0) for x in changes)\n'
              '        out.append(dict(r,change_pct=round((c/prev-1)*100,4) if prev else '
              'None,sma20=round(statistics.mean(closes[-20:]),4) if i>=19 else '
              'None,sma50=round(statistics.mean(closes[-50:]),4) if i>=49 else None,rsi14=round(100*up/(up+down) if '
              'up+down else 50,2) if changes else '
              'None,volatility=round(statistics.pstdev(returns[-20:])*math.sqrt(252)*100,2) if len(returns)>=20 else '
              'None,pattern=pattern))\n'
              "        y=r['date'][:4]\n"
              '        if y not in years: '
              "years[y]=dict(year=y,bars=0,first_date=r['date'],first_close=c,high=h,low=l)\n"
              '        v=years[y]; '
              "v.update(bars=v['bars']+1,last_date=r['date'],last_close=c,high=max(v['high'],h),low=min(v['low'],l))\n"
              "    for v in years.values(): v['return_pct']=round((v['last_close']/v['first_close']-1)*100,2)\n"
              '    return out,list(years.values())\n'
              '\n'
              'def analyze_rows(rows,key,source,requested_start,requested_end):\n'
              "    daily,years=daily_analysis(rows); c=[r['close'] for r in rows]; latest=daily[-1]\n"
              '    # Preserve a chronological warm-up; test the remaining period, not the training interval.\n'
              '    result=backtest(rows,training_bars=min(250,max(100,int(len(rows)*.65))))\n'
              "    historical={p['date']:p for p in result['curve']}\n"
              '    for row in daily:\n'
              "        point=historical.get(row['date']); row['prior_ai_probability']=point['probability'] if point "
              'else None\n'
              '    return '
              "dict(key=key,source=source,requested_start=str(requested_start),requested_end=str(requested_end),last_date=rows[-1]['date'],first_date=rows[0]['date'],bars=len(rows),last_close=c[-1],sma20=latest['sma20'],sma50=latest['sma50'],rsi14=latest['rsi14'],volatility=latest['volatility'],period_return=round((c[-1]/c[0]-1)*100,2),period_high=max(r['high'] "
              "for r in rows),period_low=min(r['low'] for r in "
              "rows),signal=result['signal'],metrics=result['metrics'],test_start=result['test_start'],candles=daily,years=years,prices=[dict(date=r['date'],close=r['close']) "
              'for r in rows])\n'
              '\n'
              'def analyze(key):\n'
              '    start,end=history_window()\n'
              "    return analyze_rows(history(key),key,'Upstox historical daily candles',start,end)\n"
              '\n'
              'def historical_demo():\n'
              '    # Weekday-only synthetic example, not exchange sessions or prices.\n'
              '    start,end=history_window(); days=[]; day=start\n'
              '    while day<=end:\n'
              '        if day.weekday()<5: days.append(day.isoformat())\n'
              '        day+=timedelta(days=1)\n'
              '    rows=demo_data(len(days))\n'
              "    for row,day in zip(rows,days): row['date']=day\n"
              "    return analyze_rows(rows,'DEMO','Synthetic five-year example (NOT market data)',start,end)\n",
 'static/index.html': '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
                      'content="width=device-width,initial-scale=1"><title>AI Trading Lab 4.0</title><link '
                      'rel="stylesheet" href="/style.css"></head><body>\n'
                      '<header><div><small>QUANT RESEARCH WORKSPACE</small><h1>AI Trading Lab 4.0</h1><p>Research '
                      'strategies. Test assumptions. Practice safely.</p></div><span class="pill">● PAPER MODE · NO '
                      'LIVE ORDERS</span><form method="post" action="/logout"><button type="submit" '
                      'class="secondary">Sign out</button></form></header>\n'
                      '<main><section class="panel" id="market-panel"><div class="sectionhead"><div><small>CONNECTED '
                      'MARKET RESEARCH</small><h2>NSE &amp; BSE market monitor</h2><p>Upstox quote snapshots · '
                      'Read-only · No order access</p></div><span class="pill" id="connection">Checking '
                      'configuration…</span></div>\n'
                      '<p id="market-status" role="status" aria-live="polite">Configure your server-side access token '
                      'to enable market data.</p>\n'
                      '<form id="market-form" class="market-form"><label>Exchange<select id="exchange"><option '
                      'value="NSE_EQ">NSE</option><option value="BSE_EQ">BSE</option></select></label><label>Stock '
                      'ISIN<input id="isin" maxlength="12" value="INE002A01018" required '
                      'pattern="[A-Z]{2}[A-Z0-9]{9}[0-9]"></label><label>Quick selection<select id="stock"><option '
                      'value="INE002A01018">Reliance Industries</option><option '
                      'value="INE009A01021">Infosys</option><option value="INE467B01029">TCS</option><option '
                      'value="INE040A01034">HDFC Bank</option><option value="INE062A01020">SBI</option><option '
                      'value="custom">Custom ISIN</option></select></label><button type="submit" '
                      'id="market-analyze">Analyze 5 years</button></form>\n'
                      '<div class="actions"><button id="quote-refresh" class="secondary">Refresh NSE &amp; BSE '
                      'quotes</button><label class="auto-label"><input type="checkbox" id="auto-refresh"> Auto-refresh '
                      'every 30 seconds</label></div>\n'
                      '<div class="tablewrap"><table><thead><tr><th>Instrument</th><th>Last '
                      'price</th><th>Change</th><th>Volume</th><th>Last trade (IST)</th><th>Quote timestamp '
                      '(IST)</th><th>Freshness</th></tr></thead><tbody id="market-quotes"></tbody></table></div>\n'
                      '<p id="quote-time"></p><button id="history-demo" class="secondary">Try synthetic 5-year '
                      'history</button><p id="analysis-note">Analysis uses completed daily candles through yesterday, '
                      'not intraday ticks. Quotes do not change the existing paper account.</p><div class="stats" '
                      'id="market-analysis"></div><div id="history-controls" hidden><h3>Daily candlestick '
                      'explorer</h3><div class="actions"><label>Visible sessions<select id="history-range"><option '
                      'value="30">30 sessions</option><option value="90" selected>90 sessions</option><option '
                      'value="252">252 sessions</option><option value="all">All daily '
                      'candles</option></select></label><label>Window ending on<input type="date" '
                      'id="history-end"></label><label>Inspect session<input type="date" '
                      'id="history-day"></label><button type="button" id="history-export" class="secondary">Export '
                      'daily analysis CSV</button></div><p id="history-window"></p><div '
                      'class="history-chart-wrap"><svg id="market-chart" viewBox="0 0 1000 340" role="img" '
                      'aria-label="Daily OHLC candlesticks and volume"></svg></div><p>Green: close above open · Red: '
                      'close below open · Blue: SMA20 · Amber: SMA50 · Lower panel: volume</p><div id="candle-detail" '
                      'class="stats"></div><h3>Year-by-year price summary</h3><div '
                      'class="tablewrap"><table><thead><tr><th>Year</th><th>Sessions</th><th>First date</th><th>Last '
                      'date</th><th>High</th><th>Low</th><th>Close-to-close return</th></tr></thead><tbody '
                      'id="history-years"></tbody></table></div></div><p id="model-note"></p></section><section '
                      'class="panel data"><div><h2>Market data</h2><p id="source">Loading…</p><small>Daily OHLCV · INR '
                      'assumed · single instrument</small></div><div class="actions"><label class="btn '
                      'secondary">Import CSV<input id="file" type="file" accept=".csv" hidden></label><button '
                      'id="demo" class="secondary">Load demo</button></div></section><div id="message" role="status" '
                      'aria-live="polite"></div>\n'
                      '<section class="cards" id="metrics"><article><small>Backtest '
                      'equity</small><strong>—</strong></article><article><small>Strategy '
                      'return</small><strong>—</strong></article><article><small>Max '
                      'drawdown</small><strong>—</strong></article><article><small>AI next-session '
                      'probability</small><strong>—</strong></article></section>\n'
                      '<div class="layout"><section class="panel"><div class="sectionhead"><div><h2>Strategy '
                      'performance</h2><p id="period">Run a backtest to view the held-out test period.</p></div><span '
                      'class="legend"><i></i> Strategy <i></i> Buy & hold</span></div><svg id="chart" viewBox="0 0 720 '
                      '270" role="img" aria-label="Equity and benchmark chart"></svg><div class="stats" '
                      'id="stats"></div></section>\n'
                      '<section class="panel"><h2>Strategy settings</h2><p>Logistic regression · long-only intraday '
                      'simulation</p><form id="settings"><label>Starting capital (₹)<input name="capital" '
                      'type="number" min="100" max="1000000000" value="100000" required></label><label>Capital '
                      'allocated per trade (%)<input name="allocation" type="number" min="1" max="100" value="20" '
                      'required></label><label>AI probability threshold (%)<input name="threshold" type="number" '
                      'min="50" max="90" value="55" required></label><label>Cost per side (basis points)<input '
                      'name="cost_bps" type="number" min="0" max="100" value="10" required></label><label>Stop loss '
                      '(%)<input name="stop" type="number" min="0.5" max="20" step="0.5" value="2" '
                      'required></label><button type="submit" id="run">Run AI '
                      'backtest</button></form></section></div>\n'
                      '<section class="panel"><h2>Paper trading account</h2><p>Manual simulated fills at the last '
                      'imported closing price, not live prices. Position limit 25% of equity; 0.1% simulated fee per '
                      'side.</p><div class="stats" id="account"></div><form id="order" '
                      'class="order"><label>Quantity<input name="qty" type="number" value="1" min="1" max="100000" '
                      'required></label><button type="submit" value="BUY">Paper buy</button><button type="submit" '
                      'value="SELL" class="sell">Paper sell</button><button type="button" id="reset" '
                      'class="secondary">Reset account</button></form><div '
                      'class="tablewrap"><table><thead><tr><th>Time '
                      '(UTC)</th><th>Side</th><th>Qty</th><th>Price</th><th>Fee</th><th>Data '
                      'source</th></tr></thead><tbody id="orders"></tbody></table></div></section>\n'
                      '<section class="panel"><h2>Backtest trade history</h2><p>Most recent 100 simulated trades. Buy '
                      'at next session open; exit at stop or session close.</p><div '
                      'class="tablewrap"><table><thead><tr><th>Date</th><th>Qty</th><th>Entry</th><th>Exit</th><th>P&amp;L</th><th>AI '
                      'probability</th><th>Exit reason</th></tr></thead><tbody '
                      'id="trades"></tbody></table></div></section>\n'
                      '<footer>Educational research only. Synthetic results do not predict real performance. '
                      'Historical simulation assumes stop fills without additional slippage; actual losses may be '
                      'greater. Read-only market data connector. No automated real-money '
                      'execution.</footer></main><script src="/app.js"></script></body></html>\n',
 'static/style.css': ':root{color-scheme:dark;--bg:#0b1220;--panel:#111d2e;--line:#26364a;--text:#e8eef6;--muted:#a2b0c3;--accent:#56e2b0;--blue:#82aaff}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px '
                     'system-ui,sans-serif}header{padding:32px max(24px,calc((100vw - '
                     '1250px)/2));display:flex;justify-content:space-between;align-items:center;gap:20px;border-bottom:1px '
                     'solid var(--line);background:#0f1928}header '
                     'small{color:var(--accent);letter-spacing:2px;font-weight:700}h1{font-size:36px;margin:5px '
                     '0}h2{font-size:19px;margin:0 0 7px}p{margin:0 0 '
                     '12px;color:var(--muted);line-height:1.5}small{color:var(--muted)}.pill{color:var(--accent);border:1px '
                     'solid #28644f;padding:10px '
                     '14px;border-radius:30px;font-size:11px;font-weight:700;white-space:nowrap}main{max-width:1298px;margin:auto;padding:24px}.panel,.cards '
                     'article{background:var(--panel);border:1px solid '
                     'var(--line);border-radius:14px;padding:20px;margin-bottom:18px}.data,.sectionhead{display:flex;justify-content:space-between;align-items:center;gap:12px}.actions,.order{display:flex;gap:10px;align-items:end;flex-wrap:wrap}button,.btn{font:inherit;font-weight:650;border:0;border-radius:8px;padding:12px '
                     '16px;background:var(--accent);color:#071b18;cursor:pointer;display:inline-block;white-space:nowrap}.secondary{background:#233247;color:var(--text);border:1px '
                     'solid '
                     '#3b4b61}.sell{background:#f0a1a1;color:#301010}button:disabled{opacity:.55;cursor:wait}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.cards '
                     'article '
                     'strong{display:block;font-size:26px;margin-top:8px;font-variant-numeric:tabular-nums}.layout{display:grid;grid-template-columns:2fr '
                     '1fr;gap:18px}.layout .panel{min-width:0}form '
                     'label{display:block;color:var(--muted);font-size:13px;margin-bottom:13px}input:not([type=file]){display:block;width:100%;padding:10px;margin-top:5px;color:var(--text);background:#0c1523;border:1px '
                     'solid #36485d;border-radius:7px;font:inherit}#settings '
                     'button{width:100%}#chart{width:100%;height:auto;min-height:180px}.legend{font-size:11px;color:var(--muted);white-space:nowrap}.legend '
                     'i{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--accent);margin:0 '
                     '4px 0 8px}.legend '
                     'i:nth-child(2){background:var(--blue)}.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(112px,1fr));gap:12px;margin:15px '
                     '0}.stats div{background:#0d1725;border-radius:8px;padding:12px}.stats '
                     'strong{display:block;margin-top:5px;font-size:18px}.order '
                     'label{margin:0;max-width:130px}.tablewrap{overflow:auto;margin-top:17px;max-height:330px}table{border-collapse:collapse;width:100%;white-space:nowrap;text-align:left;font-size:13px}td,th{padding:11px '
                     '10px;border-bottom:1px solid '
                     'var(--line)}th{color:var(--muted);position:sticky;top:0;background:var(--panel)}#message{min-height:18px;margin:0 '
                     '0 '
                     '10px;color:var(--accent)}#message.error{color:#f5abab}.positive{color:var(--accent)}.negative{color:#f0a1a1}footer{color:var(--muted);font-size:12px;padding:4px '
                     '0 '
                     '20px;line-height:1.6}@media(max-width:760px){header,.data,.sectionhead{align-items:start;flex-direction:column}header{padding:22px}main{padding:12px}.cards{grid-template-columns:1fr '
                     '1fr;gap:8px}.cards article{padding:12px}.cards article '
                     'strong{font-size:20px}.layout{grid-template-columns:1fr;gap:0}.panel{padding:15px}h1{font-size:30px}}\n'
                     '.market-form{display:grid;grid-template-columns:1fr 1.3fr 1.5fr '
                     'auto;gap:12px;align-items:end;margin:14px 0}.market-form label{margin:0}.market-form '
                     'select{display:block;width:100%;margin-top:5px;padding:10px;background:#0c1523;color:var(--text);border:1px '
                     'solid '
                     '#36485d;border-radius:7px;font:inherit}.auto-label{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:13px}.auto-label '
                     'input[type=checkbox]{width:auto;margin:0}#market-status{color:var(--accent)}#market-chart{width:100%;max-height:240px}#quote-time,#model-note{font-size:12px;margin-top:10px}#market-panel '
                     '.stats{grid-template-columns:repeat(auto-fit,minmax(140px,1fr))}@media(max-width:760px){.market-form{grid-template-columns:1fr '
                     '1fr}.market-form button{white-space:normal}}\n'
                     '\n'
                     '#history-controls[hidden]{display:none} #history-controls{margin-top:20px} #history-controls '
                     '.actions{display:flex;flex-wrap:wrap;align-items:end;gap:12px} '
                     '.history-chart-wrap{overflow-x:auto} '
                     '#market-chart{width:100%;min-width:640px;max-height:none;cursor:crosshair} #history-controls '
                     'h3{margin:18px 0 8px} #history-demo{margin:8px 0} #candle-detail{margin-top:12px}\n',
 'static/app.js': 'const $=s=>document.querySelector(s), '
                  "money=n=>Number(n).toLocaleString('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:2}), "
                  'pct=n=>`${Number(n).toFixed(2)}%`;\n'
                  'async function api(path,body){const r=await '
                  "fetch('/api/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const "
                  "d=await r.json();if(!r.ok)throw Error(d.error||'Request failed');return d}\n"
                  "function message(s,err=false){$('#message').textContent=s;$('#message').className=err?'error':''}\n"
                  'function cells(root,rows){root.replaceChildren();for(const row of rows){const '
                  "tr=document.createElement('tr');for(const v of row){const "
                  "td=document.createElement('td');td.textContent=v;tr.append(td)}root.append(tr)}}\n"
                  'function stats(root,entries){root.replaceChildren();for(const [name,value] of entries){const '
                  "d=document.createElement('div'),s=document.createElement('small'),b=document.createElement('strong');s.textContent=name;b.textContent=value;d.append(s,b);root.append(d)}}\n"
                  "function data(d){$('#source').textContent=`${d.source} · ${d.rows.length} bars · ${d.rows[0].date} "
                  'to ${d.rows.at(-1).date}`}\n'
                  "function draw(curve,capital){const svg=$('#chart');svg.replaceChildren();const "
                  'vals=[capital,...curve.flatMap(x=>[x.equity,x.benchmark])];let '
                  'lo=Math.min(...vals),hi=Math.max(...vals);const '
                  'pad=Math.max((hi-lo)*.1,capital*.002);lo-=pad;hi+=pad;const '
                  'x=i=>75+i/(curve.length)*(705-75),y=v=>20+(hi-v)/(hi-lo)*218;const el=(tag,attrs,txt)=>{const '
                  "e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of "
                  'Object.entries(attrs))e.setAttribute(k,v);if(txt)e.textContent=txt;svg.append(e);return e};for(let '
                  'j=0;j<=4;j++){let '
                  "v=lo+(hi-lo)*j/4;el('line',{x1:75,x2:705,y1:y(v),y2:y(v),stroke:'#28394c'});el('text',{x:66,y:y(v)+4,'text-anchor':'end',fill:'#a2b0c3','font-size':11},Math.round(v).toLocaleString('en-IN'))}for(const "
                  "[key,color] of [['benchmark','#82aaff'],['equity','#56e2b0']]){const "
                  "points=[[x(0),y(capital)],...curve.map((r,i)=>[x(i+1),y(r[key])])].map(a=>a.join(',')).join(' "
                  "');el('polyline',{points,fill:'none',stroke:color,'stroke-width':2.4,'stroke-linejoin':'round'})}el('text',{x:75,y:258,fill:'#a2b0c3','font-size':11},curve[0].date);el('text',{x:705,y:258,fill:'#a2b0c3','font-size':11,'text-anchor':'end'},curve.at(-1).date)}\n"
                  'function render(r){const m=r.metrics;const '
                  "v=[money(m.equity),pct(m.return_pct),pct(m.max_drawdown),pct(r.signal.probability*100)];document.querySelectorAll('#metrics "
                  "strong').forEach((el,i)=>el.textContent=v[i]);$('#period').textContent=`Out-of-sample test from "
                  '${r.test_start} · Latest model: ${r.signal.action} as of ${r.signal.date} (not '
                  "live)`;draw(r.curve,m.capital);stats($('#stats'),[['Trades',m.trades],['Win "
                  "rate',pct(m.win_rate)],['Direction accuracy',pct(m.accuracy)],['Sharpe',m.sharpe??'N/A'],['Buy & "
                  "hold',pct(m.benchmark_return)]]);cells($('#trades'),r.trades.slice(-100).reverse().map(t=>[t.date,t.quantity,money(t.entry),money(t.exit),money(t.pnl),pct(t.probability*100),t.reason]))}\n"
                  "function renderAccount(a){stats($('#account'),[['Paper equity',money(a.equity)],['Available "
                  "cash',money(a.cash)],['Shares held',a.quantity],['Last "
                  "close',money(a.price)]]);cells($('#orders'),a.orders.map(o=>[o.time,o.side,o.qty,money(o.price),money(o.fee),o.source]))}\n"
                  'let busy=false;async function '
                  "task(fn){if(busy)return;busy=true;document.querySelectorAll('button').forEach(b=>b.disabled=true);try{await "
                  "fn()}catch(e){message(e.message,true)}finally{busy=false;document.querySelectorAll('button').forEach(b=>b.disabled=false)}}\n"
                  "async function run(){message('Training and testing model…');const f=new "
                  "FormData($('#settings')),p=Object.fromEntries([...f].map(([k,v])=>[k,Number(v)]));for(const k of "
                  "['allocation','threshold','stop'])p[k]/=100;render(await api('backtest',p));message('Backtest "
                  "completed. Results are simulations, not trade recommendations.')}\n"
                  "$('#settings').addEventListener('submit',e=>{e.preventDefault();task(run)});$('#file').addEventListener('change',e=>{const "
                  "f=e.target.files[0];if(!f)return;task(async()=>{if(f.size>4_000_000)throw Error('CSV must be under "
                  "4 MB.');data(await api('import',{csv:await f.text()}));renderAccount(await api('account'));await "
                  "run()});e.target.value=''});$('#demo').onclick=()=>task(async()=>{data(await "
                  "api('demo',{}));renderAccount(await api('account'));await "
                  "run()});$('#order').onsubmit=e=>{e.preventDefault();const qty=Number(new "
                  "FormData(e.target).get('qty')),side=e.submitter.value;task(async()=>{renderAccount(await "
                  "api('order',{side,qty}));message('Simulated order recorded. No real money "
                  "used.')})};$('#reset').onclick=()=>{if(confirm('Reset simulated cash and delete paper order "
                  "history?'))task(async()=>{renderAccount(await api('reset',{}));message('Paper account "
                  "reset.')})};task(async()=>{data(await api('data'));renderAccount(await api('account'));await "
                  'run()});\n'
                  '\n'
                  '// Independent read-only market view; never alters the paper account.\n'
                  'let quoteBusy=false,analysisBusy=false,marketReady=false;\n'
                  "const showNum=n=>n==null?'—':Number(n).toLocaleString('en-IN',{maximumFractionDigits:2});\n"
                  "const showMoney=n=>n==null?'—':money(n);\n"
                  "const marketKey=()=>$('#exchange').value+'|'+$('#isin').value.trim().toUpperCase();\n"
                  "const marketMsg=s=>$('#market-status').textContent=s;\n"
                  'function localTime(s){return s?new '
                  "Date(s).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'}):'Unknown'}\n"
                  "$('#stock').onchange=()=>{if($('#stock').value!=='custom')$('#isin').value=$('#stock').value;clearMarket()};\n"
                  'function '
                  "clearMarket(){$('#market-quotes').replaceChildren();$('#market-analysis').replaceChildren();$('#history-controls').hidden=true; "
                  "historyResult=null;$('#model-note').textContent='';$('#quote-time').textContent='';$('#analysis-note').textContent='Select "
                  "a stock and analyze. Completed daily bars only.';}\n"
                  "$('#isin').oninput=()=>{$('#stock').value='custom';clearMarket()};$('#exchange').onchange=clearMarket;\n"
                  'async function refreshQuotes(){if(quoteBusy||!marketReady)return;quoteBusy=true;const '
                  "isin=$('#isin').value.trim().toUpperCase();try{const r=await "
                  "api('market/quotes',{keys:['NSE_EQ|'+isin,'BSE_EQ|'+isin]});if(isin!==$('#isin').value.trim().toUpperCase())return;cells($('#market-quotes'),r.quotes.map(q=>q.error?[q.key,q.error,'—','—','—','—','Unavailable']:[q.key+' "
                  '· '
                  "'+q.symbol,showMoney(q.last_price),q.change_pct==null?'—':pct(q.change_pct),showNum(q.volume),localTime(q.last_trade_time),localTime(q.quote_time),q.freshness+(q.age_seconds==null?'':` "
                  "(${q.age_seconds}s old at retrieval)`)]));$('#quote-time').textContent='Received "
                  "'+localTime(r.received_at)+' IST · Snapshot, not streaming. A recent quote timestamp does not "
                  "guarantee a recent trade.';marketMsg('Quote request succeeded. Check timestamps before interpreting "
                  "prices.')}catch(e){$('#market-quotes').replaceChildren();$('#quote-time').textContent='No current "
                  "quote available.';marketMsg(e.message)}finally{quoteBusy=false}}\n"
                  "$('#quote-refresh').onclick=refreshQuotes;\n"
                  "setInterval(()=>{if($('#auto-refresh').checked&&!document.hidden)refreshQuotes()},30000);\n"
                  'let historyResult=null;\n'
                  'function drawCandles(){\n'
                  " const rows=historyResult.candles, end=$('#history-end').value, range=$('#history-range').value;\n"
                  ' const eligible=rows.filter(r=>r.date<=end), '
                  "bars=range==='all'?eligible:eligible.slice(-Number(range));\n"
                  ' const '
                  "svg=$('#market-chart');svg.replaceChildren();if(!bars.length){$('#history-window').textContent='No "
                  "sessions in this window';return}\n"
                  " $('#history-window').textContent=`${bars.length} daily candles · ${bars[0].date} to "
                  '${bars.at(-1).date}`;\n'
                  ' const values=bars.flatMap(r=>[r.high,r.low,r.sma20,r.sma50].filter(v=>v!=null));let '
                  'lo=Math.min(...values),hi=Math.max(...values);if(hi===lo){hi+=1;lo-=1}\n'
                  ' const '
                  'step=900/bars.length,x=i=>75+(i+.5)*step,y=v=>15+(hi-v)/(hi-lo)*220,maxVol=Math.max(1,...bars.map(r=>r.volume));\n'
                  ' function el(tag,attrs,txt,parent=svg){const '
                  "e=document.createElementNS('http://www.w3.org/2000/svg',tag);Object.entries(attrs).forEach(([k,v])=>e.setAttribute(k,v));if(txt)e.textContent=txt;parent.append(e);return "
                  'e}\n'
                  ' for(let i=0;i<=4;i++){const '
                  "v=lo+(hi-lo)*i/4;el('line',{x1:75,x2:975,y1:y(v),y2:y(v),stroke:'#28394c'});el('text',{x:68,y:y(v)+4,'text-anchor':'end',fill:'#a2b0c3','font-size':12},showNum(v))}\n"
                  ' bars.forEach((r,i)=>{const '
                  "color=r.close>=r.open?'#56e2b0':'#ef8181',w=Math.max(.35,step*.68);const "
                  "g=el('g',{});el('line',{x1:x(i),x2:x(i),y1:y(r.high),y2:y(r.low),stroke:color,'stroke-width':Math.min(1.4,step*.6)},null,g);el('rect',{x:x(i)-w/2,y:Math.min(y(r.open),y(r.close)),width:w,height:Math.max(1,Math.abs(y(r.open)-y(r.close))),fill:color},null,g);el('rect',{x:x(i)-w/2,y:305-55*r.volume/maxVol,width:w,height:55*r.volume/maxVol,fill:color,opacity:.65},null,g);el('title',{},`${r.date} "
                  'O ${r.open} H ${r.high} L ${r.low} C ${r.close} V ${r.volume}`,g);if(i===0||i===bars.length-1|| '
                  "(bars.length>5&&i===Math.floor(bars.length/2)))el('text',{x:x(i),y:330,'text-anchor':i===0?'start':i===bars.length-1?'end':'middle',fill:'#a2b0c3','font-size':12},r.date)});\n"
                  " for(const [key,color] of [['sma20','#82aaff'],['sma50','#f5ba66']]){const "
                  "points=bars.map((r,i)=>r[key]==null?null:`${x(i)},${y(r[key])}`).filter(Boolean);if(points.length)el('polyline',{points:points.join(' "
                  "'),fill:'none',stroke:color,'stroke-width':1.5,'pointer-events':'none'})}\n"
                  ' svg.onclick=e=>{const pt=svg.createSVGPoint();pt.x=e.clientX;pt.y=e.clientY;const '
                  'matrix=svg.getScreenCTM();if(!matrix)return;const '
                  'v=pt.matrixTransform(matrix.inverse());if(v.x<75||v.x>975)return;const '
                  "i=Math.min(bars.length-1,Math.max(0,Math.floor((v.x-75)/step)));$('#history-day').value=bars[i].date;inspectCandle()};\n"
                  '}\n'
                  'function inspectCandle(){const '
                  "r=historyResult.candles.find(r=>r.date===$('#history-day').value);if(!r){stats($('#candle-detail'),[['Session','No "
                  'candle for this '
                  "date']]);return}stats($('#candle-detail'),[['Date',r.date],['Open',money(r.open)],['High',money(r.high)],['Low',money(r.low)],['Close',money(r.close)],['Volume',showNum(r.volume)],['Daily "
                  "change',r.change_pct==null?'—':pct(r.change_pct)],['Candle "
                  "shape',r.pattern],['SMA20',showMoney(r.sma20)],['SMA50',showMoney(r.sma50)],['RSI14',showNum(r.rsi14)],['Volatility',r.volatility==null?'—':pct(r.volatility)],['Prior-session "
                  "AI score',r.prior_ai_probability==null?'Training / "
                  "unavailable':pct(r.prior_ai_probability*100)]]);}\n"
                  "$('#history-range').onchange=()=>{if(historyResult)drawCandles()};$('#history-end').onchange=()=>{if(historyResult)drawCandles()};$('#history-day').onchange=()=>{if(historyResult)inspectCandle()};\n"
                  "$('#history-export').onclick=()=>{if(!historyResult)return;const "
                  'rows=historyResult.candles,keys=Object.keys(rows[0]);const '
                  "text=[keys.join(','),...rows.map(r=>keys.map(k=>r[k]??'').join(','))].join('\\n');const "
                  "url=URL.createObjectURL(new Blob([text],{type:'text/csv'}));const "
                  "a=document.createElement('a');a.href=url;a.download=historyResult.key.replace(/[^A-Za-z0-9_-]/g,'_')+'_daily_analysis.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};\n"
                  'function '
                  "renderHistory(r){historyResult=r;$('#history-controls').hidden=false;$('#analysis-note').textContent=`${r.key} "
                  '· ${r.bars} daily bars · Actual coverage ${r.first_date} to ${r.last_date} · Requested '
                  "${r.requested_start} to ${r.requested_end} · ${r.source}`;stats($('#market-analysis'),[['Last daily "
                  "close',money(r.last_close)],['Period price return',pct(r.period_return)],['Period "
                  "high',money(r.period_high)],['Period "
                  "low',money(r.period_low)],['SMA20',money(r.sma20)],['SMA50',money(r.sma50)],['RSI14 "
                  "(simple)',showNum(r.rsi14)],['Annualized volatility',pct(r.volatility)],['Model up "
                  "probability',pct(r.signal.probability*100)],['Test return',pct(r.metrics.return_pct)],['Test "
                  "drawdown',pct(r.metrics.max_drawdown)],['Test accuracy',pct(r.metrics.accuracy)],['Test "
                  "trades',r.metrics.trades]]);for(const id of ['history-end','history-day']){const "
                  "field=$('#'+id);field.min=r.first_date;field.max=r.last_date;field.value=r.last_date}cells($('#history-years'),r.years.map(y=>[y.year,y.bars,y.first_date,y.last_date,money(y.high),money(y.low),pct(y.return_pct)]));drawCandles();inspectCandle();$('#model-note').textContent=`Test "
                  'starts ${r.test_start}, after training warm-up. Prior-session scores estimate the next session '
                  'open-to-close direction; early rows have no score. Year returns use first and last available closes '
                  'of each year, not dividends. Corporate-action adjustment is provider-dependent. Today is excluded '
                  'from provider history. Candle shapes are descriptive, not trade signals. Not a recommendation.`;}\n'
                  'async function '
                  'loadHistory(demo){if(analysisBusy||(!demo&&!marketReady))return;analysisBusy=true;const '
                  "key=marketKey();$('#history-controls').hidden=true;historyResult=null;$('#market-analysis').replaceChildren();$('#model-note').textContent='';$('#analysis-note').textContent='Fetching "
                  "daily candles and training model…';try{const r=demo?await api('market/history-demo'):await "
                  "api('market/analyze',{key});if(key!==marketKey())return;renderHistory(r);if(!demo)refreshQuotes()}catch(e){$('#analysis-note').textContent=e.message}finally{analysisBusy=false}}\n"
                  "$('#market-form').onsubmit=e=>{e.preventDefault();if(!marketReady){$('#analysis-note').textContent='Configure "
                  "your Upstox token or try the synthetic five-year history.';return}loadHistory(false)};\n"
                  "$('#history-demo').onclick=()=>loadHistory(true);\n"
                  "api('market/status').then(r=>{marketReady=r.configured;$('#connection').textContent=marketReady?'TOKEN "
                  "CONFIGURED · NOT VERIFIED':'NOT CONNECTED';marketMsg(marketReady?'Refresh quotes to verify provider "
                  "access.':'Set UPSTOX_ACCESS_TOKEN in your local terminal, then restart. See "
                  "README.');if(marketReady)refreshQuotes()}).catch(e=>marketMsg(e.message));\n",
 'sample_market_data.csv': 'date,open,high,low,close,volume\n'
                           '2024-01-01,99.9568,100.7564,98.9514,99.7494,244194\n'
                           '2024-01-02,99.7546,101.2189,98.9566,100.4156,153736\n'
                           '2024-01-03,100.133,100.934,97.0882,97.8712,145580\n'
                           '2024-01-04,97.8083,98.5908,96.881,97.6623,149123\n'
                           '2024-01-05,97.7304,99.9074,96.9485,99.1144,113912\n'
                           '2024-01-08,98.6771,99.4666,97.2124,97.9964,467696\n'
                           '2024-01-09,97.7971,98.5795,96.8147,97.5955,408944\n'
                           '2024-01-10,97.4914,100.6472,96.7115,99.8484,497833\n'
                           '2024-01-11,100.0077,100.8078,97.5164,98.3028,278389\n'
                           '2024-01-12,98.2671,99.9122,97.4809,99.1192,276472\n'
                           '2024-01-15,99.352,100.8997,98.5572,100.0989,288208\n'
                           '2024-01-16,100.3339,101.1365,98.2551,99.0475,122780\n'
                           '2024-01-17,99.0007,99.7927,96.817,97.5978,298461\n'
                           '2024-01-18,97.8124,99.1253,97.0299,98.3386,429588\n'
                           '2024-01-19,97.9071,98.6903,95.6181,96.3892,402698\n'
                           '2024-01-22,96.4282,97.6836,95.6568,96.9083,446692\n'
                           '2024-01-23,96.9416,98.7516,96.1661,97.9679,141833\n'
                           '2024-01-24,98.3303,99.1169,95.769,96.5414,299295\n'
                           '2024-01-25,96.4694,98.9562,95.6976,98.1708,291277\n'
                           '2024-01-26,98.3148,100.1399,97.5283,99.3451,451364\n'
                           '2024-01-29,99.2706,102.9623,98.4764,102.1451,439757\n'
                           '2024-01-30,102.5371,104.221,101.7168,103.3939,380043\n'
                           '2024-01-31,103.3696,104.1966,101.9169,102.7388,298943\n'
                           '2024-02-01,102.651,106.3867,101.8298,105.5424,460795\n'
                           '2024-02-02,105.0918,105.9326,103.6976,104.5339,129327\n'
                           '2024-02-05,104.5444,105.818,103.7081,104.9782,265388\n'
                           '2024-02-06,104.8834,106.1165,104.0443,105.2743,397365\n'
                           '2024-02-07,105.4701,106.3139,103.9842,104.8228,443638\n'
                           '2024-02-08,104.1692,105.1417,103.3358,104.3073,437039\n'
                           '2024-02-09,104.0699,105.2845,103.2374,104.4489,229303\n'
                           '2024-02-12,104.4366,105.2721,102.1856,103.0096,491650\n'
                           '2024-02-13,102.4406,103.2602,100.432,101.2419,309400\n'
                           '2024-02-14,100.5655,104.6957,99.761,103.8647,172525\n'
                           '2024-02-15,103.729,104.6658,102.8991,103.8351,124702\n'
                           '2024-02-16,103.9504,104.782,102.7129,103.5413,183876\n'
                           '2024-02-19,103.6263,104.4553,101.692,102.5121,133306\n'
                           '2024-02-20,102.2019,104.2659,101.3843,103.4384,345392\n'
                           '2024-02-21,102.6261,103.4472,101.3576,102.175,106019\n'
                           '2024-02-22,102.1109,102.9278,100.896,101.7097,381527\n'
                           '2024-02-23,101.7126,102.5263,98.9732,99.7714,278349\n'
                           '2024-02-26,100.0157,101.7962,99.2156,100.9883,337881\n'
                           '2024-02-27,101.473,102.4751,100.6613,101.6618,477319\n'
                           '2024-02-28,101.6316,104.0396,100.8186,103.2139,193665\n'
                           '2024-02-29,103.0672,104.0176,102.2427,103.1921,427837\n'
                           '2024-03-01,103.0596,105.7367,102.2351,104.8975,419275\n'
                           '2024-03-04,104.9936,107.1582,104.1537,106.3077,184698\n'
                           '2024-03-05,105.7707,106.6169,104.5463,105.3894,378058\n'
                           '2024-03-06,105.762,106.6081,104.2393,105.08,356170\n'
                           '2024-03-07,105.7998,107.1655,104.9534,106.315,261225\n'
                           '2024-03-08,106.3306,108.2945,105.48,107.435,397458\n'
                           '2024-03-11,107.5639,108.4244,106.6854,107.5458,354798\n'
                           '2024-03-12,107.905,108.7683,103.9534,104.7918,379291\n'
                           '2024-03-13,104.8081,105.6466,103.4727,104.3072,349184\n'
                           '2024-03-14,104.4848,105.3207,103.5565,104.3916,376653\n'
                           '2024-03-15,104.6201,105.4571,102.9963,103.8269,211043\n'
                           '2024-03-18,104.2982,105.1326,102.7139,103.5423,461689\n'
                           '2024-03-19,103.6234,105.635,102.7944,104.7966,452157\n'
                           '2024-03-20,104.598,105.4348,102.8275,103.6568,371358\n'
                           '2024-03-21,103.4329,104.69,102.6054,103.8591,133568\n'
                           '2024-03-22,103.6409,106.0355,102.8118,105.1939,220646\n'
                           '2024-03-25,105.1617,106.067,104.3204,105.2252,471112\n'
                           '2024-03-26,105.0705,105.9111,103.7081,104.5445,116469\n'
                           '2024-03-27,104.6209,105.4579,103.5523,104.3874,224782\n'
                           '2024-03-28,104.3231,106.7253,103.4885,105.8782,382713\n'
                           '2024-03-29,106.3794,109.5926,105.5284,108.7228,399391\n'
                           '2024-04-01,108.5068,109.3749,107.3283,108.1939,347974\n'
                           '2024-04-02,108.2684,109.1346,106.7489,107.6098,150819\n'
                           '2024-04-03,107.4464,108.306,105.7069,106.5594,315535\n'
                           '2024-04-04,106.0538,107.4518,105.2054,106.599,453036\n'
                           '2024-04-05,106.3362,107.1869,104.1043,104.9439,131778\n'
                           '2024-04-08,104.7093,106.3237,103.8716,105.4799,157288\n'
                           '2024-04-09,105.4816,107.2659,104.6378,106.4145,335202\n'
                           '2024-04-10,106.5439,108.138,105.6916,107.2797,342550\n'
                           '2024-04-11,107.2806,111.1849,106.4224,110.3025,332328\n'
                           '2024-04-12,110.5348,111.419,107.3332,108.1988,151332\n'
                           '2024-04-15,109.372,111.9193,108.4971,111.0311,107737\n'
                           '2024-04-16,111.7775,112.6717,110.39,111.2802,223930\n'
                           '2024-04-17,111.4735,113.8017,110.5817,112.8985,212065\n'
                           '2024-04-18,113.3805,114.2876,110.372,111.2621,186317\n'
                           '2024-04-19,110.5595,114.2033,109.675,113.2969,239042\n'
                           '2024-04-22,113.8305,114.7412,111.9388,112.8415,249552\n'
                           '2024-04-23,112.0888,114.6418,111.1921,113.7319,391382\n'
                           '2024-04-24,113.5247,114.4329,111.3561,112.2542,199561\n'
                           '2024-04-25,111.9977,116.3693,111.1018,115.4457,403657\n'
                           '2024-04-26,115.4347,116.3582,114.0834,115.0034,264419\n'
                           '2024-04-29,115.4313,117.0579,114.5078,116.1288,363638\n'
                           '2024-04-30,116.5038,117.4358,114.7908,115.7165,129821\n'
                           '2024-05-01,115.8541,116.7809,114.831,115.757,197425\n'
                           '2024-05-02,115.8754,117.0581,114.9484,116.1291,223314\n'
                           '2024-05-03,115.446,118.2918,114.5224,117.353,398673\n'
                           '2024-05-06,117.3642,120.2351,116.4253,119.2809,424734\n'
                           '2024-05-07,119.7367,121.7584,118.7788,120.7921,396341\n'
                           '2024-05-08,119.9542,120.9138,118.532,119.4879,207090\n'
                           '2024-05-09,119.3375,120.2922,117.31,118.256,239258\n'
                           '2024-05-10,117.8361,120.0758,116.8934,119.1228,257284\n'
                           '2024-05-13,118.3303,120.1467,117.3837,119.1931,138033\n'
                           '2024-05-14,119.6905,120.7555,118.733,119.7971,395170\n'
                           '2024-05-15,119.9372,120.8967,118.9477,119.907,211754\n'
                           '2024-05-16,119.7154,120.6731,118.7073,119.6646,282981\n'
                           '2024-05-17,120.2055,121.1671,117.2131,118.1584,293738\n'
                           '2024-05-20,118.0753,120.4827,117.1307,119.5265,384802\n'
                           '2024-05-21,119.3846,120.3397,116.5178,117.4575,442871\n'
                           '2024-05-22,116.943,117.8785,115.5892,116.5213,390771\n'
                           '2024-05-23,116.3639,119.2221,115.4329,118.2759,170407\n'
                           '2024-05-24,118.2082,122.0869,117.2626,121.1179,489240\n'
                           '2024-05-27,120.8442,121.811,119.4379,120.4011,417105\n'
                           '2024-05-28,120.4822,122.6713,119.5183,121.6978,460446\n'
                           '2024-05-29,121.5077,122.4798,119.6152,120.5798,356131\n'
                           '2024-05-30,120.5743,124.6452,119.6097,123.656,126633\n'
                           '2024-05-31,123.9817,125.7477,122.9899,124.7497,245060\n'
                           '2024-06-03,125.074,126.3525,124.0734,125.3497,168587\n'
                           '2024-06-04,125.1588,126.1601,123.1777,124.171,488618\n'
                           '2024-06-05,123.6269,125.3475,122.6379,124.3527,394076\n'
                           '2024-06-06,124.4999,125.4959,123.4311,124.4265,462293\n'
                           '2024-06-07,124.8125,125.811,122.6411,123.6302,293575\n'
                           '2024-06-10,123.4478,124.4353,121.9307,122.914,166818\n'
                           '2024-06-11,123.2532,124.4845,122.2672,123.4966,120916\n'
                           '2024-06-12,123.7014,124.691,121.9853,122.969,230825\n'
                           '2024-06-13,122.7972,123.7796,120.5009,121.4727,393540\n'
                           '2024-06-14,121.7505,122.7245,119.6585,120.6235,425405\n'
                           '2024-06-17,120.6208,121.5858,116.2454,117.1829,224118\n'
                           '2024-06-18,117.8168,118.7593,113.855,114.7731,192826\n'
                           '2024-06-19,114.8298,115.7485,113.5671,114.4829,486171\n'
                           '2024-06-20,115.0165,115.9366,112.8639,113.7741,315856\n'
                           '2024-06-21,113.9939,114.9059,110.3737,111.2638,230111\n'
                           '2024-06-24,111.2019,114.3016,110.3123,113.3944,156673\n'
                           '2024-06-25,113.3237,114.3401,112.4171,113.4327,346777\n'
                           '2024-06-26,113.5407,116.7883,112.6324,115.8614,341331\n'
                           '2024-06-27,115.4838,118.3481,114.5599,117.4088,219325\n'
                           '2024-06-28,117.4964,120.3312,116.5564,119.3762,308910\n'
                           '2024-07-01,119.0382,122.3604,118.0859,121.3893,246341\n'
                           '2024-07-02,121.1313,123.3353,120.1622,122.3564,456263\n'
                           '2024-07-03,122.8082,123.7907,121.4378,122.4171,114470\n'
                           '2024-07-04,123.1466,126.5729,122.1615,125.5683,193620\n'
                           '2024-07-05,124.6241,125.6211,121.385,122.3639,120057\n'
                           '2024-07-08,122.6685,124.4662,121.6871,123.4784,481967\n'
                           '2024-07-09,123.5684,124.5569,120.8647,121.8395,368132\n'
                           '2024-07-10,122.4251,125.3303,121.4457,124.3356,199656\n'
                           '2024-07-11,124.3182,127.487,123.3237,126.4752,100886\n'
                           '2024-07-12,125.7929,126.7993,124.2612,125.2633,460110\n'
                           '2024-07-15,125.1452,126.1464,121.5511,122.5313,451602\n'
                           '2024-07-16,122.6589,124.9446,121.6776,123.953,448251\n'
                           '2024-07-17,124.4094,125.4047,122.2411,123.2269,447806\n'
                           '2024-07-18,123.5675,124.5561,120.4802,121.4518,257455\n'
                           '2024-07-19,120.9121,121.8794,119.6701,120.6352,271013\n'
                           '2024-07-22,120.3874,121.8715,119.4243,120.9042,166735\n'
                           '2024-07-23,121.0959,123.9068,120.1271,122.9234,298781\n'
                           '2024-07-24,122.5723,123.5529,118.5849,119.5413,422707\n'
                           '2024-07-25,119.2091,120.1628,117.473,118.4204,100212\n'
                           '2024-07-26,118.3393,120.0404,117.3926,119.0877,404079\n'
                           '2024-07-29,118.8407,119.7915,116.9454,117.8885,331623\n'
                           '2024-07-30,117.6593,118.7826,116.718,117.8399,348085\n'
                           '2024-07-31,118.0831,119.0278,113.5431,114.4588,485855\n'
                           '2024-08-01,114.5287,115.7951,113.6125,114.8761,370245\n'
                           '2024-08-02,114.6293,115.5464,111.9314,112.8341,148961\n'
                           '2024-08-05,113.0694,113.9739,109.973,110.8599,452738\n'
                           '2024-08-06,110.6365,113.6269,109.7514,112.7251,177255\n'
                           '2024-08-07,112.9755,113.8877,112.0717,112.9839,349108\n'
                           '2024-08-08,112.5401,113.4404,110.0225,110.9098,338769\n'
                           '2024-08-09,110.5069,112.2168,109.6228,111.3262,201940\n'
                           '2024-08-12,111.2612,112.1513,108.9584,109.8371,309533\n'
                           '2024-08-13,109.8553,112.5424,108.9765,111.6492,102907\n'
                           '2024-08-14,112.1684,113.0657,109.4873,110.3703,155882\n'
                           '2024-08-15,110.4116,111.2949,108.4958,109.3708,464858\n'
                           '2024-08-16,109.2662,110.1403,108.2265,109.0993,230651\n'
                           '2024-08-19,109.2439,110.1179,107.9274,108.7978,169908\n'
                           '2024-08-20,108.9516,109.8232,106.1442,107.0002,393037\n'
                           '2024-08-21,106.3515,107.2023,103.6474,104.4833,332035\n'
                           '2024-08-22,104.1037,104.9365,101.8888,102.7104,364649\n'
                           '2024-08-23,102.109,104.0278,101.2921,103.2022,333787\n'
                           '2024-08-26,103.6102,104.439,101.4673,102.2856,348866\n'
                           '2024-08-27,101.7983,103.1623,100.9839,102.3435,434318\n'
                           '2024-08-28,102.2526,105.1032,101.4346,104.269,354068\n'
                           '2024-08-29,104.0938,104.9265,102.4748,103.3012,140623\n'
                           '2024-08-30,103.2497,104.0757,101.4773,102.2957,276080\n'
                           '2024-09-02,102.1334,104.2779,101.3164,103.4503,172547\n'
                           '2024-09-03,103.6283,105.3943,102.7993,104.5579,180113\n'
                           '2024-09-04,104.527,105.3632,103.1961,104.0283,313699\n'
                           '2024-09-05,103.8582,105.8645,103.0274,105.0243,132645\n'
                           '2024-09-06,105.1124,107.1827,104.2715,106.3321,406225\n'
                           '2024-09-09,106.3918,107.243,105.4128,106.2629,401827\n'
                           '2024-09-10,106.2376,107.1432,105.3877,106.2929,284422\n'
                           '2024-09-11,106.1975,108.2307,105.348,107.3717,319687\n'
                           '2024-09-12,106.8621,107.717,105.4854,106.3361,416278\n'
                           '2024-09-13,106.6318,107.4848,104.8752,105.721,243096\n'
                           '2024-09-16,105.6501,106.5985,104.8049,105.7524,276228\n'
                           '2024-09-17,105.4755,106.3193,102.658,103.4859,479679\n'
                           '2024-09-18,103.6632,105.6964,102.8339,104.8575,166913\n'
                           '2024-09-19,105.2435,106.0854,104.2118,105.0523,306580\n'
                           '2024-09-20,104.6628,105.5001,102.8251,103.6543,144012\n'
                           '2024-09-23,103.5495,104.3779,102.2087,103.0329,342062\n'
                           '2024-09-24,103.1327,104.8515,102.3077,104.0193,271627\n'
                           '2024-09-25,104.0856,106.0244,103.2529,105.1829,499103\n'
                           '2024-09-26,105.3683,106.2112,103.8537,104.6912,321021\n'
                           '2024-09-27,104.6894,106.0793,103.8519,105.2374,110162\n'
                           '2024-09-30,105.2367,106.0786,104.0188,104.8576,283480\n'
                           '2024-10-01,104.8768,106.2271,104.0377,105.384,441707\n'
                           '2024-10-02,105.4609,106.4293,104.6172,105.5847,229647\n'
                           '2024-10-03,105.6048,106.7456,104.7599,105.8984,179892\n'
                           '2024-10-04,105.9242,108.2742,105.0769,107.4149,159973\n'
                           '2024-10-07,107.207,108.0646,106.0589,106.9142,466721\n'
                           '2024-10-08,106.9022,109.0625,106.0469,108.197,417662\n'
                           '2024-10-09,107.7759,108.6381,105.6544,106.5064,160048\n'
                           '2024-10-10,106.5396,107.3919,105.014,105.8609,263073\n'
                           '2024-10-11,105.9173,107.0273,105.0699,106.1779,263555\n'
                           '2024-10-14,105.5595,106.4039,103.5386,104.3736,296768\n'
                           '2024-10-15,103.9784,106.1019,103.1466,105.2598,139844\n'
                           '2024-10-16,104.7617,105.5997,102.7285,103.557,227323\n'
                           '2024-10-17,103.9857,106.2058,103.1538,105.3629,458748\n'
                           '2024-10-18,105.2332,106.0751,104.1149,104.9545,396711\n'
                           '2024-10-21,105.0137,105.8538,103.1459,103.9777,324593\n'
                           '2024-10-22,103.9155,104.7468,102.7924,103.6214,439499\n'
                           '2024-10-23,103.2932,106.273,102.4669,105.4296,357006\n'
                           '2024-10-24,106.064,109.0394,105.2154,108.174,433229\n'
                           '2024-10-25,108.4537,109.3214,106.8051,107.6664,180211\n'
                           '2024-10-28,107.1835,108.998,106.3261,108.133,441027\n'
                           '2024-10-29,108.0588,111.4094,107.1943,110.5252,382157\n'
                           '2024-10-30,110.5824,111.467,108.3772,109.2512,483268\n'
                           '2024-10-31,109.0095,109.8816,107.6441,108.5122,228710\n'
                           '2024-11-01,108.5796,109.4482,107.3673,108.2332,336350\n'
                           '2024-11-04,108.2471,110.7179,107.3812,109.8391,419989\n'
                           '2024-11-05,109.6924,110.57,107.9294,108.7998,359158\n'
                           '2024-11-06,108.9223,109.7937,107.5349,108.4021,211211\n'
                           '2024-11-07,108.2483,110.0642,107.3823,109.1907,246621\n'
                           '2024-11-08,109.5626,110.4391,107.4523,108.3188,244844\n'
                           '2024-11-11,107.9508,108.8145,106.7058,107.5663,200168\n'
                           '2024-11-12,108.0086,110.0958,107.1445,109.222,356155\n'
                           '2024-11-13,108.9935,109.8655,107.9502,108.8208,349609\n'
                           '2024-11-14,108.59,109.4587,106.6858,107.5461,109040\n'
                           '2024-11-15,107.7366,109.2665,106.8747,108.3993,462695\n'
                           '2024-11-18,108.4195,111.383,107.5522,110.499,293472\n'
                           '2024-11-19,110.0969,111.4162,109.2161,110.5319,323086\n'
                           '2024-11-20,110.9511,111.9693,110.0635,111.0807,284450\n'
                           '2024-11-21,111.0034,111.8914,109.2752,110.1565,231807\n'
                           '2024-11-22,110.2209,113.3843,109.3391,112.4844,265438\n'
                           '2024-11-25,112.79,115.0165,111.8877,114.1037,499606\n'
                           '2024-11-26,114.0217,114.9339,112.4559,113.3628,487241\n'
                           '2024-11-27,112.8194,114.1095,111.9168,113.2039,498567\n'
                           '2024-11-28,112.9302,113.8336,112.0252,112.9286,152704\n'
                           '2024-11-29,113.0695,113.9741,111.3526,112.2506,289205\n'
                           '2024-12-02,112.275,113.5482,111.3768,112.647,380040\n'
                           '2024-12-03,112.7193,114.0859,111.8175,113.1805,128587\n'
                           '2024-12-04,112.6847,113.5862,111.2647,112.162,166206\n'
                           '2024-12-05,111.7976,112.692,109.3694,110.2514,153785\n'
                           '2024-12-06,110.5525,111.437,108.5932,109.4689,346099\n'
                           '2024-12-09,109.1718,110.363,108.2985,109.4871,126936\n'
                           '2024-12-10,109.4769,113.1423,108.6011,112.2444,159814\n'
                           '2024-12-11,112.3935,113.2927,110.4325,111.3231,138840\n'
                           '2024-12-12,110.8728,111.7598,109.2017,110.0824,179548\n'
                           '2024-12-13,110.3338,112.7509,109.4511,111.856,259297\n'
                           '2024-12-16,112.074,113.6432,111.1775,112.7413,392590\n'
                           '2024-12-17,112.7832,113.6854,110.2015,111.0902,424229\n'
                           '2024-12-18,111.1519,113.8006,110.2627,112.8974,336199\n'
                           '2024-12-19,113.1362,114.0413,111.7568,112.6581,408556\n'
                           '2024-12-20,112.946,113.9163,112.0425,113.0122,425597\n'
                           '2024-12-23,113.8119,116.1509,112.9014,115.2291,152026\n'
                           '2024-12-24,115.4523,116.376,114.359,115.2813,210637\n'
                           '2024-12-25,115.2682,116.8935,114.346,115.9658,225758\n'
                           '2024-12-26,116.0291,117.5783,115.1009,116.6452,101402\n'
                           '2024-12-27,116.1961,118.4191,115.2665,117.4792,346369\n'
                           '2024-12-30,117.4137,119.4712,116.4744,118.523,470648\n'
                           '2024-12-31,118.3792,122.2226,117.4322,121.2526,137318\n'
                           '2025-01-01,120.9361,121.9035,117.0654,118.0095,427710\n'
                           '2025-01-02,117.4694,118.4092,115.2869,116.2166,203714\n'
                           '2025-01-03,115.8268,117.6523,114.9002,116.7185,439547\n'
                           '2025-01-06,116.8817,118.8099,115.9466,117.867,174572\n'
                           '2025-01-07,118.0589,119.471,117.1144,118.5228,261277\n'
                           '2025-01-08,117.9745,118.9183,115.6461,116.5788,251315\n'
                           '2025-01-09,116.2138,117.8162,115.2841,116.8812,259431\n'
                           '2025-01-10,116.6208,117.5537,112.6091,113.5172,362391\n'
                           '2025-01-13,113.1632,114.0685,111.968,112.8709,413543\n'
                           '2025-01-14,113.2199,114.552,112.3141,113.6428,268989\n'
                           '2025-01-15,113.5808,114.4894,112.5436,113.4512,220022\n'
                           '2025-01-16,114.0799,114.9926,112.6094,113.5175,401569\n'
                           '2025-01-17,113.458,114.3657,112.4549,113.3618,452469\n'
                           '2025-01-20,113.5551,114.4636,111.0938,111.9897,496502\n'
                           '2025-01-21,112.1738,114.5725,111.2765,113.6632,331855\n'
                           '2025-01-22,113.8497,114.7605,112.5395,113.4471,406881\n'
                           '2025-01-23,112.8726,114.7846,111.9696,113.8736,147837\n'
                           '2025-01-24,113.5298,114.7229,112.6215,113.8124,268326\n'
                           '2025-01-27,113.4881,114.396,110.2566,111.1457,272912\n'
                           '2025-01-28,110.8143,112.5369,109.9278,111.6438,447384\n'
                           '2025-01-29,112.2216,113.1194,110.5014,111.3925,388409\n'
                           '2025-01-30,111.5322,112.5554,110.64,111.6621,232329\n'
                           '2025-01-31,111.2676,115.3466,110.3775,114.4312,311904\n'
                           '2025-02-03,114.8547,115.7736,112.0075,112.9108,100603\n'
                           '2025-02-04,112.6786,113.58,110.3558,111.2458,316660\n'
                           '2025-02-05,111.6261,113.0405,110.7331,112.1433,426439\n'
                           '2025-02-06,112.1624,113.0597,109.3665,110.2484,498453\n'
                           '2025-02-07,110.4956,111.6807,109.6116,110.7943,168688\n'
                           '2025-02-10,111.115,112.0039,109.563,110.4466,466084\n'
                           '2025-02-11,110.3667,111.2497,109.4697,110.3525,430313\n'
                           '2025-02-12,110.1627,111.044,108.6187,109.4947,183035\n'
                           '2025-02-13,109.4744,110.4986,108.5986,109.6216,313904\n'
                           '2025-02-14,110.4762,113.6018,109.5923,112.7002,159486\n'
                           '2025-02-17,112.5361,113.5321,111.6359,112.631,180725\n'
                           '2025-02-18,112.0945,112.9912,111.148,112.0444,366795\n'
                           '2025-02-19,111.948,112.8436,109.649,110.5333,352968\n'
                           '2025-02-20,110.7793,111.6655,109.6907,110.5753,389021\n'
                           '2025-02-21,110.7079,112.1942,109.8223,111.3038,414246\n'
                           '2025-02-24,110.618,111.5029,109.5034,110.3865,136600\n'
                           '2025-02-25,110.2904,113.4024,109.4081,112.5023,317549\n'
                           '2025-02-26,112.1843,114.9984,111.2869,114.0858,240075\n'
                           '2025-02-27,114.2055,115.1191,112.1842,113.0889,256529\n'
                           '2025-02-28,113.3223,114.2289,110.791,111.6844,445999\n'
                           '2025-03-03,111.4948,112.3867,110.5397,111.4311,382371\n'
                           '2025-03-04,111.1321,112.0222,110.243,111.1332,499964\n'
                           '2025-03-05,110.7792,111.6655,109.382,110.2641,268704\n'
                           '2025-03-06,110.899,111.7862,107.177,108.0413,225202\n'
                           '2025-03-07,107.8286,108.6912,106.4346,107.2929,315364\n'
                           '2025-03-10,107.8049,109.1224,106.9425,108.2564,469742\n'
                           '2025-03-11,108.5287,109.3969,106.8747,107.7366,447964\n'
                           '2025-03-12,107.8603,108.7231,105.0647,105.912,179746\n'
                           '2025-03-13,105.8248,106.6714,104.8551,105.7007,363345\n'
                           '2025-03-14,105.9788,106.8266,104.7501,105.5948,152619\n'
                           '2025-03-17,105.8349,106.6816,103.8851,104.7229,375749\n'
                           '2025-03-18,104.7696,105.6078,103.6749,104.511,175578\n'
                           '2025-03-19,104.1249,105.7992,103.2919,104.9595,180929\n'
                           '2025-03-20,105.4492,107.1535,104.6056,106.3031,238948\n'
                           '2025-03-21,106.0443,108.416,105.196,107.5555,440701\n'
                           '2025-03-24,107.8076,109.0786,106.9452,108.2129,453557\n'
                           '2025-03-25,108.4142,109.2815,106.4169,107.2751,266021\n'
                           '2025-03-26,106.8049,107.6593,103.8968,104.7347,355825\n'
                           '2025-03-27,104.7937,105.6321,103.5611,104.3963,135872\n'
                           '2025-03-28,104.4417,107.0322,103.6062,106.1828,250669\n'
                           '2025-03-31,106.7107,107.5644,105.6662,106.5184,327526\n'
                           '2025-04-01,107.0536,107.91,105.7469,106.5997,469041\n'
                           '2025-04-02,106.8408,107.6955,104.8392,105.6847,463856\n'
                           '2025-04-03,105.6612,106.6419,104.8159,105.7956,270065\n'
                           '2025-04-04,105.8712,106.7182,103.8603,104.6979,296524\n'
                           '2025-04-07,104.4848,105.5617,103.6489,104.7239,316033\n'
                           '2025-04-08,104.2138,105.0475,102.3396,103.1649,189120\n'
                           '2025-04-09,103.3574,105.5563,102.5306,104.7186,300563\n'
                           '2025-04-10,104.5483,105.3847,102.926,103.756,405742\n'
                           '2025-04-11,103.9714,105.7423,103.1396,104.9031,233157\n'
                           '2025-04-14,104.4515,105.6022,103.6159,104.7641,343926\n'
                           '2025-04-15,105.1488,105.99,103.059,103.8901,182824\n'
                           '2025-04-16,104.5619,106.6092,103.7254,105.7631,408056\n'
                           '2025-04-17,105.5165,109.3169,104.6723,108.4493,461923\n'
                           '2025-04-18,108.4489,111.6944,107.5813,110.808,204447\n'
                           '2025-04-21,111.4593,112.351,110.4009,111.2913,155917\n'
                           '2025-04-22,111.3262,113.8084,110.4356,112.9052,401366\n'
                           '2025-04-23,112.7559,115.5283,111.8539,114.6114,111502\n'
                           '2025-04-24,115.1105,116.0313,113.7571,114.6745,243906\n'
                           '2025-04-25,115.3621,116.285,114.4261,115.3489,490420\n'
                           '2025-04-28,116.0989,117.0277,114.5174,115.441,490684\n'
                           '2025-04-29,114.6911,115.6086,113.6878,114.6046,250048\n'
                           '2025-04-30,114.6447,115.5618,112.6099,113.518,284717\n'
                           '2025-05-01,113.5608,115.2033,112.6523,114.289,231400\n'
                           '2025-05-02,114.0488,114.9612,111.0506,111.9461,445600\n'
                           '2025-05-05,111.8695,112.7644,110.189,111.0776,150941\n'
                           '2025-05-06,111.4722,112.364,109.3629,110.2448,261969\n'
                           '2025-05-07,110.2655,111.1476,108.93,109.8085,291292\n'
                           '2025-05-08,109.7927,110.671,108.2326,109.1054,254722\n'
                           '2025-05-09,108.9482,110.9156,108.0766,110.0353,205274\n'
                           '2025-05-12,110.3126,112.31,109.4301,111.4187,291814\n'
                           '2025-05-13,110.693,111.5786,109.1398,110.0199,186268\n'
                           '2025-05-14,109.993,113.2506,109.113,112.3518,352627\n'
                           '2025-05-15,112.6278,113.5288,111.3994,112.2978,277584\n'
                           '2025-05-16,112.4243,113.3237,110.0127,110.8999,139478\n'
                           '2025-05-19,111.4494,114.9684,110.5578,114.0559,454588\n'
                           '2025-05-20,113.9016,114.8128,109.1627,110.043,392192\n'
                           '2025-05-21,109.6548,112.2046,108.7776,111.3141,107297\n'
                           '2025-05-22,111.2986,112.8019,110.4082,111.9067,293245\n'
                           '2025-05-23,111.6729,112.5663,108.9529,109.8315,406477\n'
                           '2025-05-26,109.4868,111.5827,108.6109,110.6972,294759\n'
                           '2025-05-27,110.8855,112.3286,109.9984,111.4371,113120\n'
                           '2025-05-28,110.852,111.7388,107.7545,108.6235,271969\n'
                           '2025-05-29,108.8221,109.6926,107.4385,108.3049,133143\n'
                           '2025-05-30,108.0655,108.9301,106.0782,106.9337,467566\n'
                           '2025-06-02,106.8278,108.8984,105.9732,108.0341,173283\n'
                           '2025-06-03,108.1198,109.0535,107.2548,108.188,358277\n'
                           '2025-06-04,108.365,109.844,107.4981,108.9723,381829\n'
                           '2025-06-05,109.2088,111.1541,108.3352,110.2719,451527\n'
                           '2025-06-06,110.7572,111.6432,109.218,110.0988,383216\n'
                           '2025-06-09,109.6236,111.5521,108.7467,110.6667,181014\n'
                           '2025-06-10,111.0308,111.9191,108.8659,109.7438,356558\n'
                           '2025-06-11,109.1617,110.035,106.2463,107.1031,246664\n'
                           '2025-06-12,107.4058,108.5256,106.5465,107.6643,332460\n'
                           '2025-06-13,107.4414,108.6366,106.5819,107.7744,290151\n'
                           '2025-06-16,108.1736,110.2189,107.3082,109.3442,385456\n'
                           '2025-06-17,109.7289,110.6068,107.7844,108.6536,131745\n'
                           '2025-06-18,108.484,109.8876,107.6161,109.0155,164046\n'
                           '2025-06-19,109.5943,110.471,107.9839,108.8547,148063\n'
                           '2025-06-20,108.6109,109.4798,106.1984,107.0548,413076\n'
                           '2025-06-23,107.1566,108.0138,106.2671,107.1241,274854\n'
                           '2025-06-24,107.1309,108.7076,106.2738,107.8448,396001\n'
                           '2025-06-25,108.014,111.2937,107.1499,110.4104,390564\n'
                           '2025-06-26,110.4718,112.3141,109.5881,111.4227,222158\n'
                           '2025-06-27,111.3332,112.9596,110.4425,112.0631,412466\n'
                           '2025-06-30,112.7277,113.7492,111.8259,112.8464,175858\n'
                           '2025-07-01,113.2671,114.1733,112.3053,113.211,191486\n'
                           '2025-07-02,113.7363,116.4874,112.8264,115.5629,169102\n'
                           '2025-07-03,116.1727,117.4229,115.2433,116.4909,224744\n'
                           '2025-07-04,116.4381,117.3696,115.4687,116.3999,239129\n'
                           '2025-07-07,116.9436,118.7315,116.008,117.7892,375820\n'
                           '2025-07-08,117.886,119.2731,116.9429,118.3265,335025\n'
                           '2025-07-09,118.401,119.3483,115.8977,116.8323,157175\n'
                           '2025-07-10,116.5954,117.9383,115.6627,117.0023,422493\n'
                           '2025-07-11,117.5934,119.3226,116.6527,118.3756,445454\n'
                           '2025-07-14,117.9861,118.9299,116.9551,117.8983,116331\n'
                           '2025-07-15,118.273,119.9568,117.3269,119.0048,310563\n'
                           '2025-07-16,118.8521,120.243,117.9013,119.2887,473503\n'
                           '2025-07-17,119.4066,120.3619,118.2884,119.2423,142357\n'
                           '2025-07-18,119.1536,120.9823,118.2003,120.0221,166160\n'
                           '2025-07-21,119.9423,123.0767,118.9828,122.0999,387496\n'
                           '2025-07-22,122.0154,122.9915,119.8064,120.7726,413205\n'
                           '2025-07-23,120.3815,121.3445,119.2685,120.2303,417418\n'
                           '2025-07-24,119.6507,121.8543,118.6935,120.8872,159985\n'
                           '2025-07-25,121.2038,122.1735,118.7205,119.6779,389058\n'
                           '2025-07-28,119.6324,120.5895,117.8597,118.8101,336744\n'
                           '2025-07-29,119.0912,120.0439,117.3515,118.2979,337764\n'
                           '2025-07-30,117.8363,120.3126,116.8936,119.3578,263865\n'
                           '2025-07-31,118.8832,120.9464,117.9321,119.9865,296241\n'
                           '2025-08-01,120.5119,121.476,119.0886,120.049,348652\n'
                           '2025-08-04,120.6694,122.9371,119.704,121.9614,148879\n'
                           '2025-08-05,121.4115,123.5668,120.4402,122.5861,295374\n'
                           '2025-08-06,122.7636,123.7457,120.2344,121.204,407476\n'
                           '2025-08-07,121.6538,122.627,120.3572,121.3278,451279\n'
                           '2025-08-08,121.5724,123.6804,120.5998,122.6988,448830\n'
                           '2025-08-11,123.0587,124.0432,121.7003,122.6818,478043\n'
                           '2025-08-12,122.9692,124.527,121.9854,123.5387,263813\n'
                           '2025-08-13,123.2485,125.9925,122.2625,124.9926,211536\n'
                           '2025-08-14,125.235,127.8619,124.2331,126.8471,156737\n'
                           '2025-08-15,126.5617,129.3436,125.5492,128.317,160232\n'
                           '2025-08-18,128.3568,129.3837,125.5308,126.5431,324978\n'
                           '2025-08-19,127.1221,128.1391,122.9049,123.8961,425962\n'
                           '2025-08-20,123.4929,124.4809,121.3074,122.2856,113764\n'
                           '2025-08-21,121.8695,122.8445,119.7304,120.696,463578\n'
                           '2025-08-22,120.671,122.7316,119.7056,121.7576,468416\n'
                           '2025-08-25,121.8218,122.7963,117.7631,118.7128,284037\n'
                           '2025-08-26,119.4315,120.6747,118.476,119.717,396915\n'
                           '2025-08-27,119.642,120.5991,118.4049,119.3598,488481\n'
                           '2025-08-28,119.2999,120.2543,118.2522,119.2058,491177\n'
                           '2025-08-29,118.8648,119.8157,117.8195,118.7697,337841\n'
                           '2025-09-01,118.5845,120.861,117.6358,119.9017,478324\n'
                           '2025-09-02,119.5157,123.7129,118.5596,122.7311,412592\n'
                           '2025-09-03,122.8353,124.2354,121.8526,123.2494,182528\n'
                           '2025-09-04,123.2527,124.2387,121.9622,122.9457,142772\n'
                           '2025-09-05,122.8705,126.1847,121.8876,125.1832,354626\n'
                           '2025-09-08,124.8795,125.8785,123.0828,124.0754,213020\n'
                           '2025-09-09,124.0811,125.0737,122.5188,123.5069,325398\n'
                           '2025-09-10,123.9348,126.53,122.9433,125.5258,410973\n'
                           '2025-09-11,124.9692,126.3098,123.9695,125.3074,123811\n'
                           '2025-09-12,125.5072,130.9666,124.5031,129.9272,128721\n'
                           '2025-09-15,130.257,131.5146,129.2149,130.4708,210747\n'
                           '2025-09-16,130.5432,131.5875,127.0179,128.0423,251753\n'
                           '2025-09-17,128.0197,129.3539,126.9955,128.3273,491650\n'
                           '2025-09-18,128.1437,129.6485,127.1186,128.6195,379226\n'
                           '2025-09-19,128.4891,129.517,125.8645,126.8795,450249\n'
                           '2025-09-22,126.9305,127.9459,125.4895,126.5015,489043\n'
                           '2025-09-23,126.5727,127.783,125.5601,126.7689,140822\n'
                           '2025-09-24,127.0914,128.1081,124.6781,125.6836,400626\n'
                           '2025-09-25,125.2389,127.5728,124.2369,126.5603,251789\n'
                           '2025-09-26,126.6187,127.944,125.6058,126.9285,270272\n'
                           '2025-09-29,127.3645,131.7824,126.3456,130.7365,341223\n'
                           '2025-09-30,131.1707,132.2201,127.1644,128.1899,146205\n'
                           '2025-10-01,128.0222,129.4185,126.998,128.3914,328419\n'
                           '2025-10-02,127.9934,129.0173,126.0672,127.0839,307495\n'
                           '2025-10-03,127.5174,128.5375,124.7467,125.7528,216167\n'
                           '2025-10-06,125.6386,127.5126,124.6335,126.5006,367640\n'
                           '2025-10-07,126.188,127.1976,123.8693,124.8682,201661\n'
                           '2025-10-08,125.1566,126.1579,123.442,124.4375,481356\n'
                           '2025-10-09,124.9567,125.9564,123.4516,124.4472,177432\n'
                           '2025-10-10,124.4653,126.3501,123.4696,125.3473,203427\n'
                           '2025-10-13,125.4475,127.2652,124.4439,126.2552,498014\n'
                           '2025-10-14,126.1229,127.1319,124.3694,125.3724,429226\n'
                           '2025-10-15,124.7425,125.8604,123.7446,124.8615,498394\n'
                           '2025-10-16,124.3643,125.3593,122.3176,123.304,395956\n'
                           '2025-10-17,122.6278,123.6088,118.3083,119.2624,269454\n'
                           '2025-10-20,119.593,120.5498,117.1372,118.0819,179145\n'
                           '2025-10-21,117.7115,119.2466,116.7698,118.3001,431027\n'
                           '2025-10-22,118.2075,120.232,117.2618,119.2777,129450\n'
                           '2025-10-23,119.1938,120.5907,118.2402,119.6336,342086\n'
                           '2025-10-24,119.5163,120.6031,118.5602,119.6459,250511\n'
                           '2025-10-27,120.2815,122.5691,119.3192,121.5963,147341\n'
                           '2025-10-28,121.2709,122.241,119.1366,120.0974,342594\n'
                           '2025-10-29,119.3141,120.2686,116.6199,117.5604,487407\n'
                           '2025-10-30,117.8663,118.8093,115.9509,116.886,399712\n'
                           '2025-10-31,116.7074,117.641,114.7311,115.6563,349366\n'
                           '2025-11-03,114.7836,115.7019,113.7866,114.7043,336203\n'
                           '2025-11-04,115.2909,117.966,114.3686,117.0297,280060\n'
                           '2025-11-05,117.1762,118.1136,116.1129,117.0493,438756\n'
                           '2025-11-06,117.1732,118.9882,116.2358,118.0439,329511\n'
                           '2025-11-07,118.4747,119.4225,117.3569,118.3033,419713\n'
                           '2025-11-10,118.4893,120.521,117.5414,119.5645,248317\n'
                           '2025-11-11,119.0939,121.5773,118.1412,120.6124,455937\n'
                           '2025-11-12,120.0909,121.0516,117.585,118.5332,439374\n'
                           '2025-11-13,118.3719,120.3278,117.425,119.3728,392533\n'
                           '2025-11-14,119.2455,120.1994,117.1474,118.0921,479444\n'
                           '2025-11-17,118.6372,119.5863,114.655,115.5796,415988\n'
                           '2025-11-18,115.798,116.7244,113.8789,114.7973,405523\n'
                           '2025-11-19,114.4006,115.3158,110.7767,111.6701,262650\n'
                           '2025-11-20,112.1782,113.0756,110.7532,111.6464,305498\n'
                           '2025-11-21,112.0091,114.3305,111.113,113.4231,144417\n'
                           '2025-11-24,113.3022,115.3269,112.3957,114.4116,272216\n'
                           '2025-11-25,114.6093,115.5261,111.6932,112.594,487330\n'
                           '2025-11-26,113.3394,114.2461,112.2519,113.1572,148996\n'
                           '2025-11-27,112.9407,113.8442,110.786,111.6794,289702\n'
                           '2025-11-28,111.9655,112.8612,111.0676,111.9633,212298\n'
                           '2025-12-01,111.6513,114.3367,110.7581,113.4293,200666\n'
                           '2025-12-02,113.4565,114.959,112.5488,114.0467,140456\n'
                           '2025-12-03,113.8756,116.9663,112.9646,116.038,366175\n'
                           '2025-12-04,116.1244,117.0534,112.4427,113.3495,376054\n'
                           '2025-12-05,113.649,114.6984,112.7398,113.7881,424026\n'
                           '2025-12-08,114.0137,115.7538,113.1016,114.8352,185064\n'
                           '2025-12-09,115.058,117.7588,114.1375,116.8242,427543\n'
                           '2025-12-10,116.9006,117.8358,115.0235,115.9511,329466\n'
                           '2025-12-11,116.2699,117.3975,115.3397,116.4658,477270\n'
                           '2025-12-12,116.4954,118.7823,115.5635,117.8396,249384\n'
                           '2025-12-15,117.8489,118.7917,114.2825,115.2042,222684\n'
                           '2025-12-16,114.9135,115.8328,113.5787,114.4946,345899\n'
                           '2025-12-17,114.6804,115.5978,113.0874,113.9994,455628\n'
                           '2025-12-18,114.9323,115.8517,112.5571,113.4648,342053\n'
                           '2025-12-19,113.5368,114.445,110.1334,111.0216,363667\n'
                           '2025-12-22,110.1673,111.0487,108.5369,109.4122,204699\n'
                           '2025-12-23,109.4689,110.3447,107.7561,108.6251,231073\n'
                           '2025-12-24,108.9782,110.1713,108.1064,109.2969,294622\n'
                           '2025-12-25,109.1532,110.0264,107.9144,108.7847,370485\n'
                           '2025-12-26,108.9434,109.815,107.0549,107.9183,184049\n'}

if __name__ == '__main__':
    os.environ.setdefault('TRADING_DATA_DIR', str(Path.cwd()/'.trading_state'))
    with tempfile.TemporaryDirectory(prefix='trade-ai-') as directory:
        root=Path(directory)
        for name, content in ASSETS.items():
            target=root/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_text(content,encoding='utf-8')
        sys.path.insert(0,str(root))
        runpy.run_path(str(root/'app.py'),run_name='__main__')
