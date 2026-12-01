"""Kalshi vs Betfair Exchange closing odds, league by league (Oct-Nov 2026).
Are thin Kalshi soccer markets mispriced vs the sharp market, and how wide are their spreads?"""
import csv, difflib, json, math, os, sys, time, urllib.request, datetime as dt
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

API = 'https://api.elections.kalshi.com/trade-api/v2'
LEAGUES = {  # football-data code -> Kalshi series
    'E0': 'KXEPLGAME', 'SP1': 'KXLALIGAGAME', 'I1': 'KXSERIEAGAME', 'D1': 'KXBUNDESLIGAGAME', 'F1': 'KXLIGUE1GAME',
    'P1': 'KXLIGAPORTUGALGAME', 'T1': 'KXSUPERLIGGAME', 'SP2': 'KXLALIGA2GAME', 'N1': 'KXEREDIVISIEGAME',
    'E1': 'KXEFLCHAMPIONSHIPGAME', 'D2': 'KXBUNDESLIGA2GAME', 'B1': 'KXBELGIANPLGAME', 'G1': 'KXSLGREECEGAME',
    'SC0': 'KXSCOTTISHPREMGAME', 'I2': 'KXSERIEBGAME', 'F2': 'KXLIGUE2GAME', 'E2': 'KXEFLL1GAME',
    'EC': 'KXENGNLGAME', 'E3': 'KXEFLL2GAME'}
fee = lambda c: math.ceil(0.07 * c / 100 * (1 - c / 100) * 100) if 0 < c < 100 else 0
os.makedirs('kthin', exist_ok=True)

def get(url):
    for a in range(5):
        try: return json.loads(urllib.request.urlopen(url, timeout=30).read())
        except Exception: time.sleep(2 + 3 * a)
    return {}

def settled(series):
    path = f'kthin/{series}_markets.json'
    if os.path.exists(path): return json.load(open(path))
    out, cursor = [], ''
    while True:
        d = get(f'{API}/markets?series_ticker={series}&status=settled&limit=1000' + (f'&cursor={cursor}' if cursor else ''))
        out += d.get('markets', []); cursor = d.get('cursor')
        if not cursor or not d.get('markets'): break
    json.dump(out, open(path, 'w')); return out

def last_quote(series, ticker, ko):
    path = f'kthin/{ticker}.json'
    if os.path.exists(path): return json.load(open(path))
    end = int(ko.timestamp())
    d = get(f'{API}/series/{series}/markets/{ticker}/candlesticks?start_ts={end - 45 * 60}&end_ts={end}&period_interval=1')
    q = None
    for c in d.get('candlesticks', []):
        b, a = c.get('yes_bid', {}).get('close_dollars'), c.get('yes_ask', {}).get('close_dollars')
        if b is not None and a is not None and c['end_period_ts'] <= end: q = [round(float(b) * 100), round(float(a) * 100)]
    json.dump(q, open(path, 'w')); return q

def uk_to_utc(d, t):
    local = dt.datetime.strptime(f'{d} {t}', '%d/%m/%Y %H:%M')
    bst = dt.datetime(2026, 3, 29, 1) <= local < dt.datetime(2026, 10, 25, 2)   # UK summer time in 2026
    return (local - dt.timedelta(hours=1 if bst else 0)).replace(tzinfo=dt.timezone.utc)

def norm(s): return ''.join(ch for ch in s.lower().replace('fc', '').replace('afc', '') if ch.isalnum())
def sim(a, b): return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()
def devig(o): inv = [1 / x for x in o]; t = sum(inv); return [x / t for x in inv]

