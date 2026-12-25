#!/usr/bin/env python3
"""Maakt uit de controlebestanden een voorstel (tools/cache/voorstel.json) en een leesbare lijst. Past niets aan."""
import json, csv, re, html, collections, sys, os, unicodedata
sys.argv = sys.argv[:1]
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); C = R + '/tools/cache/'
K = json.load(open(R + '/kaarten.json')); m = json.load(open(C + 'controle-mb.json'))
art = json.load(open(C + 'controle-art.json')); wd = json.load(open(C + 'controle-wd.json'))
npo = {int(r[0]): int(r[3]) for r in csv.reader(open(C + 'TOP2000-2025.csv', encoding='utf8', errors='replace'))
       if len(r) > 3 and r[0].isdigit() and r[3].isdigit()}
src = open(R + '/tools/controle.py').read()
exec(src[src.index('def clean(t):'):src.index('def esc(s):')])
SEP = r',| feat\.? | ft\.? | & | and | \+ | x '

zeker, twijfel = [], []
for c in K:
    r = m.get(c['id'], {}); y = c['y']
    bron = {'MusicBrainz': r.get('y'), 'Top 2000': npo.get(c.get('t2k')), 'Wikidata': wd.get(c.get('sp'), {}).get('y')}
    vroeger = {k: v for k, v in bron.items() if v and v < y}
    if not vroeger: continue
    laagste = min(vroeger.values())
    eens = [k for k, v in bron.items() if v and abs(v - laagste) <= 1]
    rij = {'id': c['id'], 'a': c['a'], 't': c['t'], 'oud': y, 'nieuw': laagste, 'bron': ', '.join(eens)}
    if len(eens) >= 2 and y - laagste >= 2: zeker.append(rij)
    elif y - laagste >= 3: twijfel.append(rij)

# solo/groep: per artiest één antwoord
per = collections.defaultdict(list)
for c in K: per[c['a']].append(c)
gs = []
for a, cards in per.items():
    soorten = collections.Counter()
    for c in cards:
        r = m.get(c['id'], {})
        if r.get('aid') and n(r.get('an') or '') == n(a):
            t = art.get(r['aid'])
            if t in ('Person', 'Group', 'Choir'): soorten['solo' if t == 'Person' else 'groep'] += 1
    samen = bool(re.search(SEP, a))
    oud = {c.get('g') for c in cards}
    if soorten: nieuw = soorten.most_common(1)[0][0]; why = 'MusicBrainz'
    elif samen: nieuw = None; why = 'samenwerking'
    elif len(oud - {None}) > 1: nieuw = None; why = 'tegenstrijdig, geen bron'
    else: continue
    ch = [c for c in cards if c.get('g') != nieuw]
    if ch: gs.append({'a': a, 'oud': '/'.join(sorted(str(x or 'leeg') for x in {c.get('g') for c in ch})),
                      'nieuw': nieuw, 'bron': why, 'ids': [c['id'] for c in ch]})
# advies bij groep B: uit algemene kennis beoordeeld, niet uit een bron
ADVIES = {'c01403': 1978, 'c01612': 1978, 't2k-2025-0105': 1969, 'c00732': 1965, 'c02084': 1958,
          'c01416': 1977, 'c00365': 1969, 'c00354': 1983, 'c02295': 1994}
ONZEKER = {'c00422', 'c01662', 'nlp-120', 'pal-023'}
for x in twijfel:
    x['advies'] = ('wordt ' + str(ADVIES[x['id']])) if x['id'] in ADVIES else 'weet ik niet' if x['id'] in ONZEKER else 'laten staan'
json.dump({'zeker': zeker, 'twijfel': twijfel, 'gs': gs}, open(C + 'voorstel.json', 'w'))

omg = [g for g in gs if g['oud'] in ('solo', 'groep') and g['nieuw'] in ('solo', 'groep')]
uit = [g for g in gs if g['nieuw'] is None]
aan = [g for g in gs if g['nieuw'] and g not in omg]
def tabel(titel, uitleg, kop, rijen):
    h = f'<h2>{titel} <small>{len(rijen)}</small></h2><p>{uitleg}</p><table><tr>' + ''.join(f'<th>{k}</th>' for k in kop) + '</tr>'
    for rij in rijen: h += '<tr>' + ''.join(f'<td>{html.escape(str(v))}</td>' for v in rij) + '</tr>'
    return h + '</table>'
def jaar(lst): return [(i, x['a'], x['t'], x['oud'], x['nieuw'], x['bron']) for i, x in enumerate(sorted(lst, key=lambda x: x['nieuw'] - x['oud']), 1)]
doc = ('<!doctype html><meta charset="utf-8"><title>Controle De Platenkast</title><style>body{font:16px/1.45 -apple-system,sans-serif;max-width:900px;margin:24px auto;padding:0 16px;color:#17143a}'
 'h2{margin:32px 0 4px}small{background:#ffd23f;border-radius:20px;padding:2px 10px;font-size:14px}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ddd;padding:5px 8px;text-align:left}th{background:#f2f1fa}</style>'
 '<h1>Voorstel wijzigingen</h1><p>Er is nog niets aangepast.</p>'
 + (tabel('A. Jaartal: twee bronnen eens', 'Voorstel: aanpassen.', ['#', 'Artiest', 'Titel', 'Nu', 'Wordt', 'Bronnen'], jaar(zeker)) if zeker else '')
 + tabel('B. Jaartallen', 'MusicBrainz noemt minstens drie jaar eerder, geen tweede bron bevestigt het. Het advies komt uit mijn eigen kennis.', ['#', 'Artiest', 'Titel', 'Nu', 'MusicBrainz', 'Mijn advies'],
         [(i, x['a'], x['t'], x['oud'], x['nieuw'], x['advies']) for i, x in enumerate(sorted(twijfel, key=lambda x: (not x['advies'].startswith('wordt'), x['advies'], x['nieuw'] - x['oud'])), 1)])
 + tabel('C. Solo en groep omgedraaid', 'Per artiest, geldt voor al hun nummers.', ['Artiest', 'Nu', 'Wordt', 'Nummers'], [(g['a'], g['oud'], g['nieuw'], len(g['ids'])) for g in sorted(omg, key=lambda g: g['a'])])
 + tabel('D. Vraag solo/groep vervalt', 'Samenwerkingen en onduidelijke gevallen.', ['Artiest', 'Nu', 'Waarom', 'Nummers'], [(g['a'], g['oud'], g['bron'], len(g['ids'])) for g in sorted(uit, key=lambda g: g['a'])])
 + tabel('E. Solo/groep was leeg en wordt ingevuld', 'Uit MusicBrainz.', ['Artiest', 'Wordt', 'Nummers'], [(g['a'], g['nieuw'], len(g['ids'])) for g in sorted(aan, key=lambda g: g['a'])]))
open(C + 'voorstel.html', 'w').write(doc)
print('A', len(zeker), 'B', len(twijfel), 'C', len(omg), sum(len(g['ids']) for g in omg), 'D', len(uit), sum(len(g['ids']) for g in uit), 'E', len(aan), sum(len(g['ids']) for g in aan))
for x in sorted(zeker, key=lambda x: x['nieuw'] - x['oud'])[:10] + sorted(twijfel, key=lambda x: x['nieuw'] - x['oud'])[:15]: print(x['a'], '|', x['t'], x['oud'], x['nieuw'], x['bron'])
for g in omg[:40]: print('C', g['a'], g['oud'], '->', g['nieuw'])
for g in uit[:15]: print('D', g['a'], g['oud'], g['bron'])
