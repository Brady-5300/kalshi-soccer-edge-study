"""Do Kalshi EPL prices jump before kickoff (e.g. on surprise lineup news), and do they keep moving after a jump?
If they do, a bot that reacts within a minute could ride the rest of the move.

Data: every settled KXEPLGAME market this season, minute bid/ask from 120 minutes before kickoff to kickoff.
A 'jump' = the mid moves 3c+ within 3 minutes. The bot enters 1 minute after the jump ends, paying the ask
(buying YES after an up-jump, NO after a down-jump) plus Kalshi's fee, then either sells at the last pre-kickoff
bid (fee again) or holds to settlement."""
import json, math, os, sys, time, urllib.request, datetime as dt
from collections import defaultdict

API = 'https://api.elections.kalshi.com/trade-api/v2'
WINDOW = 120
os.makedirs('kmin', exist_ok=True)
fee = lambda c: math.ceil(0.07 * c / 100 * (1 - c / 100) * 100) if 0 < c < 100 else 0

def get(url):
    for a in range(5):
        try: return json.loads(urllib.request.urlopen(url, timeout=30).read())
        except Exception: time.sleep(2 + 3 * a)
    return {}

markets, cursor = [], ''
while True:
    d = get(f'{API}/markets?series_ticker=KXEPLGAME&status=settled&limit=1000' + (f'&cursor={cursor}' if cursor else ''))
    markets += d.get('markets', []); cursor = d.get('cursor')
    if not cursor or not d.get('markets'): break

def quotes(ticker, ko):
    path = f'kmin/{ticker}.json'
    if os.path.exists(path): return {int(k): v for k, v in json.load(open(path)).items()}
    end = int(ko.timestamp())
    d = get(f'{API}/series/KXEPLGAME/markets/{ticker}/candlesticks?start_ts={end - (WINDOW + 5) * 60}&end_ts={end}&period_interval=1')
    q = {}
    for c in d.get('candlesticks', []):
        b, a = c.get('yes_bid', {}).get('close_dollars'), c.get('yes_ask', {}).get('close_dollars')
        if b is not None and a is not None:
            q[(end - c['end_period_ts']) // 60] = [round(float(b) * 100), round(float(a) * 100)]
    json.dump(q, open(path, 'w')); return q

def at(q, t):
    """Last quote at or before t minutes before kickoff (forward-filled)."""
    ks = [k for k in q if k >= t]
    return q[min(ks)] if ks else None

rows = []
for i, m in enumerate(markets):
    ko = dt.datetime.fromisoformat(m['occurrence_datetime'].replace('Z', '+00:00')) - dt.timedelta(hours=3)
    q = quotes(m['ticker'], ko)
    if q: rows.append(dict(ticker=m['ticker'], match=m['ticker'].rsplit('-', 1)[0], q=q, won=m['result'] == 'yes', ko=ko))
    if i % 60 == 0: print(f'  fetched {i}/{len(markets)}', flush=True)
print(f'markets with minute data: {len(rows)} in {len({r["match"] for r in rows})} matches '
      f'({min(r["ko"] for r in rows):%b %d} - {max(r["ko"] for r in rows):%b %d})')

mid = lambda x: (x[0] + x[1]) / 2
spreads = [x[1] - x[0] for r in rows for x in r['q'].values()]
print(f'typical spread in the last 2 hours: avg {sum(spreads) / len(spreads):.1f}c')

# ---- find jumps: mid moves 3c+ within 3 minutes; one event per match per jump (keep the market that moved most)
events = {}
for r in rows:
    t = WINDOW
    while t > 4:
        a, b = at(r['q'], t), at(r['q'], t - 3)
        if a and b and a[1] - a[0] <= 4 and b[1] - b[0] <= 4 and abs(mid(b) - mid(a)) >= 3:
            key = (r['match'], t // 10)
            size = mid(b) - mid(a)
            if key not in events or abs(size) > abs(events[key]['size']):
                events[key] = dict(r=r, start=t, end=t - 3, size=size)
            t -= 10   # skip ahead so one move counts once
        else:
            t -= 1
ev = sorted(events.values(), key=lambda e: e['r']['ko'])
print(f'\njumps of 3c+ within 3 minutes: {len(ev)} across {len(rows) // 3} matches')
when = defaultdict(int)
for e in ev: when[(e['start'] // 15) * 15] += 1
print('  when (minutes before kickoff): ' + ', '.join(f'{k}-{k + 14}: {when[k]}' for k in sorted(when, reverse=True)))
sizes = sorted(abs(e['size']) for e in ev)
if sizes: print(f'  jump size: median {sizes[len(sizes) // 2]:.1f}c, largest {sizes[-1]:.1f}c')

# ---- after the jump: continuation from 1 minute after the jump, and the trade
def summary(v, label):
    if not v: print(f'  {label}: none'); return
    mu = sum(v) / len(v); se = (sum((x - mu) ** 2 for x in v) / max(len(v) - 1, 1)) ** 0.5 / len(v) ** 0.5
    print(f'  {label}: {mu:+.2f}c (SE {se:.2f}, n={len(v)}, positive {sum(x > 0 for x in v)}/{len(v)})')
print('\nAfter a jump (entry 1 minute after it ends), price keeps moving the jump\'s way by:')
for k in (5, 15, 30, 60):
    v = []
    for e in ev:
        t0 = e['end'] - 1; a, b = at(e['r']['q'], t0), at(e['r']['q'], max(t0 - k, 1))
        if a and b and t0 - k >= 1: v.append(math.copysign(1, e['size']) * (mid(b) - mid(a)))
    summary(v, f'+{k} min')
flip, hold = [], []
for e in ev:
    q, t0 = e['r']['q'], e['end'] - 1
    a, z = at(q, t0), at(q, 1)
    if not a or t0 <= 2: continue
    up = e['size'] > 0
    buy = a[1] if up else 100 - a[0]
    if z: sell = z[0] if up else 100 - z[1]; flip.append(sell - buy - fee(buy) - fee(sell))
    hold.append((100 if (e['r']['won'] if up else not e['r']['won']) else 0) - buy - fee(buy))
print('\nBot trade after each jump (cents per contract, after Kalshi fees):')
summary(flip, 'buy 1 min after the jump, sell at kickoff')
summary(hold, 'buy 1 min after the jump, hold to the result')
print('\nLargest jumps:')
for e in sorted(ev, key=lambda e: -abs(e['size']))[:15]:
    q = e['r']['q']; a0, a1, z = at(q, e['start']), at(q, e['end'] - 1), at(q, 1)
    print(f"  {e['r']['ticker'][10:]:22s} {e['start']:3d}->{e['end']:3d} min before: mid {mid(a0):.1f} -> {mid(a1):.1f}, "
          f"kickoff {mid(z):.1f}, {'won' if e['r']['won'] else 'lost'}")
