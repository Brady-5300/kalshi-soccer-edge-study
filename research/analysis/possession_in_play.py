"""Test: buy the possession-favourite's YES right before kickoff, sell a few minutes into the match.

Possession favourite = (a) the pre-match favourite by Kalshi price (strong teams dominate the ball), and
(b) as a best case, the team that ACTUALLY had more possession (FotMob match stats, known only afterwards).
Entry: last pre-kickoff ask + fee. Exit: bid at +k minutes (fee again), or the first minute the bid is
'up a bit' over the entry price (several thresholds), else at +15."""
import json, math, os, time, urllib.request, urllib.parse, datetime as dt
from collections import defaultdict

API = 'https://api.elections.kalshi.com/trade-api/v2'
fee = lambda c: math.ceil(0.07 * c / 100 * (1 - c / 100) * 100) if 0 < c < 100 else 0
os.makedirs('kplay', exist_ok=True)

def get(url, headers=None):
    for a in range(5):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=30).read())
        except Exception: time.sleep(2 + 3 * a)
    return {}

markets = get(f'{API}/markets?series_ticker=KXEPLGAME&status=settled&limit=1000')['markets']

def quotes(ticker, ko):
    """minute -> [bid, ask], minute measured FROM kickoff (negative = before)."""
    path = f'kplay/{ticker}.json'
    if os.path.exists(path): return {int(k): v for k, v in json.load(open(path)).items()}
    k0 = int(ko.timestamp())
    d = get(f'{API}/series/KXEPLGAME/markets/{ticker}/candlesticks?start_ts={k0 - 10 * 60}&end_ts={k0 + 20 * 60}&period_interval=1')
    q = {}
    for c in d.get('candlesticks', []):
        b, a = c.get('yes_bid', {}).get('close_dollars'), c.get('yes_ask', {}).get('close_dollars')
        if b is not None and a is not None: q[(c['end_period_ts'] - k0) // 60] = [round(float(b) * 100), round(float(a) * 100)]
    json.dump(q, open(path, 'w')); return q

def at(q, t):
    """Last quote at or before minute t (forward-filled)."""
    ks = [k for k in q if k <= t]
    return q[max(ks)] if ks else None

by_match = defaultdict(dict)
for m in markets:
    ko = dt.datetime.fromisoformat(m['occurrence_datetime'].replace('Z', '+00:00')) - dt.timedelta(hours=3)
    by_match[(m['ticker'].rsplit('-', 1)[0], ko)][m['ticker'].rsplit('-', 1)[1]] = m

# ---- FotMob actual possession (best case), matched by date + home team
fm = get('https://www.fotmob.com/api/data/leagues?id=47&season=' + urllib.parse.quote('2026/2027', safe=''),
         {'User-Agent': 'Mozilla/5.0 (compatible; kalshi-epl-engine/1.0)'})
fixtures = [x for x in fm.get('fixtures', {}).get('allMatches', []) if x.get('status', {}).get('finished')]
def norm(s): return ''.join(ch for ch in s.lower() if ch.isalpha())[:5]
def possession(home_name, day):
    f = next((x for x in fixtures if x['status']['utcTime'][:10] == day and norm(x['home']['name']) == norm(home_name)), None)
    if f is None:
        f = next((x for x in fixtures if x['status']['utcTime'][:10] == day and norm(x['home']['name'])[:3] == norm(home_name)[:3]), None)
    if f is None: return None
    path = f"kplay/fm_{f['id']}.json"
    if not os.path.exists(path):
        d = get(f"https://www.fotmob.com/api/data/matchDetails?matchId={f['id']}", {'User-Agent': 'Mozilla/5.0 (compatible; kalshi-epl-engine/1.0)'})
        poss = None
        for period in (d.get('content', {}).get('stats') or {}).get('Periods', {}).get('All', {}).get('stats', []):
            for s in period.get('stats', []):
                if s.get('key') == 'BallPossesion' or 'possession' in (s.get('title') or '').lower():
                    poss = s.get('stats'); break
            if poss: break
        json.dump(poss, open(path, 'w'))
    return json.load(open(path))

trades = []
for (base, ko), sides in sorted(by_match.items(), key=lambda kv: kv[0][1]):
    code = base.split('-')[1][7:]; h, a = code[:3], code[3:]
    if h not in sides or a not in sides: continue
    qh, qa = quotes(sides[h]['ticker'], ko), quotes(sides[a]['ticker'], ko)
    ph, pa = at(qh, -1), at(qa, -1)
    if not ph or not pa: continue
    fav = h if (ph[0] + ph[1]) >= (pa[0] + pa[1]) else a
    poss = possession(sides[h].get('yes_sub_title') or '', ko.date().isoformat())
    actual = None
    if poss and len(poss) == 2:
        try: actual = h if float(str(poss[0]).strip('%')) >= float(str(poss[1]).strip('%')) else a
        except ValueError: pass
    trades.append(dict(match=base, fav=fav, actual=actual, q={h: qh, a: qa}, won={h: sides[h]['result'] == 'yes', a: sides[a]['result'] == 'yes'}))
print(f'matches: {len(trades)}; with FotMob possession: {sum(t["actual"] is not None for t in trades)}; '
      f'pre-match favourite also had more possession in {sum(t["actual"] == t["fav"] for t in trades if t["actual"])}/{sum(t["actual"] is not None for t in trades)}')

def summary(v, label):
    if not v: print(f'    {label}: none'); return
    mu = sum(v) / len(v); se = (sum((x - mu) ** 2 for x in v) / max(len(v) - 1, 1)) ** 0.5 / len(v) ** 0.5
    print(f'    {label:38s} {mu:+.2f}c per contract (SE {se:.2f}, n={len(v)}, profitable {sum(x > 0 for x in v)}/{len(v)})')

for who in ('fav', 'actual'):
    picks = [t for t in trades if t[who]]
    print(f"\nBUY {'the pre-match favourite' if who == 'fav' else 'the team that actually had more possession (hindsight)'} before kickoff:")
    moves = defaultdict(list)
    for t in picks:
        q = t['q'][t[who]]; e = at(q, -1)
        for k in (2, 3, 5, 10):
            x = at(q, k)
            if e and x: moves[k].append((x[0] + x[1]) / 2 - (e[0] + e[1]) / 2)
    for k in (2, 3, 5, 10): summary(moves[k], f'price change by minute {k} (mid, no costs)')
    for k in (2, 3, 5, 10):
        v = []
        for t in picks:
            q = t['q'][t[who]]; e, x = at(q, -1), at(q, k)
            if e and x: buy, sell = e[1], x[0]; v.append(sell - buy - fee(buy) - fee(sell))
        summary(v, f'sell at minute {k}')
    for up in (1, 2, 3):
        v = []
        for t in picks:
            q = t['q'][t[who]]; e = at(q, -1)
            if not e: continue
            buy = e[1]; sell = None
            for k in range(1, 16):
                x = at(q, k)
                if x and x[0] >= buy + up: sell = x[0]; break
            if sell is None:
                x = at(q, 15); sell = x[0] if x else None
            if sell is not None: v.append(sell - buy - fee(buy) - fee(sell))
        summary(v, f'sell once bid is {up}c+ over entry (else min 15)')
