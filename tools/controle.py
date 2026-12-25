#!/usr/bin/env python3
"""Jaartal en solo/groep van alle kaarten naast vrije bronnen leggen.

  python3 tools/controle.py            # hervat waar hij gebleven was
  python3 tools/controle.py --proef 8  # alleen een paar nummers

Verandert niets aan kaarten.json. Resultaten komen in tools/cache/:
  controle-mb.json   MusicBrainz per kaart (vroegste uitgave, artiest-id)
  controle-art.json  MusicBrainz per artiest (persoon of groep)
  controle-wd.json   Wikidata per kaart (via Spotify-id)
"""
import json, os, re, sys, time, unicodedata, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, 'tools', 'cache')
UA = 'PlatenkastSpel/0.3 (prive gebruik)'
K = json.load(open(os.path.join(ROOT, 'kaarten.json')))

def load(name):
    p = os.path.join(CACHE, name)
    return json.load(open(p)) if os.path.exists(p) else {}

def save(name, v):
    p = os.path.join(CACHE, name)
    json.dump(v, open(p + '.tmp', 'w')); os.replace(p + '.tmp', p)

def get(url):
    # MusicBrainz weigert bij drukte (503, retry-after 1): vlot opnieuw proberen
    for k in range(25):
        time.sleep(1.1 if k < 12 else 5)
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except Exception:
            pass
    return None  # niet bewaren: volgende keer opnieuw proberen

def clean(t):
    t = t.replace('`', "'").replace('’', "'")
    return re.sub(r'\s+-\s+.*$', '', re.sub(r'\(.*?\)|\[.*?\]', '', t)).strip()

def n(s):
    s = unicodedata.normalize('NFD', clean(str(s)).lower())
    s = ''.join(c for c in s if not unicodedata.combining(c)).replace('&', 'and')
    return re.sub(r'[^a-z0-9]', '', re.sub(r'^the ', '', s.strip()))

def esc(s):
    return s.replace('\\', ' ').replace('"', ' ')

def mb_card(c):
    main = re.split(r',| feat\.? | ft\.? | & ', c['a'])[0].strip()
    q = 'recording:"%s" AND artist:"%s"' % (esc(clean(c['t'])), esc(main))
    j = get('https://musicbrainz.org/ws/2/recording/?fmt=json&limit=100&query=' + urllib.parse.quote(q))
    if j is None: return None
    best, aid, name = None, None, None
    for r in j.get('recordings', []):
        cr = [x for x in r.get('artist-credit') or [] if isinstance(x, dict) and 'artist' in x]
        hit = next((x for x in cr if n(main) and n(main) in n(x.get('name', ''))), None)
        if not hit or n(r.get('title', '')) != n(c['t']): continue
        if not aid: aid, name = hit['artist']['id'], hit['artist']['name']
        d = r.get('first-release-date') or ''
        if d[:4].isdigit(): best = min(best or 9999, int(d[:4]))
    return {'y': best, 'aid': aid, 'an': name}

def mb_types(ids):
    q = ' OR '.join('arid:' + i for i in ids)
    j = get('https://musicbrainz.org/ws/2/artist/?fmt=json&limit=100&query=' + urllib.parse.quote(q))
    if j is None: return {}
    got = {a['id']: a.get('type') for a in j.get('artists', [])}
    return {i: got.get(i) for i in ids}

def wikidata(cards):
    ids = ' '.join('"%s"' % c['sp'] for c in cards)
    q = ('SELECT ?sp (MIN(YEAR(?d)) AS ?y) (SAMPLE(?k) AS ?kind) WHERE { VALUES ?sp {%s} ?s wdt:P2207 ?sp. '
         'OPTIONAL{?s wdt:P577 ?d} OPTIONAL{?s wdt:P175 ?p. ?p wdt:P31 ?k} } GROUP BY ?sp') % ids
    j = get('https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(q))
    if j is None: return {}
    out = {c['sp']: {} for c in cards}
    for b in j['results']['bindings']:
        out[b['sp']['value']] = {
            'y': int(b['y']['value']) if 'y' in b else None,
            'g': ('solo' if b['kind']['value'].endswith('/Q5') else 'groep') if 'kind' in b else None}
    return out

def main():
    cards = K
    if '--proef' in sys.argv:
        m = int(sys.argv[sys.argv.index('--proef') + 1])
        cards = [c for c in K if c['a'] == "Luv'"] + K[:m]
    wd = load('controle-wd.json')
    todo = [c for c in cards if c.get('sp') and c['sp'] not in wd]
    for i in range(0, len(todo), 150):
        wd.update(wikidata(todo[i:i + 150])); save('controle-wd.json', wd)
    print('wikidata klaar:', sum(1 for v in wd.values() if v), 'gevonden', flush=True)

    mb = load('controle-mb.json')
    todo = [c for c in cards if c['id'] not in mb]
    todo.sort(key=lambda c: 't2k' in c)  # buiten de Top 2000 eerst: daar zitten de meeste fouten
    for i, c in enumerate(todo, 1):
        r = mb_card(c)
        if r is not None: mb[c['id']] = r
        if i % 20 == 0 or i == len(todo):
            save('controle-mb.json', mb); print(f'musicbrainz {i}/{len(todo)}', flush=True)

    art = load('controle-art.json')
    ids = sorted({r['aid'] for r in mb.values() if r.get('aid')} - set(art))
    for i in range(0, len(ids), 40):
        art.update(mb_types(ids[i:i + 40])); save('controle-art.json', art)
    print('artiesten klaar:', len(art), '| kaarten:', len(mb), flush=True)

main()
