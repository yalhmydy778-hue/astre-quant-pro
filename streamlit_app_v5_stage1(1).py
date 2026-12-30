import math, time, statistics, json
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
COINS = ('BTC','ETH','SOL','XRP','ADA','DOGE','LINK','AVAX')
CAPITAL, AMOUNT, MAX_POS, MAX_EXPOSURE = 10000., 100., 3, 300.
FEE, SLIP, STOP, TARGET, LOSS_LIMIT = .001, .0005, .01, .02, 100.
MAX_AGE = 5
print('PAPER ONLY | Configuration ready')
def signal(samples, now):
    rows = [r for r in samples if 0 <= now-r[0] <= 60]
    if len(rows)<10 or not 0 <= now-rows[-1][0] <= MAX_AGE:
        return {'decision':'WAIT','score':0}
    prices=[r[1] for r in rows]
    momentum=prices[-1]/prices[0]-1
    volatility=statistics.pstdev(b/a-1 for a,b in zip(prices,prices[1:]))
    buy=sum(r[2] for r in rows if r[3]=='sell') # Coinbase maker side
    sell=sum(r[2] for r in rows if r[3]=='buy')
    flow=(buy-sell)/(buy+sell) if buy+sell else 0
    whale=sum(r[2]*(1 if r[3]=='sell' else -1) for r in rows if r[2]>=10000)
    score=40*(momentum>=.001)+40*(flow>=.20)+20*(0<volatility<.003)
    return dict(decision='BUY' if score>=80 and whale>=0 else 'WAIT',score=score,
                momentum=momentum,volatility=volatility,flow=flow,whale_net=whale)

