#!/usr/bin/env python3
"""adn-obpmap - OpenBridge recorder (HB9TVW).

Reads the OpenBridge state from the local ADN Monitor websocket (same data the
dashboard uses) and keeps 24 h of 30-second activity buckets in
<OBPMAP_DIR>/data/history.json for the OBP map page:
  per OBP: streams RX / TX and talk time RX / TX
  flows  : source OBP (or LOCAL) -> destination OBP, count and talk time
  health : OBP link outages (30 days) + Telegram alert on down / up
  tops   : talkgroup and operator rankings (1 h / 24 h / 7 days) in tops.json
Only the Python standard library is used.
"""
import base64, json, os, re, signal, socket, struct, subprocess, sys, threading, time, urllib.parse, urllib.request

# All settings come from environment variables (see system/obp-recorder.service).
BASE = os.environ.get('OBPMAP_DIR', '/opt/obpmap')

WS_HOST = os.environ.get('OBP_WS_HOST', '127.0.0.1')
WS_PORT = int(os.environ.get('OBP_WS_PORT', '8080'))   # port of the ADN Monitor (its /ws websocket)
OUT = BASE + '/data/history.json'
STEP = 30            # bucket size in seconds
KEEP = 24 * 3600     # history length
LSTEP = 600          # long history: 10-minute buckets ...
LKEEP = 7 * 86400    # ... kept for 7 days
STALE = 15           # seconds without seeing a stream -> it has ended
MIN_TX = 0.5         # a TX forward visible for less than this was quenched at once by BCSQ (the peer already had the stream)
CONT = 1.5           # sightings closer than this count as continuous visible time
HEALTH_DELAY = 120   # an OBP must stay down/up this long before it counts (no false alarms)
HEALTH_KEEP = 30 * 86400
TG_CONF = os.environ.get('OBP_TELEGRAM_CONF', '/etc/obpmap/telegram.json')   # {"token": "...", "chat_id": "..."}; missing = no alerts
SERVER_NAME = os.environ.get('OBP_SERVER_NAME', 'ADN server')
ALERT_LANG = os.environ.get('OBP_ALERT_LANG', 'en')   # en or it
MSG = {'en': ('disconnected since', 'connected again after', 'd'), 'it': ('scollegato dalle', 'di nuovo collegato dopo', 'g')}.get(ALERT_LANG, ('disconnected since', 'connected again after', 'd'))
STATS = BASE + '/data/stats.json'   # 5-min buckets of talkgroups / operators (7 days)
TOPS = BASE + '/data/tops.json'     # small ranking file read by the page
SSTEP = 300
SKEEP = 7 * 86400
TOPN = 25


def log(*a):
    print(time.strftime('%Y-%m-%d %H:%M:%S'), *a, flush=True)


