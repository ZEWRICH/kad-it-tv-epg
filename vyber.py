"""Sestaví custom.channels.xml pro stahovač iptv-org/epg: stanice KAD IT.tv (Živá TV) a pro každou jeden web s programem.

Richie 16. 12. 2026: „iptv-org má EPG skoro na všechno“. Měření tentýž den: z 326 stanic Živé TV mělo program 169,
iptv-org/epg umí dalších 63 (20 webů). Běží v GitHub Actions (workflow epg.yml), ne na L018.

Vstupy: guides.json (https://iptv-org.github.io/api/guides.json), kanaly.txt (tvg-id místního playlistu L018, jeden na řádek)
a seznamy iptv-org, které plugin ukazuje v Živé TV (languages/ces, languages/slk, countries/cz, countries/sk).
Výstup: <channel site=… site_id=… lang=… xmltv_id="<tvg-id přesně jako v playlistu>">název</channel>.
Použití: vyber.py <guides.json> <kanaly.txt> <výstup.channels.xml>
"""
import collections, json, re, sys, urllib.request
from xml.sax.saxutils import escape, quoteattr

LISTS = ('languages/ces', 'languages/slk', 'countries/cz', 'countries/sk')
# České weby dávají české názvy a popisy – mají přednost i před webem, který pokrývá víc stanic.
PREFER = ('m.tv.sms.cz', 'mujtvprogram.cz', 'webtv.sk')


def playlist_ids():
    ids = []
    for path in LISTS:
        try:
            text = urllib.request.urlopen('https://iptv-org.github.io/iptv/%s.m3u' % path, timeout=60).read().decode('utf-8', 'replace')
        except OSError as e:
            print('seznam %s: %s' % (path, e), file=sys.stderr)
            continue
        ids += re.findall(r'tvg-id="([^"]+)"', text)
    return ids


def main(guides_path, ids_path, out_path):
    ours = [x.strip() for x in open(ids_path, encoding='utf-8') if x.strip() and not x.startswith('#')] + playlist_ids()
    ours = list(dict.fromkeys(ours))  # pořadí, bez duplicit
    by = collections.defaultdict(list)
    for g in json.load(open(guides_path, encoding='utf-8')):
        if g.get('channel') and g.get('site') and g.get('site_id'):
            by[g['channel'].casefold()].append(g)
    # kolik našich stanic který web pokrývá – vybírá se web s nejširším pokrytím (méně webů = rychlejší a spolehlivější běh)
    reach = collections.Counter(g['site'] for tid in ours for g in {x['site']: x for x in by.get(tid.split('@')[0].casefold(), [])}.values())
    rows, sites = [], collections.Counter()
    for tid in ours:
        base, _, feed = tid.partition('@')
        cands = by.get(base.casefold(), [])
        if not cands:
            continue
        same_feed = [g for g in cands if (g.get('feed') or '').casefold() == feed.casefold()]
        pool = same_feed or cands
        g = min(pool, key=lambda g: (PREFER.index(g['site']) if g['site'] in PREFER else len(PREFER), -reach[g['site']], g['site']))
        rows.append('  <channel site=%s site_id=%s lang=%s xmltv_id=%s>%s</channel>' % (
            quoteattr(g['site']), quoteattr(g['site_id']), quoteattr(g.get('lang') or 'cs'), quoteattr(tid), escape(g.get('site_name') or base)))
        sites[g['site']] += 1
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<channels>\n' + '\n'.join(rows) + '\n</channels>\n')
    print('stanic celkem %d, s webem programu %d, webů %d' % (len(ours), len(rows), len(sites)))
    print(', '.join('%s %d' % kv for kv in sites.most_common()))


if __name__ == '__main__':
    main(*sys.argv[1:4])