class PaperEngine:
    def __init__(self):
        self.cash=CAPITAL; self.positions={}; self.trades=[]; self.realized=0.; self.fees=0.
        self.data={c:deque(maxlen=300) for c in COINS}; self.signals={}; self.curve=[]; self.peak=CAPITAL
        self.ids={c:None for c in COINS}; self.max_dd=0.; self.last_marks={}; self.cooldown={}
    def value(self,p,price): return p['qty']*price*(1-SLIP)*(1-FEE)
    def ingest(self,coin,price,size,side,ts,trade_id,now):
        if coin not in self.data or side not in ('buy','sell'): return False
        if not all(math.isfinite(x) and x>0 for x in (price,size,ts)) or not 0<=now-ts<=MAX_AGE: return False
        if not math.isfinite(price*size): return False
        if self.ids[coin] is not None and trade_id<=self.ids[coin]: return False
        if self.data[coin] and ts<self.data[coin][-1][0]: return False
        self.ids[coin]=trade_id; self.data[coin].append((ts,price,price*size,side)); return True
    def cycle(self,now):
        fresh={c:r[-1][1] for c,r in self.data.items() if r and 0<=now-r[-1][0]<=MAX_AGE}
        self.last_marks.update(fresh)
        sold=set()
        for c,p in list(self.positions.items()):
            if c not in fresh: continue
            net=self.value(p,fresh[c]); pnl=net-p['cost']; change=pnl/p['cost']
            if change<=-STOP or change>=TARGET:
                fee=p['qty']*fresh[c]*(1-SLIP)*FEE
                self.cash+=net; self.realized+=pnl; self.fees+=fee
                self.trades.append(dict(coin=c,side='SELL',price=fresh[c]*(1-SLIP),qty=p['qty'],pnl=pnl,fee=fee,time=now,reason='STOP' if change<=-STOP else 'TARGET'))
                del self.positions[c]; sold.add(c); self.cooldown[c]=now+60
        self.signals={c:signal(r,now) for c,r in self.data.items()}
        # Block new entries when any held asset has stale prices.
        if not set(self.positions)<=fresh.keys():
            self.record_equity(now)
            return
        for c in sorted(fresh,key=lambda c:self.signals[c]['score'],reverse=True):
            if now<self.cooldown.get(c,0) or c in sold or c in self.positions or self.signals[c]['decision']!='BUY': continue
            if len(self.positions)>=MAX_POS or self.realized<=-LOSS_LIMIT: break
            if sum(p['amount'] for p in self.positions.values())+AMOUNT>MAX_EXPOSURE: break
            cost=AMOUNT*(1+FEE)
            if self.cash<cost: break
            fill=fresh[c]*(1+SLIP); qty=AMOUNT/fill
            self.positions[c]=dict(qty=qty,cost=cost,amount=AMOUNT,entry=fill)
            self.cash-=cost; self.fees+=AMOUNT*FEE
            self.trades.append(dict(coin=c,side='BUY',price=fill,qty=qty,fee=AMOUNT*FEE,time=now))
        self.record_equity(now)
    def record_equity(self,now):
        if not set(self.positions)<=self.last_marks.keys(): return
        equity=self.cash+sum(self.value(p,self.last_marks[c]) for c,p in self.positions.items())
        self.peak=max(self.peak,equity); self.curve.append((now,equity))
        self.max_dd=max(self.max_dd,(self.peak-equity)/self.peak)
    def report(self):
        equity=self.curve[-1][1] if self.curve else CAPITAL
        return dict(cash=self.cash,last_equity=equity,realized=self.realized,fees=self.fees,positions=len(self.positions),events=len(self.trades),drawdown=(self.peak-equity)/self.peak, max_drawdown=self.max_dd, closed=sum(t['side']=='SELL' for t in self.trades), wins=sum(t['side']=='SELL' and t['pnl']>0 for t in self.trades))
    def save(self,path):
        path=Path(path)
        payload=dict(version=4,last_marks=self.last_marks,report=self.report(),positions=self.positions,trades=self.trades,curve=self.curve,ids=self.ids,cooldown=self.cooldown)
        tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(payload,allow_nan=False)); tmp.replace(path)
    @classmethod
    def restore(cls,path):
        d=json.loads(Path(path).read_text()); e=cls(); r=d['report']
        if d.get('version',2) not in (2,3,4): raise ValueError('Unknown version')
        e.cash=float(r['cash']); e.realized=float(r['realized']); e.fees=float(r['fees'])
        e.positions=d['positions']; e.trades=d['trades']; e.curve=d['curve']
        if not set(e.positions)<=set(COINS) or len(e.positions)>MAX_POS: raise ValueError('Invalid positions')
        for pos in e.positions.values():
            if not all(math.isfinite(pos[k]) and pos[k]>0 for k in ('qty','cost','amount','entry')): raise ValueError('Invalid position')
        if not all(math.isfinite(x) for x in (e.cash,e.realized,e.fees)) or e.cash<0 or e.fees<0: raise ValueError('Invalid balance')
        if abs(e.cash+sum(p['cost'] for p in e.positions.values())-CAPITAL-e.realized)>1e-6: raise ValueError('Accounting mismatch')
        if sum(p['amount'] for p in e.positions.values())>MAX_EXPOSURE: raise ValueError('Exposure limit')
        for ts,v in e.curve:
            if not math.isfinite(ts) or not math.isfinite(v) or v<0: raise ValueError('Invalid curve')
            e.peak=max(e.peak,v); e.max_dd=max(e.max_dd,(e.peak-v)/e.peak)
        e.last_marks={c:float(v) for c,v in d.get('last_marks',{}).items() if c in COINS and math.isfinite(float(v)) and float(v)>0}
        e.ids.update(d.get('ids',{})); e.cooldown=d.get('cooldown',{})
        return e

import streamlit as st
import websocket
import pandas as pd
import plotly.graph_objects as go
st.set_page_config(page_title="ASTRE QUANT PRO V5 — Stage 1", layout="wide", initial_sidebar_state="collapsed")
st.title("ASTRE QUANT PRO V5 — Stage 1")
st.caption("PAPER TRADING ONLY • Coinbase public market feed • No real orders")
if 'engine' not in st.session_state: st.session_state.engine=PaperEngine()
if 'running' not in st.session_state: st.session_state.running=False
e=st.session_state.engine
left,right=st.columns(2)
def close_feed():
    ws=st.session_state.pop('feed_socket',None)
    if ws is not None:
        try: ws.close()
        except Exception: pass