class History:
    def __init__(self):
        self.buckets = {}            # t -> {'o': {obp: [rx, tx, rxt, txt, quenched]}, 'f': {"a>b": [n, secs, quenched]}}
        self.long = {}               # same, 10-minute buckets for 7 days
        self.obps = {}
        self.since = int(time.time())
        self.st = {}                 # obp -> [up(bool), since]
        self.out = []                # [obp, start, end (0 = still down)]
        self.hsince = int(time.time())
        try:
            with open(OUT, encoding='utf-8') as fh:
                d = json.load(fh)
            self.since = d.get('since', self.since)
            self.obps = d.get('obps', {})
            self.st = d.get('st', {})
            self.out = d.get('out', [])
            self.hsince = d.get('hsince', self.hsince)
            for t, o, f in d.get('b', []):
                self.buckets[int(t)] = {'o': o, 'f': f}
            for t, o, f in d.get('l', []):
                self.long[int(t)] = {'o': o, 'f': f}
            if not self.long:                # first start with this version: seed from the 24 h buckets
                for t, v in self.buckets.items():
                    lb = self.long.setdefault(t // LSTEP * LSTEP, {'o': {}, 'f': {}})
                    for k, x in v['o'].items():
                        y = lb['o'].setdefault(k, [0, 0, 0, 0, 0, 0])
                        for i, val in enumerate(x[:6]):
                            y[i] += val
                    for k, x in v['f'].items():
                        y = lb['f'].setdefault(k, [0, 0, 0])
                        for i, val in enumerate(x[:3]):
                            y[i] += val
            log('history loaded:', len(self.buckets), 'buckets')
        except FileNotFoundError:
            log('no history yet, starting fresh')
        except Exception as e:
            log('history unreadable, starting fresh:', e)

    def bucket(self, ts):
        return self.buckets.setdefault(int(ts) // STEP * STEP, {'o': {}, 'f': {}})

    def lbucket(self, ts):
        return self.long.setdefault(int(ts) // LSTEP * LSTEP, {'o': {}, 'f': {}})

    def add(self, ts, obp, idx, val):
        for b in (self.bucket(ts), self.lbucket(ts)):
            o = b['o'].setdefault(obp, [0, 0, 0, 0, 0, 0])
            while len(o) < 6:
                o.append(0)
            o[idx] += val

    def flow(self, ts, key, secs, quenched=False):
        for b in (self.bucket(ts), self.lbucket(ts)):
            f = b['f'].setdefault(key, [0, 0, 0])
            while len(f) < 3:
                f.append(0)
            if quenched:
                f[2] += 1
            else:
                f[0] += 1
                f[1] += secs

    def save(self):
        cut = time.time() - KEEP
        for t in [t for t in self.buckets if t < cut]:
            del self.buckets[t]
        lcut = time.time() - LKEEP
        for t in [t for t in self.long if t < lcut]:
            del self.long[t]

        def pack(src):
            out = []
            for t, v in sorted(src.items()):
                o = {k: [x[0], x[1], round(x[2]), round(x[3])] + (x[4:6] if len(x) > 5 and x[5] else [x[4]] if len(x) > 4 and x[4] else [])
                     for k, x in v['o'].items()}
                f = {k: [x[0], round(x[1])] + ([x[2]] if len(x) > 2 and x[2] else []) for k, x in v['f'].items()}
                out.append([t, o, f])
            return out
        b = pack(self.buckets)
        hcut = time.time() - HEALTH_KEEP
        self.out = [o for o in self.out if not o[2] or o[2] >= hcut]
        d = {'v': 3, 'step': STEP, 'since': self.since, 'updated': int(time.time()),
             'obps': self.obps, 'b': b, 'lstep': LSTEP, 'l': pack(self.long), 'st': self.st, 'out': self.out, 'hsince': self.hsince}
        tmp = OUT + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(d, fh, separators=(',', ':'))
        os.replace(tmp, OUT)


H = History()


class Stats:
    def __init__(self):
        self.b = {}                  # t -> {'t': {tg: [n, s]}, 'c': {call: [n, s, id, tg, via]}}
        self.tgn, self.csn = {}, {}  # names learnt from the Monitor last-heard feed
        self.recent = {}             # obp -> last calls [ts, dir, call, tg, id, secs]
        try:
            with open(STATS, encoding='utf-8') as fh:
                d = json.load(fh)
            self.b = {int(k): v for k, v in d.get('b', {}).items()}
            self.tgn, self.csn = d.get('tgn', {}), d.get('csn', {})
            self.recent = d.get('recent', {})
            log('stats loaded:', len(self.b), 'buckets')
        except FileNotFoundError:
            pass
        except Exception as e:
            log('stats unreadable, starting fresh:', e)

    def add(self, ts, call, tg, dmrid, via, secs):
        b = self.b.setdefault(int(ts) // SSTEP * SSTEP, {'t': {}, 'c': {}})
        x = b['t'].setdefault(str(tg), [0, 0])
        x[0] += 1
        x[1] += secs
        y = b['c'].setdefault(str(call), [0, 0, dmrid, str(tg), via])
        y[0] += 1
        y[1] += secs
        y[2], y[3], y[4] = dmrid, str(tg), via

    def obp_call(self, ts, obp, d, call, tg, dmrid, secs):
        b = self.b.setdefault(int(ts) // SSTEP * SSTEP, {'t': {}, 'c': {}})
        x = b.setdefault('o', {}).setdefault(obp, {}).setdefault(str(tg), [0, 0])
        x[0] += 1
        x[1] += secs
        r = self.recent.setdefault(obp, [])
        r.insert(0, [int(ts), d, str(call), str(tg), dmrid, round(secs)])
        del r[15:]

    def names(self, lh):
        for e in lh or []:
            tg, tn = str(e.get('tg_num', '')), e.get('tg_callsign') or ''
            if tg and tn:
                self.tgn[tg] = tn
            sub = e.get('subscriber') or []
            if len(sub) >= 2 and sub[0] and sub[1]:
                self.csn[str(sub[0])] = sub[1]

    def save(self):
        now = time.time()
        for k in [k for k in self.b if k < now - SKEEP]:
            del self.b[k]
        rr, used_t, used_c = {}, set(), set()
        for win in (3600, 86400, SKEEP):
            T, C = {}, {}
            for k, v in self.b.items():
                if k < now - win:
                    continue
                for tg, (n, s) in v['t'].items():
                    a = T.setdefault(tg, [0, 0]); a[0] += n; a[1] += s
                for cs, (n, s, i, tg, via) in v['c'].items():
                    a = C.setdefault(cs, [0, 0, i, tg, via, 0])
                    a[0] += n; a[1] += s
                    if k >= a[5]:
                        a[2], a[3], a[4], a[5] = i, tg, via, k
            out = {}
            for key, src in (('n', 0), ('t', 1)):
                tt = sorted(T.items(), key=lambda x: -x[1][src])[:TOPN]
                cc = sorted(C.items(), key=lambda x: -x[1][src])[:TOPN]
                used_t.update(x[0] for x in tt)
                used_t.update(x[1][3] for x in cc)
                used_c.update(x[0] for x in cc)
                out[key] = {'tg': [[k, v[0], round(v[1])] for k, v in tt],
                            'cs': [[k, v[0], round(v[1]), v[2], v[3], v[4]] for k, v in cc]}
            out['tot'] = [sum(v[0] for v in T.values()), round(sum(v[1] for v in T.values())), len(T), len(C)]
            rr[str(win)] = out
        per = {}
        for name in set(H.obps) | set(self.recent):
            T = {}
            for k, v in self.b.items():
                if k < now - 86400:
                    continue
                for tg, (n, s) in v.get('o', {}).get(name, {}).items():
                    a = T.setdefault(tg, [0, 0]); a[0] += n; a[1] += s
            top = sorted(T.items(), key=lambda x: -x[1][0])[:8]
            used_t.update(x[0] for x in top)
            for c in self.recent.get(name, []):
                used_t.add(c[3]); used_c.add(c[2])
            sp_rx, sp_tx, t0 = [0] * 288, [0] * 288, int(now) // 300 * 300 - 287 * 300
            for k, v in H.buckets.items():
                i = (k - t0) // 300
                if 0 <= i < 288 and name in v['o']:
                    sp_rx[i] += v['o'][name][0]; sp_tx[i] += v['o'][name][1]
            per[name] = {'last': self.recent.get(name, []), 'tg': [[k, v[0], round(v[1])] for k, v in top],
                         'spark': [sp_rx, sp_tx], 'spark0': t0}
        tops = {'v': 2, 'updated': int(now), 'r': rr, 'obp': per,
                'obps': H.obps, 'st': H.st, 'out': H.out, 'hsince': H.hsince,
                'tgn': {k: self.tgn[k] for k in used_t if k in self.tgn},
                'csn': {k: self.csn[k] for k in used_c if k in self.csn}}
        for path, data in ((TOPS, tops), (STATS, {'v': 1, 'b': self.b, 'tgn': self.tgn, 'csn': self.csn, 'recent': self.recent})):
            tmp = path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as fh:
                json.dump(data, fh, separators=(',', ':'))
            os.replace(tmp, path)


S = Stats()

RHYTHM = BASE + '/data/rhythm.json'       # calls per hour of the week (UTC), all weeks since the start
INSIGHTS = BASE + '/data/insights.json'   # small file for the Insights page and the shared ADN overview


def week_no(ts):
    """Number of the week (UTC, weeks start on Monday 00:00)."""
    return int((ts - 345600) // 604800)


class Rhythm:
    """Calls per hour of the week (168 cells, Monday 00 UTC first), summed over every week since the start."""
    def __init__(self):
        self.d = {'v': 1, 'since': int(time.time()), 'all': [0] * 168, 'tg': {}}
        try:
            with open(RHYTHM, encoding='utf-8') as fh:
                self.d = json.load(fh)
        except FileNotFoundError:
            pass
        except Exception as e:
            log('rhythm unreadable, starting fresh:', e)

    def add(self, ts, tg):
        g = time.gmtime(ts)
        i = g.tm_wday * 24 + g.tm_hour
        self.d['all'][i] += 1
        self.d['tg'].setdefault(str(tg), [0] * 168)[i] += 1
        # calls per talkgroup, hour of the week and week (last 8 weeks): finds the nets that repeat every week
        wk = str(week_no(ts))
        c = self.d.setdefault('occ', {}).setdefault(str(tg), {}).setdefault(str(i), {})
        c[wk] = c.get(wk, 0) + 1

    def save(self):
        old = week_no(time.time()) - 8
        occ = self.d.setdefault('occ', {})
        for g in list(occ):
            for cell in list(occ[g]):
                occ[g][cell] = {w: n for w, n in occ[g][cell].items() if int(w) > old}
                if not occ[g][cell]:
                    del occ[g][cell]
            if not occ[g]:
                del occ[g]
        tg = self.d['tg']
        if len(tg) > 120:                          # keep the 80 busiest talkgroups
            keep = sorted(tg, key=lambda k: -sum(tg[k]))[:80]
            self.d['tg'] = {k: tg[k] for k in keep}
        tmp = RHYTHM + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(self.d, fh, separators=(',', ':'))
        os.replace(tmp, RHYTHM)


RH = Rhythm()

MONTHLY = BASE + '/data/monthly.json'   # calls, talk time, talkgroups and operators per month (13 months)


class Monthly:
    def __init__(self):
        self.d = {'v': 1, 'm': {}, 'sent': ''}
        try:
            with open(MONTHLY, encoding='utf-8') as fh:
                self.d = json.load(fh)
        except FileNotFoundError:
            pass
        except Exception as e:
            log('monthly unreadable, starting fresh:', e)

    def add(self, ts, call, tg, secs):
        m = self.d['m'].setdefault(time.strftime('%Y-%m', time.localtime(ts)), {'n': 0, 's': 0, 'tg': {}, 'ops': {}})
        m['n'] += 1
        m['s'] += round(secs)
        m['tg'][str(tg)] = m['tg'].get(str(tg), 0) + 1
        m['ops'][str(call)] = m['ops'].get(str(call), 0) + 1

    def save(self):
        keep = sorted(self.d['m'])[-13:]
        self.d['m'] = {k: self.d['m'][k] for k in keep}
        tmp = MONTHLY + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(self.d, fh, separators=(',', ':'))
        os.replace(tmp, MONTHLY)


MO = Monthly()


class NewYear:
    """The New Year wave: calls per country (from the DMR ID) in 10-minute steps, from 31 December 10:00 UTC
    to 1 January 12:00 UTC, so that every country's local midnight is covered. Saved in data/newyear-YYYY.json."""
    def __init__(self):
        self.d, self.dirty = None, False

    def window(self, ts):
        g = time.gmtime(ts)
        if g.tm_mon == 12 and g.tm_mday == 31 and g.tm_hour >= 10:
            return g.tm_year + 1
        if g.tm_mon == 1 and g.tm_mday == 1 and g.tm_hour < 12:
            return g.tm_year
        return None

    def add(self, ts, call, dmrid, tg):
        year = self.window(ts)
        if not year:
            return
        path = BASE + '/data/newyear-%d.json' % year
        if self.d is None or self.d.get('year') != year:
            try:
                with open(path, encoding='utf-8') as fh:
                    self.d = json.load(fh)
            except Exception:
                self.d = {'v': 1, 'year': year, 'step': 600, 'c': {}}
        mcc = str(dmrid or '')[:3]
        if len(str(dmrid or '')) < 7 or not mcc.isdigit():
            return
        b = self.d['c'].setdefault(mcc, {}).setdefault(str(int(ts) // 600 * 600), [0, []])
        b[0] += 1
        if call and call not in b[1] and len(b[1]) < 12:
            b[1].append(call)
        self.d['tgs'] = self.d.get('tgs', {})
        self.d['tgs'][str(tg)] = self.d['tgs'].get(str(tg), 0) + 1
        self.dirty = True

    def save(self):
        if not self.dirty or not self.d:
            return
        path = BASE + '/data/newyear-%d.json' % self.d['year']
        with open(path + '.tmp', 'w', encoding='utf-8') as fh:
            json.dump(self.d, fh, separators=(',', ':'))
        os.replace(path + '.tmp', path)
        self.dirty = False


NY = NewYear()


# ---------------- "where am I heard?": the last calls of every operator and where they went ----------------
HEARD_DIR = BASE + '/data/heard'          # one small file per first character of the callsign
HEARD_N = 25                               # calls kept per operator (7 days at most)


def hkey(call):
    c = str(call)[:1].lower()
    return c if c.isalnum() else '_'


class Heard:
    def __init__(self):
        self.d, self.dirty = {}, set()
        try:
            for f in os.listdir(HEARD_DIR):
                if f.endswith('.json'):
                    with open(os.path.join(HEARD_DIR, f), encoding='utf-8') as fh:
                        self.d[f[:-5]] = json.load(fh)
        except FileNotFoundError:
            pass
        except Exception as e:
            log('heard unreadable, starting fresh:', e)

    def add(self, ts, call, tg, src, dests, secs):
        if not call or call == '?':
            return
        k = hkey(call)
        e = self.d.setdefault(k, {}).setdefault(str(call), [])
        e.insert(0, [int(ts), str(tg), src, sorted(dests), round(secs)])
        e.sort(key=lambda x: -x[0])
        del e[HEARD_N:]
        self.dirty.add(k)

    def save(self, now):
        cut = now - 7 * 86400
        os.makedirs(HEARD_DIR, exist_ok=True)
        for k in list(self.dirty):
            part = self.d.get(k, {})
            for c in list(part):
                part[c] = [x for x in part[c] if x[0] >= cut]
                if not part[c]:
                    del part[c]
            out = {c: {'n': S.csn.get(c, ''), 'c': v} for c, v in part.items()}
            path = os.path.join(HEARD_DIR, k + '.json')
            with open(path + '.tmp', 'w', encoding='utf-8') as fh:
                json.dump(out, fh, separators=(',', ':'))
            os.replace(path + '.tmp', path)
        self.dirty.clear()


HE = Heard()
for _k, _v in list(HE.d.items()):          # files hold {call: {'n': name, 'c': calls}}: keep only the calls in memory
    HE.d[_k] = {c: (x['c'] if isinstance(x, dict) else x) for c, x in _v.items()}


# ---------------- QSOs of the day, "what if" per link, new callsigns, watch list ----------------
def mcc_of(dmrid):
    x = str(dmrid or '')
    return x[:3] if len(x) >= 7 and x[:3].isdigit() else ''


def save_json(path, data):
    with open(path + '.tmp', 'w', encoding='utf-8') as fh:
        json.dump(data, fh, separators=(',', ':'))
    os.replace(path + '.tmp', path)


QSOS = BASE + '/data/qsos.json'
QGAP = 90          # an over starting less than 90 s after the previous one ended, same TG, continues the conversation


class Qsos:
    """Consecutive overs on the same talkgroup grouped into conversations (at least 2 stations, 3 overs).
    Every day keeps the longest one, the one with most countries and the one with most stations."""
    def __init__(self):
        self.open, self.dirty = {}, False
        self.d = {'v': 1, 'days': {}, 'recent': []}
        try:
            with open(QSOS, encoding='utf-8') as fh:
                self.d.update(json.load(fh))
        except FileNotFoundError:
            pass
        except Exception as e:
            log('qsos unreadable, starting fresh:', e)

    def add(self, ts, call, tg, dmrid, secs):
        tg, call = str(tg), str(call)
        if not call or call == '?' or not tg.isdigit():
            return
        c = self.open.get(tg)
        if c and (ts - c['end'] > QGAP or ts < c['start'] - QGAP):
            self.close(tg)
            c = None
        if not c:
            c = self.open[tg] = {'start': ts, 'end': ts, 'overs': 0, 'talk': 0.0, 'calls': {}, 'mcc': {}}
        c['end'] = max(c['end'], ts + secs)
        c['overs'] += 1
        c['talk'] += secs
        if call in c['calls'] or len(c['calls']) < 40:
            c['calls'][call] = c['calls'].get(call, 0) + 1
        m = mcc_of(dmrid)
        if m:
            c['mcc'][m] = c['mcc'].get(m, 0) + 1

    def tick(self, now):
        for tg in [t for t, c in self.open.items() if now - c['end'] > QGAP + STALE]:
            self.close(tg)

    def close(self, tg):
        c = self.open.pop(tg)
        if len(c['calls']) < 2 or c['overs'] < 3:
            return
        q = {'tg': tg, 'start': int(c['start']), 'len': int(c['end'] - c['start']), 'overs': c['overs'], 'talk': round(c['talk']),
             'calls': sorted(c['calls'].items(), key=lambda x: -x[1]), 'mcc': sorted(c['mcc'], key=lambda m: -c['mcc'][m])}
        day = time.strftime('%Y-%m-%d', time.localtime(c['start']))
        d = self.d['days'].setdefault(day, {'n': 0})
        d['n'] += 1
        for key, score in (('long', lambda x: (x['len'], x['overs'])),
                           ('intl', lambda x: (len(x['mcc']), len(x['calls']))),
                           ('many', lambda x: (len(x['calls']), x['overs']))):
            if key not in d or score(q) > score(d[key]):
                d[key] = q
        self.d['recent'].insert(0, q)
        del self.d['recent'][12:]
        self.dirty = True

    def save(self, now):
        if not self.dirty and self.d.get('today') == time.strftime('%Y-%m-%d', time.localtime(now)):
            return
        keep = sorted(self.d['days'])[-8:]
        self.d['days'] = {k: self.d['days'][k] for k in keep}
        self.d['today'] = time.strftime('%Y-%m-%d', time.localtime(now))
        self.d['yesterday'] = time.strftime('%Y-%m-%d', time.localtime(now - 86400))
        self.d['updated'] = int(now)
        save_json(QSOS, self.d)
        self.dirty = False


QS = Qsos()

ORIGINS = BASE + '/data/origins.json'


class Origins:
    """Per OBP the talkgroups and caller countries of the calls that reached this server FIRST through it
    (daily buckets, 7 days): the page works out what came only through one link."""
    def __init__(self):
        self.d, self.dirty = {}, False
        try:
            with open(ORIGINS, encoding='utf-8') as fh:
                self.d = {int(k): v for k, v in json.load(fh).get('days', {}).items()}
        except FileNotFoundError:
            pass
        except Exception as e:
            log('origins unreadable, starting fresh:', e)

    def add(self, ts, src, tg, dmrid):
        o = self.d.setdefault(int(ts) // 86400 * 86400, {}).setdefault(src, {'t': {}, 'c': {}})
        o['t'][str(tg)] = o['t'].get(str(tg), 0) + 1
        m = mcc_of(dmrid)
        if m:
            o['c'][m] = o['c'].get(m, 0) + 1
        self.dirty = True

    def save(self, now):
        if not self.dirty:
            return
        for k in [k for k in self.d if k < now - 8 * 86400]:
            del self.d[k]
        save_json(ORIGINS, {'v': 1, 'updated': int(now), 'days': self.d})
        self.dirty = False


OR = Origins()

KNOWN = BASE + '/data/known.json'          # every callsign seen since the start, with the time it was first heard
NEWCALLS = BASE + '/data/newcalls.json'    # callsigns heard for the first time (30 days)
LEARN = 7 * 86400                          # the first week only learns: everybody would be "new"
NEWCALLS_TG = os.environ.get('OBP_NEWCALLS', '0') != '0'   # Telegram notice of new callsigns (at most one message per hour)
NCTXT = {'en': 'New callsigns on this server', 'it': 'Nuovi nominativi su questo server'}.get(ALERT_LANG, 'New callsigns on this server')
CALL_RE = re.compile(r'^(?=.*[A-Z])(?=.*[0-9])[A-Z0-9]{3,8}$')


class NewCalls:
    def __init__(self):
        self.dirty, self.pending, self.sent = False, [], 0
        try:
            with open(KNOWN, encoding='utf-8') as fh:
                self.k = json.load(fh)
        except Exception:
            self.k = {'since': int(time.time()), 'c': {}}
            for part in HE.d.values():                       # what is already known counts as known, not new
                for c, v in part.items():
                    self.k['c'][c] = min(x[0] for x in v) if v else int(time.time())
            for t, b in S.b.items():
                for c in b.get('c', {}):
                    self.k['c'][c] = min(self.k['c'].get(c, t), t)
            self.dirty = True
            log('known callsigns started with', len(self.k['c']))
        try:
            with open(NEWCALLS, encoding='utf-8') as fh:
                self.new = json.load(fh).get('new', [])
        except Exception:
            self.new = []

    def add(self, ts, call, tg, dmrid, src):
        call = str(call).upper()
        if call in self.k['c'] or not CALL_RE.match(call):
            return
        self.k['c'][call] = int(ts)
        self.dirty = True
        if ts - self.k['since'] < LEARN:
            return
        self.new.insert(0, [int(ts), call, str(tg), dmrid, src])
        self.pending.append(call)

    def save(self, now):
        if NEWCALLS_TG and self.pending and now - self.sent >= 3600:
            self.sent, calls, self.pending = now, self.pending[:25], []
            telegram('\U0001F44B <b>%s</b> · %s: %s' % (SERVER_NAME, NCTXT, ', '.join(
                (c + (' ' + S.csn[c] if S.csn.get(c) else '')) for c in calls)))
        if not self.dirty:
            return
        self.new = [x for x in self.new if x[0] >= now - 30 * 86400][:300]
        save_json(KNOWN, self.k)
        save_json(NEWCALLS, {'v': 1, 'updated': int(now), 'since': self.k['since'], 'learn': LEARN, 'known': len(self.k['c']),
                             'new': self.new, 'csn': {x[1]: S.csn[x[1]] for x in self.new if S.csn.get(x[1])}})
        self.dirty = False


NC = NewCalls()

WATCH = {w.strip().upper() for w in os.environ.get('OBP_WATCH', '').split(',') if w.strip()}   # callsigns or TG numbers
WTXT2 = {'en': ('is on the air on', 'is active, now'), 'it': ('è in aria su', 'è attivo, ora')}.get(ALERT_LANG, ('is on the air on', 'is active, now'))
WSEEN = {'last': {}, 'streams': {}}


def watch(tg, call, now, sid=None):
    """Telegram notice when a callsign or a talkgroup of OBP_WATCH comes on the air (at most every 30 min each)."""
    if not WATCH:
        return
    if sid is not None:
        if sid in WSEEN['streams']:
            return
        WSEEN['streams'][sid] = now
        for k in [k for k, t in WSEEN['streams'].items() if now - t > 600]:
            del WSEEN['streams'][k]
    tg, call = str(tg), str(call).upper()
    for key in (call, tg, 'TG' + tg):
        if key in WATCH and now - WSEEN['last'].get(key, 0) > 1800:
            WSEEN['last'][key] = WSEEN['last'][call] = WSEEN['last'][tg] = WSEEN['last']['TG' + tg] = now
            name = S.tgn.get(tg, '')
            if key == call:
                text = '%s %s TG %s%s' % (call, WTXT2[0], tg, (' ' + name) if name else '')
            else:
                text = 'TG %s%s %s: %s' % (tg, (' ' + name) if name else '', WTXT2[1], call)
            telegram('\U0001F514 <b>%s</b> · %s' % (SERVER_NAME, text.replace('<', '&lt;')))
            return


WAKE = float(os.environ.get('OBP_WAKE', '0') or 0)   # hours: notice when ANY talkgroup comes back after this much silence; 0 = off
WKTXT = {'en': 'wakes up after %s of silence: %s', 'it': 'si risveglia dopo %s di silenzio: %s'}.get(ALERT_LANG, 'wakes up after %s of silence: %s')
WAKE_LAST = {}
if WAKE:
    for _t, _b in S.b.items():                       # last activity of every talkgroup, from the 5-minute stats (survives restarts)
        for _g in _b.get('t', {}):
            WAKE_LAST[_g] = max(WAKE_LAST.get(_g, 0), _t + SSTEP)


def wake(tg, call, now):
    tg = str(tg)
    if not WAKE or not tg.isdigit():
        return
    last = WAKE_LAST.get(tg)
    WAKE_LAST[tg] = now
    if last and now - last >= WAKE * 3600:
        name = S.tgn.get(tg, '')
        text = 'TG %s%s ' % (tg, (' ' + name) if name else '') + WKTXT % (dur(now - last), str(call))
        telegram('\u23F0 <b>%s</b> · %s' % (SERVER_NAME, text.replace('<', '&lt;')))


def local_calls(ct, now):
    """Calls keyed on this server's own repeaters and hotspots (main dashboard view of the Monitor)."""
    def walk(x, depth):
        if depth > 5 or not isinstance(x, dict):
            return
        if x.get('TS') is True and x.get('TRX') == 'RX':
            tg = re.sub(r'\D', '', str(x.get('TG') or ''))
            if tg:
                watch(tg, x.get('CALL') or '?', now, 'L%s' % x.get('STREAM'))
                wake(tg, x.get('CALL') or '?', now)
            return
        for v in x.values():
            walk(v, depth + 1)
    if WATCH or WAKE:
        walk({'M': ct.get('MASTERS') or {}, 'P': ct.get('PEERS') or {}}, 0)


# ---------------- link quality: ping every OBP partner ----------------
QUALITY = BASE + '/data/quality.json'
QSTEP = 600                                  # one measurement every 10 minutes, 7 days kept
PING = os.environ.get('OBP_PING', '1') != '0'
IPS = {}                                     # obp -> address of the partner
PARTNERS = '/etc/obpmap/partners.json'       # written by obpmap-partners (root, cron) from adn-server.yaml
PART = {'t': 0, 'd': {}}


def partner_ip(name, nid):
    """Partner address from partners.json (re-read every 10 minutes), by OBP name or NETWORK_ID."""
    if time.time() - PART['t'] > 600:
        PART['t'] = time.time()
        try:
            with open(PARTNERS, encoding='utf-8') as fh:
                PART['d'] = json.load(fh)
        except Exception:
            PART['d'] = {}
    return PART['d'].get(name) or PART['d'].get('#%s' % nid)


class Quality:
    def __init__(self):
        self.d = {}                          # obp -> [[t, rtt ms or None, loss %], ...]
        self.alert = {}
        self.last_alert = {}                 # at most one notice per link every 6 hours
        try:
            with open(QUALITY, encoding='utf-8') as fh:
                self.d = json.load(fh).get('q', {})
        except FileNotFoundError:
            pass
        except Exception as e:
            log('quality unreadable, starting fresh:', e)

    def measure(self, name, ip):
        try:
            r = subprocess.run(['ping', '-n', '-q', '-c', '5', '-i', '0.5', '-W', '2', ip],
                               capture_output=True, text=True, timeout=20)
            out = r.stdout
        except Exception:
            return
        m = re.search(r'([\d.]+)% packet loss', out)
        loss = float(m.group(1)) if m else 100.0
        m = re.search(r'= [\d.]+/([\d.]+)/', out)
        rtt = round(float(m.group(1)), 1) if m else None
        self.d.setdefault(name, []).append([int(time.time()), rtt, round(loss)])
        self.check(name)

    def check(self, name):
        """Telegram notice when a link stays bad for 30 minutes (3 measurements), and when it is good again."""
        v = self.d.get(name, [])
        if len(v) < 12 or not QTXT or not os.path.exists(TG_CONF):
            return
        earlier = v[:-3]
        # a partner that never (or rarely) answers ping has a firewall that blocks it: nothing to compare with
        answered = [x for x in earlier if x[2] < 100 and x[1] is not None]
        if len(answered) < max(9, len(earlier) // 2):
            return
        good = sorted(x[1] for x in answered)
        base = good[len(good) // 2]
        last = v[-3:]
        # bad = on average 30 % of the pings lost in the last half hour, or the round trip doubled (+100 ms at least)
        loss = sum(x[2] for x in last) / 3
        slow = all(x[1] is not None and x[1] > max(2 * base, base + 100) for x in last)
        bad = loss >= 30 or slow
        ok = all(x[2] < 10 and x[1] is not None and x[1] < 1.5 * base + 20 for x in last)
        nm = name.replace('OBP-', '')
        if bad and not self.alert.get(name) and time.time() - self.last_alert.get(name, 0) > 6 * 3600:
            self.alert[name] = True
            self.last_alert[name] = time.time()
            telegram('\U0001F422 <b>%s</b> · ' % SERVER_NAME + QTXT[0] % (nm, last[-1][1] if last[-1][1] is not None else '–', last[-1][2], base))
        elif ok and self.alert.get(name):
            self.alert[name] = False
            telegram('✅ <b>%s</b> · ' % SERVER_NAME + QTXT[1] % nm)

    def run(self):
        while True:
            t0 = time.time()
            for name, ip in list(IPS.items()):
                if PING and ip:
                    self.measure(name, ip)
            cut = time.time() - 7 * 86400
            for k in list(self.d):
                self.d[k] = [x for x in self.d[k] if x[0] >= cut]
            try:
                with open(QUALITY + '.tmp', 'w', encoding='utf-8') as fh:
                    json.dump({'v': 1, 'step': QSTEP, 'q': self.d}, fh, separators=(',', ':'))
                os.replace(QUALITY + '.tmp', QUALITY)
            except Exception as e:
                log('quality save error:', e)
            time.sleep(max(30, QSTEP - (time.time() - t0)))


QTXT = {'en': ('%s is slow or losing packets: %s ms, %s %% lost (usually %s ms).', '%s is fine again.'),
        'it': ('%s è lento o perde pacchetti: %s ms, %s %% persi (di solito %s ms).', '%s funziona di nuovo bene.')}.get(ALERT_LANG)
Q = Quality()


def obp_address(info):
    """The partner's address, if the Monitor sends it (field names differ between versions)."""
    for k in ('TARGET_IP', 'IP', 'ip', 'TARGET_HOST', 'target_ip'):
        v = info.get(k)
        if isinstance(v, str) and v and v not in ('0.0.0.0', '127.0.0.1'):
            return v
    v = info.get('TARGET_SOCK') or info.get('target_sock')
    if isinstance(v, (list, tuple)) and v and isinstance(v[0], str):
        return v[0]
    return None


# ---------------- diary of the network: links added / removed and what changed afterwards ----------------
CHANGES = BASE + '/data/changes.json'


class Changes:
    def __init__(self):
        self.d = None
        try:
            with open(CHANGES, encoding='utf-8') as fh:
                self.d = json.load(fh)
        except FileNotFoundError:
            pass
        except Exception as e:
            log('changes unreadable, starting fresh:', e)

    def seen(self, names, now):
        if self.d is None:                   # first start: the links of today are the starting point, no events
            self.d = {'v': 1, 'since': int(now), 'known': {n: [int(now), int(now)] for n in names}, 'ev': []}
            return
        k = self.d['known']
        for n in names:
            if n not in k:
                self.d['ev'].append({'t': int(now), 'obp': n, 'type': 'added', 'nid': (H.obps.get(n) or {}).get('nid'),
                                     'before': metrics(now - 72 * 3600, now)})
                k[n] = [int(now), int(now)]
                log('new OBP link:', n)
            k[n][1] = int(now)
        for n, (a, b) in list(k.items()):
            if n not in names and now - b > 86400:   # gone from the Monitor for a day: removed
                self.d['ev'].append({'t': b, 'obp': n, 'type': 'removed', 'nid': (H.obps.get(n) or {}).get('nid'),
                                     'before': metrics(b - 72 * 3600, b)})
                del k[n]
                H.obps.pop(n, None)
                log('OBP link removed:', n)

    def update(self, now):
        if not self.d:
            return
        self.d['ev'] = [e for e in self.d['ev'] if e['t'] >= now - 180 * 86400]
        for e in self.d['ev']:
            if not e.get('done'):            # "after" grows until 72 hours have passed, then it stays
                e['after'] = metrics(e['t'], min(now, e['t'] + 72 * 3600))
                e['done'] = now >= e['t'] + 72 * 3600
        with open(CHANGES + '.tmp', 'w', encoding='utf-8') as fh:
            json.dump(self.d, fh, separators=(',', ':'))
        os.replace(CHANGES + '.tmp', CHANGES)


def metrics(t0, t1):
    """Calls per hour and BCSQ share between t0 and t1 (None when there are no data for that time)."""
    n = sum(c for k, v in S.b.items() if t0 <= k < t1 for c, sec in v['t'].values())
    have = [k for k in S.b if t0 <= k < t1]
    txc = qc = 0
    for t, v in H.long.items():
        if t0 <= t < t1:
            for x in v['o'].values():
                txc += x[1]; qc += x[4] if len(x) > 4 else 0
    hours = max(1e-9, (t1 - t0) / 3600)
    return {'h': round(hours, 1), 'calls_h': round(n / hours, 1) if have else None,
            'bcsq': round(100 * qc / (txc + qc)) if txc + qc else None}


CH = Changes()


def outage_effect(now):
    """For every OBP: how much the calls of the whole server changed while that link was down (last 7 days).
    A real-life "what if it was missing": traffic during the outage against the 2 hours before and after."""
    res = {}
    for o, a, b in H.out:
        b = b or now
        if b < now - 7 * 86400 or b - a < 600 or now - b < 7200 and b != now:
            continue
        def rate(t0, t1):
            ks = [k for k in S.b if t0 <= k < t1]
            return (sum(c for k in ks for c, sec in S.b[k]['t'].values()) / (len(ks) * SSTEP / 60)) if ks else None
        during = rate(a, b)
        around = [x for x in (rate(a - 7200, a), rate(b, b + 7200)) if x is not None]
        r = res.setdefault(o, {'n': 0, 'min': 0, 'd': 0.0, 'b': 0.0})
        r['n'] += 1
        r['min'] += round((b - a) / 60)
        if during is not None and around:
            r['d'] += during * (b - a)
            r['b'] += sum(around) / len(around) * (b - a)
    return {o: {'n': r['n'], 'min': r['min'], 'chg': round(100 * (r['d'] / r['b'] - 1)) if r['b'] else None} for o, r in res.items()}


def nets(now):
    """Nets that repeat every week: same talkgroup, same hour, clearly busier than usual in 3 of the last 5 weeks."""
    cur = week_no(now)
    weeks = [str(w) for w in range(cur - 4, cur + 1)]      # the last 4 full weeks and the current one
    found = []
    for tg, cells in RH.d.get('occ', {}).items():
        # a busy talkgroup is active at every hour: a net is an hour clearly busier than its usual level
        base = sum(wk.get(w, 0) for wk in cells.values() for w in weeks) / (168 * len(weeks))
        hit = {}
        for cell, wk in cells.items():
            act = [w for w in weeks if wk.get(w, 0) >= max(3, 4 * base)]
            if len(act) >= 3:
                hit[int(cell)] = round(sum(wk[w] for w in act) / len(act), 1)
        for c in sorted(hit):                   # merge hours that follow each other into one net
            if c - 1 in hit:
                continue
            h = 1
            while c + h in hit:
                h += 1
            found.append({'tg': tg, 'cell': c, 'hours': h, 'calls': round(sum(hit[c + i] for i in range(h)), 1)})
    found.sort(key=lambda x: x['cell'])
    return found


def ics(found, now):
    """Calendar file of the nets (weekly events), for phones and calendar apps."""
    monday = 345600 + week_no(now) * 604800
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//adn-obpmap//nets//EN', 'CALSCALE:GREGORIAN',
             'X-WR-CALNAME:%s nets' % SERVER_NAME]
    for x in found:
        t = monday + x['cell'] * 3600
        if t < now - 7200:
            t += 604800
        name = S.tgn.get(x['tg'], '')
        lines += ['BEGIN:VEVENT', 'UID:net-%s-%d@adn-obpmap' % (x['tg'], x['cell']),
                  'DTSTAMP:' + time.strftime('%Y%m%dT%H%M%SZ', time.gmtime(now)),
                  'DTSTART:' + time.strftime('%Y%m%dT%H%M%SZ', time.gmtime(t)),
                  'DURATION:PT%dH' % x['hours'], 'RRULE:FREQ=WEEKLY',
                  'SUMMARY:Net TG %s%s' % (x['tg'], (' ' + name) if name else ''),
                  'DESCRIPTION:Detected by adn-obpmap on %s (about %s calls)' % (SERVER_NAME, x['calls']),
                  'END:VEVENT']
    lines.append('END:VCALENDAR')
    tmp = BASE + '/data/nets.ics.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        fh.write('\r\n'.join(lines) + '\r\n')
    os.replace(tmp, BASE + '/data/nets.ics')


# ---------------- smart alerts (Telegram) ----------------
# 'auto' (default) = the nets of the net calendar, at their usual hour; or a list of talkgroups; '' = off
NET_TGS = {t.strip() for t in os.environ.get('OBP_NET_TGS', 'auto').split(',') if t.strip()}
NETS_NOW = []                  # nets of the calendar, refreshed every minute by insights()
SMART = os.environ.get('OBP_SMART_ALERTS', '1') != '0'
STXT = {'en': ('Unusual silence: no calls in the last hour, while this hour usually has about %s.',
               'Traffic is back after the silence.',
               '%s: share of forwards quenched by BCSQ went from %d %% to %d %% in the last 6 hours (routing changed somewhere?).',
               'Net started on TG %s%s (%s).',
               'Monthly report', 'calls', 'talk time', 'operators', 'Top talkgroups', 'Top operators', 'OBP links (uptime)'),
        'it': ('Silenzio insolito: nessuna chiamata nell\'ultima ora, mentre di solito a quest\'ora ce ne sono circa %s.',
               'Il traffico è ripreso dopo il silenzio.',
               '%s: la quota di inoltri rifiutati con BCSQ è passata dal %d %% al %d %% nelle ultime 6 ore (cambio di instradamento da qualche parte?).',
               'Net iniziato sul TG %s%s (%s).',
               'Rapporto mensile', 'chiamate', 'tempo di parlato', 'operatori', 'Talkgroup più attivi', 'Operatori più attivi',
               'Collegamenti OBP (disponibilità)')}.get(ALERT_LANG)
SM = {'silent': False, 'bcsq': {}, 'tg': {}}


def in_net(tg, now):
    """True when a net of the calendar on this talkgroup is due now (from 15 min before to its end)."""
    g = time.gmtime(now + 900)
    cell = g.tm_wday * 24 + g.tm_hour
    return any(x['tg'] == tg and 0 <= (cell - x['cell']) % 168 < x['hours'] for x in NETS_NOW)


def new_call(tg, call, now):
    """A call starts: Telegram notice when a net begins (calendar nets with 'auto', or the chosen talkgroups)."""
    tg = str(tg)
    last = SM['tg'].get(tg, 0)
    SM['tg'][tg] = now
    wanted = tg in NET_TGS or ('auto' in NET_TGS and in_net(tg, now))
    if SMART and STXT and wanted and now - last > 1800:
        name = S.tgn.get(tg, '')
        telegram('\U0001F4E2 <b>%s</b> · ' % SERVER_NAME + STXT[3] % (tg, (' ' + name) if name else '', call))


def smart(now):
    """Once a minute: unusual silence, and links whose BCSQ share changes suddenly."""
    if not SMART or not STXT or not os.path.exists(TG_CONF):
        return
    weeks = (now - RH.d['since']) / 604800
    if weeks >= 3:
        g = time.gmtime(now)
        avg = RH.d['all'][g.tm_wday * 24 + g.tm_hour] / weeks
        calls = sum(n for k, v in S.b.items() if k >= now - 3600 for n, sec in v['t'].values())
        if not SM['silent'] and avg >= 6 and calls == 0 and any(o.get('up') for o in H.obps.values()):
            SM['silent'] = True
            telegram('\U0001F910 <b>%s</b> · ' % SERVER_NAME + STXT[0] % round(avg))
        elif SM['silent'] and calls > 0:
            SM['silent'] = False
            telegram('\U0001F50A <b>%s</b> · ' % SERVER_NAME + STXT[1])
    t6, t7 = now - 6 * 3600, now - 7 * 86400
    for name in H.obps:
        a = [0, 0]
        for t, v in H.buckets.items():
            if t >= t6 and name in v['o']:
                x = v['o'][name]; a[0] += x[1]; a[1] += x[4] if len(x) > 4 else 0
        b = [0, 0]
        for t, v in H.long.items():
            if t7 <= t < t6 and name in v['o']:
                x = v['o'][name]; b[0] += x[1]; b[1] += x[4] if len(x) > 4 else 0
        if sum(a) < 40 or sum(b) < 200:
            continue
        p6, pb = round(100 * a[1] / sum(a)), round(100 * b[1] / sum(b))
        if abs(p6 - pb) >= 40 and now - SM['bcsq'].get(name, 0) > 12 * 3600:
            SM['bcsq'][name] = now
            telegram('\U0001F500 <b>%s</b> · ' % SERVER_NAME + STXT[2] % (name.replace('OBP-', ''), pb, p6))


def monthly_report(now):
    """On the 1st of the month from 09:00: Telegram summary of the month that just ended."""
    if not STXT or not os.path.exists(TG_CONF):
        return
    lt = time.localtime(now)
    if lt.tm_mday != 1 or lt.tm_hour < 9:
        return
    prev = time.strftime('%Y-%m', time.localtime(now - 2 * 86400))
    m = MO.d['m'].get(prev)
    if not m or MO.d.get('sent') == prev:
        return
    MO.d['sent'] = prev
    MO.save()
    lines = ['\U0001F4C5 <b>%s · %s %s</b>' % (SERVER_NAME, STXT[4], prev),
             '%d %s · %s %s · %d %s' % (m['n'], STXT[5], STXT[6], dur(m['s']), len(m['ops']), STXT[7])]
    top = sorted(m['tg'].items(), key=lambda x: -x[1])[:5]
    lines += ['', '<b>%s</b>' % STXT[8]] + ['%d. TG %s · %d' % (i + 1, (g + ' ' + S.tgn.get(g, '')).strip(), n) for i, (g, n) in enumerate(top)]
    topc = sorted(m['ops'].items(), key=lambda x: -x[1])[:5]
    lines += ['', '<b>%s</b>' % STXT[9]] + ['%d. %s · %d' % (i + 1, (c + ' ' + S.csn.get(c, '')).strip(), n) for i, (c, n) in enumerate(topc)]
    telegram('\n'.join(lines))
    log('monthly report sent for', prev)


def journey(ts, tg, src, dests):
    """Where each call came from and where it was forwarded, per talkgroup (5-min stats buckets, 7 days)."""
    b = S.b.setdefault(int(ts) // SSTEP * SSTEP, {'t': {}, 'c': {}})
    j = b.setdefault('j', {}).setdefault(str(tg), {})
    j['#' + src] = j.get('#' + src, 0) + 1          # one per call: where it came from
    for d in dests or ['']:
        k = src + '>' + d
        j[k] = j.get(k, 0) + 1


def insights(now):
    """insights.json: link value, rhythm, talkgroup journeys and a short summary (read by insights/ and other servers)."""
    t7 = now - 7 * 86400
    link = {}
    for t, v in H.long.items():
        if t < t7:
            continue
        for o, x in v['o'].items():
            a = link.setdefault(o, [0, 0, 0, 0])          # rx, rx duplicates, tx accepted, tx quenched
            a[0] += x[0]; a[1] += x[5] if len(x) > 5 else 0; a[2] += x[1]; a[3] += x[4] if len(x) > 4 else 0
    up7 = {}
    start = max(t7, H.hsince)
    for name in H.obps:
        down = sum(max(0, min(b or now, now) - max(a, start)) for o, a, b in H.out if o == name)
        up7[name] = round(100 * (1 - down / max(1, now - start)), 1)
    J, OPS = {}, {}
    n24 = s24 = 0
    ops24, tg24 = set(), {}
    for k, v in S.b.items():
        if k < t7:
            continue
        for tg, e in v.get('j', {}).items():
            a = J.setdefault(tg, {})
            for kk, n in e.items():
                a[kk] = a.get(kk, 0) + n
        for cs, x in v['c'].items():
            o = OPS.setdefault(x[3], {})
            o[cs] = o.get(cs, 0) + x[0]
        if k >= now - 86400:
            for tg, (n, sec) in v['t'].items():
                n24 += n; s24 += sec; tg24[tg] = tg24.get(tg, 0) + n
            ops24.update(v['c'])
    jt = sorted(J, key=lambda g: -sum(J[g].values()))[:25]
    journeys = {g: {'e': J[g], 'ops': sorted(OPS.get(g, {}).items(), key=lambda x: -x[1])[:6]} for g in jt}
    rtg = RH.d['tg']
    rtop = sorted(rtg, key=lambda k: -sum(rtg[k]))[:20]
    txc = sum(a[2] for a in link.values()); qc = sum(a[3] for a in link.values())
    try:
        with open(BASE + '/version.txt', encoding='utf-8') as fh:
            ver = fh.read().strip()
    except Exception:
        ver = ''
    up = sum(1 for o in H.obps.values() if o.get('up'))
    found = nets(now)
    NETS_NOW[:] = found
    ics(found, now)
    n1 = sum(n for k, v in S.b.items() if k >= now - 3600 for n, sec in v['t'].values())
    months = {}
    for k, m in MO.d['m'].items():
        months[k] = {'n': m['n'], 's': m['s'], 'ops': len(m['ops']),
                     'tg': sorted(m['tg'].items(), key=lambda x: -x[1])[:10],
                     'cs': sorted(m['ops'].items(), key=lambda x: -x[1])[:10]}
    for m in months.values():
        jt.extend(g for g, n in m['tg'])
    top24 = max(tg24.items(), key=lambda x: x[1])[0] if tg24 else ''
    out = {'v': 1, 'updated': int(now), 'server': SERVER_NAME, 'version': ver,
           'obps': H.obps, 'link': link, 'up7': up7,
           'out': [x for x in H.out if (x[2] or now) >= t7], 'hsince': H.hsince,
           'rhythm': {'since': RH.d['since'], 'all': RH.d['all'], 'tg': {k: rtg[k] for k in rtop}},
           'journeys': journeys, 'nets': found, 'months': months,
           'outage_effect': outage_effect(now), 'changes': (CH.d or {}).get('ev', [])[-30:],
           'changes_since': (CH.d or {}).get('since'), 'ping': bool(PING and IPS),
           'weeks': round((now - RH.d['since']) / 604800, 1),
           'tgn': {g: S.tgn[g] for g in set(jt) | set(rtop) | {top24} | {x['tg'] for x in found} | set(tg24) if g in S.tgn},
           'csn': {c: S.csn[c] for m in months.values() for c, n in m['cs'] if c in S.csn},
           'summary': {'calls24': n24, 'talk24': round(s24), 'ops24': len(ops24), 'obp_up': up, 'obp_total': len(H.obps),
                       'bcsq7': round(100 * qc / (txc + qc)) if txc + qc else None,
                       'uptime7': round(sum(up7.values()) / len(up7), 1) if up7 else None,
                       'top_tg24': top24, 'calls1h': n1,
                       'tg24': sorted(tg24.items(), key=lambda x: -x[1])[:10]}}
    tmp = INSIGHTS + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(out, fh, separators=(',', ':'))
    os.replace(tmp, INSIGHTS)
live = {}   # stream id -> {'first': ts, 'last': ts, 'seen': {(obp, dir): [first, last]}}
pending = {}  # obp -> time the raw state started to differ from the confirmed state


def hhmm(ts):
    return time.strftime('%H:%M', time.localtime(ts))


def dur(sec):
    sec = int(sec)
    if sec < 3600:
        return '%d min' % max(1, sec // 60)
    if sec < 86400:
        return '%d h %02d min' % (sec // 3600, sec % 3600 // 60)
    return '%d %s %d h' % (sec // 86400, MSG[2], sec % 86400 // 3600)


def telegram(text):
    if not os.path.exists(TG_CONF):
        return
    def run():
        try:
            with open(TG_CONF, encoding='utf-8') as fh:
                c = json.load(fh)
            data = urllib.parse.urlencode({'chat_id': c['chat_id'], 'text': text,
                                           'parse_mode': 'HTML'}).encode()
            urllib.request.urlopen('https://api.telegram.org/bot%s/sendMessage' % c['token'],
                                   data, timeout=15)
        except Exception as e:
            log('telegram error:', e)
    threading.Thread(target=run, daemon=True).start()


WEEKLY = os.environ.get('OBP_WEEKLY', '1') != '0'   # weekly Telegram summary (Monday 09:00 server time)
WEEK_STATE = BASE + '/data/weekly.json'
WTXT = {'en': ('Weekly summary', 'calls', 'talk time', 'operators', 'Top talkgroups', 'Top operators', 'OBP links (uptime 7 days)',
               'TX quenched by BCSQ'),
        'it': ('Riepilogo settimanale', 'chiamate', 'tempo di parlato', 'operatori', 'Talkgroup più attivi', 'Operatori più attivi',
               'Collegamenti OBP (disponibilità 7 giorni)', 'TX rifiutati con BCSQ')}.get(ALERT_LANG)


def weekly(now):
    """Once a week (Monday from 09:00, server local time) send a short summary of the last 7 days."""
    if not WEEKLY or not WTXT or not os.path.exists(TG_CONF):
        return
    lt = time.localtime(now)
    if lt.tm_wday != 0 or lt.tm_hour < 9:
        return
    week = time.strftime('%G-%V', lt)
    try:
        with open(WEEK_STATE, encoding='utf-8') as fh:
            if json.load(fh).get('sent') == week:
                return
    except Exception:
        pass
    with open(WEEK_STATE, 'w', encoding='utf-8') as fh:
        json.dump({'sent': week}, fh)
    t0 = now - 7 * 86400
    tg, cs, n, secs = {}, {}, 0, 0
    for k, v in S.b.items():
        if k < t0:
            continue
        for g, (c, s) in v['t'].items():
            a = tg.setdefault(g, [0, 0]); a[0] += c; a[1] += s; n += c; secs += s
        for c_, x in v['c'].items():
            a = cs.setdefault(c_, [0, 0]); a[0] += x[0]; a[1] += x[1]
    txc = qc = 0
    for t, v in H.long.items():
        if t >= t0:
            for x in v['o'].values():
                txc += x[1]; qc += x[4] if len(x) > 4 else 0
    W = WTXT
    lines = ['\U0001F4CA <b>%s · %s</b>' % (SERVER_NAME, W[0]),
             '%d %s · %s %s · %d %s' % (n, W[1], W[2], dur(secs), len(cs), W[3])]
    top = sorted(tg.items(), key=lambda x: -x[1][0])[:5]
    if top:
        lines += ['', '<b>%s</b>' % W[4]] + ['%d. TG %s · %d' % (i + 1, (g + ' ' + S.tgn.get(g, '')).strip(), c)
                                             for i, (g, (c, s)) in enumerate(top)]
    topc = sorted(cs.items(), key=lambda x: -x[1][0])[:5]
    if topc:
        lines += ['', '<b>%s</b>' % W[5]] + ['%d. %s · %d' % (i + 1, (c_ + ' ' + S.csn.get(c_, '')).strip(), c)
                                             for i, (c_, (c, s)) in enumerate(topc)]
    rows = []
    for name in sorted(H.obps):
        start = max(t0, H.hsince)
        down = sum(max(0, min(b or now, now) - max(a, start)) for o, a, b in H.out if o == name)
        span = max(1, now - start)
        rows.append('%s %.1f%%' % (name.replace('OBP-', ''), 100 * (1 - down / span)))
    if rows:
        lines += ['', '<b>%s</b>' % W[6], ' · '.join(rows)]
    if txc + qc:
        lines += ['', '%s: %d%%' % (W[7], round(100 * qc / (txc + qc)))]
    telegram('\n'.join(lines))
    log('weekly summary sent for', week)


def health(name, nid, up, now):
    st = H.st.get(name)
    if st is None:                       # first time we see this OBP: no alert
        H.st[name] = [up, int(now)]
        if not up:
            H.out.append([name, int(now), 0])
        return
    if up == st[0]:
        pending.pop(name, None)
        return
    t0 = pending.setdefault(name, now)
    if now - t0 < HEALTH_DELAY:
        return
    pending.pop(name, None)
    label = '%s (%s)' % (name, nid)
    if not up:
        H.out.append([name, int(t0), 0])
        telegram('\U0001F534 <b>%s</b> · %s %s %s' % (SERVER_NAME, label, MSG[0], hhmm(t0)))
        log('OBP down:', label)
    else:
        down_for = t0 - st[1]
        for o in reversed(H.out):
            if o[0] == name and not o[2]:
                o[2] = int(t0)
                break
        telegram('\U0001F7E2 <b>%s</b> · %s %s %s' % (SERVER_NAME, label, MSG[1], dur(down_for)))
        log('OBP up:', label, 'after', dur(down_for))
    H.st[name] = [up, int(t0)]


FIELDS_LOGGED = []
CH_LAST = [0.0]


def on_state(ob, now):
    for name, info in ob.items():
        info = info or {}
        H.obps[name] = {'nid': info.get('NETWORK_ID'), 'up': bool(info.get('CONNECTED'))}
        ip = obp_address(info) or partner_ip(name, info.get('NETWORK_ID'))
        if ip:
            IPS[name] = ip
        elif name not in IPS and not FIELDS_LOGGED:
            FIELDS_LOGGED.append(1)
            log('no partner address for', name, '- run obpmap-partners as root (see README, Link quality)')
        health(name, info.get('NETWORK_ID'), bool(info.get('CONNECTED')), now)
        for sid, s in (info.get('STREAMS') or {}).items():
            d = 'RX' if s and s[0] == 'RX' else 'TX'
            if sid not in live:
                try:
                    new_call(s[2] if len(s) > 2 else '?', s[1] if len(s) > 1 else '?', now)
                    watch(s[2] if len(s) > 2 else '?', s[1] if len(s) > 1 else '?', now, sid)
                    wake(s[2] if len(s) > 2 else '?', s[1] if len(s) > 1 else '?', now)
                except Exception as e:
                    log('alert error:', e)
            st = live.setdefault(sid, {'first': now, 'last': now, 'seen': {},
                                       'meta': (s[1] if len(s) > 1 else '?', s[2] if len(s) > 2 else '?',
                                                s[4] if len(s) > 4 else 0)})
            k = (name, d)
            if k not in st['seen']:
                st['seen'][k] = [now, now, 0.0]        # first seen, last seen, visible time
                if d == 'RX':                      # RX counts at once
                    H.add(st['first'], name, 0, 1)
            else:
                lg = st['seen'][k]
                if now - lg[1] < CONT:
                    lg[2] += now - lg[1]
                lg[1] = now
            # a TX forward counts only once it has been VISIBLE for MIN_TX. After a BCSQ the server
            # clears the TX chip, and it may blink again later in the call: that must not count.
            if d == 'TX' and k not in st.setdefault('txok', set()) and st['seen'][k][2] >= MIN_TX:
                st['txok'].add(k)
                H.add(st['first'], name, 1, 1)
            st['last'] = now
    for sid in [x for x, st in live.items() if now - st['last'] > STALE]:
        finish(live.pop(sid))
    if now - CH_LAST[0] > 60:
        CH_LAST[0] = now
        CH.seen(set(ob), now)


def finish(st):
    srcs = [o for (o, d) in st['seen'] if d == 'RX']
    src = srcs[0] if srcs else 'LOCAL'
    longest = max([lg[1] - lg[0] for lg in st['seen'].values()] + [1.0])
    call, tg, dmrid = st.get('meta', ('?', '?', 0))
    S.add(st['first'], call, tg, dmrid, src.replace('OBP-', ''), longest)
    for o in srcs[1:]:                                   # same call arrived again over another OBP: a duplicate
        H.add(st['first'], o, 5, 1)
    journey(st['first'], tg, src, [o for (o, d) in st.get('txok', ())])
    RH.add(st['first'], tg)
    MO.add(st['first'], call, tg, longest)
    NY.add(st['first'], call, dmrid, tg)
    HE.add(st['first'], call, tg, src, [o for (o, d) in st.get('txok', ())], longest)
    QS.add(st['first'], call, tg, dmrid, longest)
    OR.add(st['first'], src, tg, dmrid)
    NC.add(st['first'], call, tg, dmrid, src)
    for (o, d), (a, b, vis) in st['seen'].items():
        if d == 'TX' and (o, d) not in st.get('txok', ()):   # quenched by BCSQ: not real traffic, kept apart
            H.add(st['first'], o, 4, 1)
            H.flow(st['first'], src + '>' + o, 0, quenched=True)
            continue
        dur = max(b - a, 1.0)
        S.obp_call(st['first'], o, d, call, tg, dmrid, dur)
        H.add(st['first'], o, 2 if d == 'RX' else 3, dur)
        if d == 'TX':
            H.flow(st['first'], src + '>' + o, dur)


# ---------------- minimal websocket client ----------------
def ws_send(sock, op, data):
    mask = os.urandom(4)
    n = len(data)
    head = bytes([0x80 | op])
    if n < 126:
        head += bytes([0x80 | n])
    elif n < 65536:
        head += bytes([0x80 | 126]) + struct.pack('>H', n)
    else:
        head += bytes([0x80 | 127]) + struct.pack('>Q', n)
    sock.sendall(head + mask + bytes(c ^ mask[i % 4] for i, c in enumerate(data)))


class Reader:
    def __init__(self, sock, buf):
        self.sock, self.buf = sock, buf

    def need(self, n):
        while len(self.buf) < n:
            c = self.sock.recv(65536)
            if not c:
                raise IOError('connection closed')
            self.buf += c
        r, self.buf = self.buf[:n], self.buf[n:]
        return r

    def frame(self):
        h = self.need(2)
        fin, op, n = h[0] & 0x80, h[0] & 0x0F, h[1] & 0x7F
        masked = h[1] & 0x80
        if n == 126:
            n = struct.unpack('>H', self.need(2))[0]
        elif n == 127:
            n = struct.unpack('>Q', self.need(8))[0]
        mk = self.need(4) if masked else None
        d = self.need(n)
        if mk:
            d = bytes(c ^ mk[i % 4] for i, c in enumerate(d))
        return fin, op, d


def run_ws():
    sock = socket.create_connection((WS_HOST, WS_PORT), 10)
    sock.settimeout(60)
    key = base64.b64encode(os.urandom(16)).decode()
    sock.sendall((f"GET /ws HTTP/1.1\r\nHost: {WS_HOST}:{WS_PORT}\r\nUpgrade: websocket\r\n"
                  f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                  f"Sec-WebSocket-Version: 13\r\n\r\n").encode())
    buf = b''
    while b'\r\n\r\n' not in buf:
        c = sock.recv(4096)
        if not c:
            raise IOError('closed during handshake')
        buf += c
    head, buf = buf.split(b'\r\n\r\n', 1)
    if b' 101 ' not in head.split(b'\r\n')[0]:
        raise IOError('handshake refused: %r' % head[:80])
    ws_send(sock, 1, b'conf,opb,main')
    log('connected to ADN Monitor websocket')
    rd, msg, last_save, last_stats = Reader(sock, buf), b'', 0.0, 0.0
    while True:
        fin, op, data = rd.frame()
        now = time.time()
        if op == 9:                      # ping -> pong
            ws_send(sock, 10, data)
        elif op == 8:
            raise IOError('server closed the websocket')
        elif op in (0, 1, 2):
            msg += data
            if fin:
                t, msg = msg, b''
                if t[:1] == b'i':
                    try:
                        j = json.loads(t[1:])
                        S.names(j.get('lastheard'))
                        local_calls(j.get('ctable') or {}, now)
                    except Exception:
                        pass
                elif t[:1] == b'o':
                    try:
                        ob = json.loads(t[1:])['ctable']['OPENBRIDGES']
                        on_state(ob, now)
                    except Exception as e:
                        log('parse error:', e)
        if now - last_save >= STEP:
            H.save()
            last_save = now
        if now - last_stats >= 60:
            S.save()
            last_stats = now
            weekly(now)
            try:
                RH.save()
                MO.save()
                HE.save(now)
                NY.save()
                QS.tick(now)
                QS.save(now)
                OR.save(now)
                NC.save(now)
                CH.update(now)
                insights(now)
                smart(now)
                monthly_report(now)
            except Exception as e:
                log('insights error:', e)


def stop(*_):
    try:
        H.save()
        S.save()
        RH.save()
        MO.save()
        HE.save(time.time())
        QS.save(time.time())
        OR.save(time.time())
        NC.save(time.time())
        log('history saved, exiting')
    finally:
        sys.exit(0)


if __name__ == '__main__':
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    H.save()
    threading.Thread(target=Q.run, daemon=True).start()
    while True:
        try:
            run_ws()
        except SystemExit:
            raise
        except Exception as e:
            log('websocket error:', e, '- retrying in 5 s')
        time.sleep(5)