results = {}
for code, series in LEAGUES.items():
    fd = [r for r in csv.DictReader(open(f'fd/{code}.csv', encoding='utf-8-sig')) if r.get('HomeTeam') and r.get('BFECH')]
    mk = settled(series)
    events = defaultdict(dict)
    for m in mk:
        events[m.get('event_ticker') or m['ticker'].rsplit('-', 1)[0]][m['ticker'].rsplit('-', 1)[1]] = m
    jobs = []
    for ev, sides in events.items():
        if len(sides) != 3 or 'TIE' not in sides: continue
        teams = [m for s, m in sides.items() if s != 'TIE']
        t1, t2 = teams[0].get('yes_sub_title', ''), teams[1].get('yes_sub_title', '')
        occ = dt.datetime.fromisoformat(teams[0]['occurrence_datetime'].replace('Z', '+00:00'))
        best, score = None, 0
        for r in fd:
            ko = uk_to_utc(r['Date'], r['Time'])
            if abs((ko - occ).total_seconds()) > 36 * 3600: continue
            for (a, b) in ((teams[0], teams[1]), (teams[1], teams[0])):
                s = sim(a.get('yes_sub_title', ''), r['HomeTeam']) + sim(b.get('yes_sub_title', ''), r['AwayTeam'])
                if s > score: best, score = (r, ko, a, b), s
        if not best or score < 1.0: continue
        r, ko, hm, am = best
        jobs.append(((r, ko), [hm, sides['TIE'], am]))
    offs = sorted(round((dt.datetime.fromisoformat(ms[0]['occurrence_datetime'].replace('Z', '+00:00')) - ko).total_seconds() / 3600, 1)
                  for (r, ko), ms in jobs)
    if offs: print(f'  {code}: Kalshi occurrence minus bookmaker kickoff, median {offs[len(offs) // 2]}h', flush=True)
    def fetch(job):
        (r, ko), ms = job
        return [last_quote(series, m['ticker'], ko) for m in ms]
    with ThreadPoolExecutor(6) as ex:
        quotes = list(ex.map(fetch, jobs))
    rows = []
    for ((r, ko), ms), q in zip(jobs, quotes):
        if None in q: continue
        try: bfe = devig([float(r[c]) for c in ('BFECH', 'BFECD', 'BFECA')]); avg = devig([float(r[c]) for c in ('AvgCH', 'AvgCD', 'AvgCA')])
        except ValueError: continue
        y = [int(m['result'] == 'yes') for m in ms]
        vol = sum(float(m.get('volume_fp') or m.get('volume') or 0) for m in ms) / 3
        rows.append(dict(q=q, bfe=bfe, avg=avg, y=y, vol=vol))
    results[code] = rows
    print(f'{code}: {len(rows)} matched matches', flush=True)

def mean(v): return sum(v) / len(v) if v else float('nan')
print(f"\n{'league':6s} {'n':>4s} {'vol/mkt':>9s} {'spread':>7s} {'|K-BF|':>7s} {'>3pts':>6s} "
      f"{'Brier K':>8s} {'Brier BF':>8s} | taker bets fair-(ask+fee)>0: n, expected, actual | >2%: n, actual")
for code, rows in results.items():
    if not rows: continue
    spread = [a - b for r in rows for b, a in r['q']]
    kal = []
    for r in rows:
        mids = [(b + a) / 200 for b, a in r['q']]; t = sum(mids); kal.append([x / t for x in mids])
    gap = [abs(k - f) * 100 for r, kk in zip(rows, kal) for k, f in zip(kk, r['bfe'])]
    br = lambda p, y: sum((a - b) ** 2 for a, b in zip(p, y)) / 3
    out = {}
    for m in (0.0, 0.02):
        rets, ev = [], []
        for r in rows:
            for (b, a), f, y in zip(r['q'], r['bfe'], r['y']):
                cost = (a + fee(a)) / 100
                if a < 100 and f - cost > m: rets.append((1 - cost) if y else -cost); ev.append(f - cost)
        out[m] = (len(rets), mean(ev) * 100, mean(rets) * 100)
    print(f"{code:6s} {len(rows):4d} {mean([r['vol'] for r in rows]):9,.0f} {mean(spread):6.1f}c {mean(gap):6.1f}p {sum(g > 3 for g in gap) / len(gap):6.0%} "
          f"{mean([br(k, r['y']) for r, k in zip(rows, kal)]):8.4f} {mean([br(r['bfe'], r['y']) for r in rows]):8.4f} | "
          f"{out[0.0][0]:4d}, {out[0.0][1]:+5.1f}c, {out[0.0][2]:+6.1f}c | {out[0.02][0]:4d}, {out[0.02][2]:+6.1f}c")
json.dump({k: v for k, v in results.items()}, open('thin_results.json', 'w'))