if left.button('Start simulation',disabled=st.session_state.running):
    st.session_state.running=True
    st.rerun()
if right.button('Stop simulation',disabled=not st.session_state.running):
    st.session_state.running=False
    close_feed()
    st.rerun()
if not st.session_state.running:
    upload=st.file_uploader('Optional: restore V4 checkpoint (JSON)',type=['json'])
    if upload and st.button('Restore checkpoint'):
        import tempfile
        try:
            with tempfile.TemporaryDirectory() as folder:
                f=Path(folder)/'state.json'; f.write_bytes(upload.getvalue()); st.session_state.engine=PaperEngine.restore(f)
            st.rerun()
        except Exception as exc: st.error(str(exc))
@st.fragment(run_every=3)
def panel():
    e=st.session_state.engine
    if st.session_state.running:
        try:
            ws=st.session_state.get('feed_socket')
            if ws is None:
                ws=websocket.create_connection('wss://ws-feed.exchange.coinbase.com',timeout=2)
                st.session_state.feed_socket=ws
                ws.send(json.dumps(dict(type='subscribe',product_ids=[c+'-USD' for c in COINS],channels=['matches','heartbeat'])))
            end=time.monotonic()+2
            while time.monotonic()<end:
                ws.settimeout(max(.01,end-time.monotonic()))
                try: raw=ws.recv()
                except websocket.WebSocketTimeoutException: break
                if not raw: raise ConnectionError('Socket closed')
                msg=json.loads(raw)
                if msg.get('type')=='error': raise RuntimeError(str(msg))
                if msg.get('type')!='match': continue
                now=time.time()
                try:
                    ts=datetime.fromisoformat(msg['time'].replace('Z','+00:00')).timestamp()
                    if e.ingest(msg['product_id'].split('-')[0],float(msg['price']),float(msg['size']),msg['side'],ts,int(msg['trade_id']),now): e.cycle(now)
                except (KeyError,ValueError,TypeError): continue
            st.caption('Socket open • reconnects on detected interruption')
        except Exception as exc:
            close_feed()
            st.warning('Feed interrupted; retry next refresh: '+str(exc))
    else:
        st.info('Simulation stopped')
    now=time.time()
    fresh=[c for c,r in e.data.items() if r and 0<=now-r[-1][0]<=MAX_AGE]
    st.caption(f'Fresh trade prices: {len(fresh)}/{len(COINS)} • maximum age {MAX_AGE}s')
    stale=set(e.positions)-set(fresh)
    if stale: st.warning('Stale held prices: '+', '.join(sorted(stale))+' — exits require fresh prices')
    r=e.report(); a,b,c,d=st.columns(4)
    a.metric('Last equity',f"${r['last_equity']:,.2f}",f"${r['last_equity']-CAPITAL:+.2f}")
    b.metric('Cash',f"${r['cash']:,.2f}"); c.metric('Realized',f"${r['realized']:+.2f}"); d.metric('Positions',r['positions'])
    st.caption(f"Fees: ${r['fees']:.2f} | Closed: {r['closed']} | Max drawdown: {r['max_drawdown']:.3%} | Marks may be stale")
    a,b=st.columns(2)
    fig=go.Figure(go.Scatterpolar(r=[1]*len(COINS),theta=list(COINS),mode='markers+text',text=[f"${e.last_marks[c]:,.4g}" if c in e.last_marks else '—' for c in COINS],textposition='bottom center',marker=dict(size=15,color=['#35d9a0' if c in e.positions else '#607b99' for c in COINS])))
    fig.update_layout(template='plotly_dark',polar=dict(radialaxis=dict(visible=False,range=[0,1.3])),showlegend=False,title='Market orbit')
    a.plotly_chart(fig,width="stretch")
    b.subheader('Equity — last valid marks'); b.line_chart(pd.DataFrame({'Equity':[v for _,v in e.curve[-3000:]]}))
    st.subheader('Recent paper trades'); st.dataframe(pd.DataFrame(e.trades[-20:]),width="stretch")
    st.subheader('Signals'); st.dataframe(pd.DataFrame([dict(coin=c,**e.signals.get(c,{'decision':'WAIT'})) for c in COINS]),width="stretch")
    payload=dict(version=4,last_marks=e.last_marks,report=e.report(),positions=e.positions,trades=e.trades,curve=e.curve,ids=e.ids,cooldown=e.cooldown)
    st.download_button('Save simulation checkpoint',json.dumps(payload,allow_nan=False),'astre_v5_stage1_state.json','application/json')
panel()
# BINANCE ALPHA SCANNER
from binance_alpha import alpha_scanner

st.divider()
st.subheader("BINANCE ALPHA SCANNER")
st.caption("Market monitoring only")

@st.cache_data(ttl=30)
def load_alpha():
    return alpha_scanner(limit=30)

@st.fragment(run_every=60)
def alpha_panel():
    try:
        tokens = load_alpha()
        st.metric("Alpha Tokens", len(tokens))

        if tokens:
            st.dataframe(
                pd.DataFrame(tokens),
                width="stretch",
                hide_index=True
            )
        else:
            st.warning("No Alpha tokens received")

    except Exception as exc:
        st.warning(f"Alpha feed: {exc}")

alpha_panel()
from alpha_intelligence import filter_alpha_tokens

st.divider()
st.subheader("ALPHA LIQUIDITY FILTER")

@st.fragment(run_every=60)
def liquidity_panel():
    try:
        tokens = load_alpha()
        selected = filter_alpha_tokens(tokens)

        st.metric("Qualified Tokens", len(selected))

        if selected:
            st.dataframe(
                pd.DataFrame(selected),
                width="stretch",
                hide_index=True
            )
        else:
            st.warning("No qualified tokens")

    except Exception as exc:
        st.warning(f"Liquidity filter: {exc}")

liquidity_panel()
from alpha_momentum import update_alpha_momentum

st.divider()
st.subheader("ALPHA MOMENTUM ENGINE")

if "alpha_momentum_history" not in st.session_state:
    st.session_state.alpha_momentum_history = {}

@st.fragment(run_every=60)
def momentum_panel():
    try:
        tokens = load_alpha()
        selected = filter_alpha_tokens(tokens)

        results = update_alpha_momentum(
            selected,
            st.session_state.alpha_momentum_history
        )

        strong = [
            x for x in results
            if x["momentum_status"] == "STRONG"
        ]

        st.metric("Strong Momentum", len(strong))

        if results:
            st.dataframe(
                pd.DataFrame(results),
                width="stretch",
                hide_index=True
            )
        else:
            st.info("Waiting for valid market data")

    except Exception as exc:
        st.warning(f"Momentum engine: {exc}")

momentum_panel()
from alpha_volume import update_alpha_volume

st.divider()
st.subheader("ALPHA VOLUME ENGINE")

if "alpha_volume_history" not in st.session_state:
    st.session_state.alpha_volume_history = {}

@st.fragment(run_every=60)
def volume_panel():
    try:
        tokens = load_alpha()
        selected = filter_alpha_tokens(tokens)

        results = update_alpha_volume(
            selected,
            st.session_state.alpha_volume_history
        )

        strong = [
            x for x in results
            if x["volume_status"] == "STRONG"
        ]

        st.metric("Strong Volume", len(strong))

        if results:
            st.dataframe(
                pd.DataFrame(results),
                width="stretch",
                hide_index=True
            )
        else:
            st.info("Waiting for volume data")

    except Exception as exc:
        st.warning(f"Volume engine: {exc}")

volume_panel()
from alpha_signal_fusion import fuse_alpha_signals
from alpha_momentum import update_alpha_momentum
from alpha_volume import update_alpha_volume


if "fusion_momentum_history" not in st.session_state:
    st.session_state.fusion_momentum_history = {}

if "fusion_volume_history" not in st.session_state:
    st.session_state.fusion_volume_history = {}


@st.fragment(run_every=60)
def fusion_panel():

    st.subheader("ALPHA SIGNAL FUSION ENGINE")

    try:
        tokens = load_alpha()
        selected = filter_alpha_tokens(tokens)

        momentum_results = update_alpha_momentum(
            selected,
            st.session_state.fusion_momentum_history
        )

        volume_results = update_alpha_volume(
            selected,
            st.session_state.fusion_volume_history
        )

        results = fuse_alpha_signals(
            momentum_results,
            volume_results
        )

        strong = [
            x for x in results
            if x["fusion_signal"] == "STRONG WATCH"
        ]

        watch = [
            x for x in results
            if x["fusion_signal"] == "WATCH"
        ]

        c1, c2, c3 = st.columns(3)

        c1.metric("Analyzed Tokens", len(results))
        c2.metric("Strong Watch", len(strong))
        c3.metric("Watch", len(watch))

        if results:

            df = pd.DataFrame(results)

            columns = [
                "coin",
                "name",
                "price",
                "liquidity",
                "momentum_status",
                "volume_status",
                "volume_ratio",
                "opportunity_score",
                "fusion_signal"
            ]

            available = [
                c for c in columns
                if c in df.columns
            ]

            st.dataframe(
                df[available],
                width="stretch",
                hide_index=True
            )

        else:
            st.info("Waiting for valid fusion data")

    except Exception as exc:
        st.warning(f"Signal fusion engine: {exc}")


fusion_panel()
# ALPHA RISK ENGINE
from alpha_risk import evaluate_alpha_risk

@st.fragment(run_every=60)
def risk_panel():

    st.subheader("ALPHA RISK ENGINE")

    try:
        tokens = load_alpha()
        selected = filter_alpha_tokens(tokens)

        if "risk_momentum_history" not in st.session_state:
            st.session_state.risk_momentum_history = {}

        if "risk_volume_history" not in st.session_state:
            st.session_state.risk_volume_history = {}

        momentum = update_alpha_momentum(
            selected,
            st.session_state.risk_momentum_history
        )

        volume = update_alpha_volume(
            selected,
            st.session_state.risk_volume_history
        )

        signals = fuse_alpha_signals(
            momentum,
            volume
        )

        portfolio = st.session_state.engine.report()

        results = evaluate_alpha_risk(
            signals,
            equity=portfolio["last_equity"],
            cash=portfolio["cash"]
        )

        approved = [
            x for x in results
            if x.get("risk_status") == "APPROVED"
        ]

        blocked = [
            x for x in results
            if x.get("risk_status") == "BLOCK"
        ]
        from alpha_execution import AlphaExecution

        if "alpha_executor" not in st.session_state:
            st.session_state.alpha_executor = AlphaExecution()

        execution = st.session_state.alpha_executor.update(results)

        st.subheader("ALPHA EXECUTION ENGINE")

        st.metric("Paper Equity", execution["equity"])
        st.metric("Total P&L", execution["total_pnl"])
        st.metric("Open Positions", execution["open_positions"])
        st.metric("Total Orders", execution["total_orders"])

        if execution["trades"]:
            st.dataframe(execution["trades"])
        c1, c2, c3 = st.columns(3)

        c1.metric("Risk Analyzed", len(results))
        c2.metric("Approved", len(approved))
        c3.metric("Blocked", len(blocked))

        st.caption("PAPER TRADING ONLY")

        if results:

            df = pd.DataFrame(results)

            columns = [
                "coin",
                "price",
                "opportunity_score",
                "fusion_signal",
                "risk_status",
                "risk_reason",
                "position_size",
                "stop_loss_price",
                "take_profit_price"
            ]

            available = [
                c for c in columns
                if c in df.columns
            ]

            st.dataframe(
                df[available],
                width="stretch",
                hide_index=True
            )

        else:
            st.info("Waiting for risk data")

    except Exception as exc:
        st.warning(f"Risk engine: {exc}")


risk_panel()
