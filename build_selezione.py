#!/usr/bin/env python3
"""selezione.json -> index.html (the curated gallery, front page; the full one is index_all.html). Run: python3 -I build_selezione.py
To add a map: append an item {href, img, title, desc, tags} to a section in selezione.json."""
import json, html, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(HERE, 'selezione.json'), encoding='utf-8'))
e = html.escape
missing = []
def card(it, big):
    for k in ('href', 'img'):
        if not it[k].startswith('http') and not os.path.exists(os.path.join(HERE, it[k])):
            missing.append(it[k])
    tgt = ' target="_blank" rel="noopener"' if it.get('external') else ''
    tags = ''.join('<span class="tag %s">%s</span>' % (e(t.lower()), e(t)) for t in it['tags'])
    return ('<article class="card%s"><a class="img" href="%s"%s><img loading="lazy" src="%s" alt=""></a>'
            '<div><h3><a href="%s"%s>%s</a></h3><p class="desc">%s</p><p class="meta">%s</p></div></article>'
            % (' big' if big else '', e(it['href']), tgt, e(it['img']), e(it['href']), tgt, e(it['title']), e(it['desc']), tags))
nav = ''.join('<a href="#%s">%s</a>' % (e(s['id']), e(s['title'])) for s in S['sections'])
secs = ''
for s in S['sections']:
    secs += '<section id="%s"><h2>%s<small>%d</small></h2><div class="grid%s">%s</div></section>\n' % (
        e(s['id']), e(s['title']), len(s['items']), ' big' if s.get('featured') else '',
        ''.join(card(i, s.get('featured')) for i in s['items']))
if missing:
    sys.exit('missing files: ' + ', '.join(missing))
page = '''<!DOCTYPE html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(t)s</title>
<style>
:root{--bg:#f6f5f2;--ink:#1d2430;--mut:#667085;--card:#fff;--line:#e3e0d8;--acc:#b4412e}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
header{padding:40px 32px 8px;max-width:1280px;margin:auto}h1{margin:0 0 8px;font-size:30px;letter-spacing:-.01em}header p{margin:0 0 6px;color:var(--mut);max-width:72ch}
header a.all{color:var(--acc);text-decoration:none;font-weight:600}header a.all:hover{text-decoration:underline}
nav{max-width:1280px;margin:16px auto 0;padding:0 32px;display:flex;flex-wrap:wrap;gap:8px}
nav a{padding:5px 12px;border:1px solid var(--line);border-radius:99px;color:var(--ink);text-decoration:none;font-size:13px;background:var(--card)}nav a:hover{border-color:var(--acc);color:var(--acc)}
section{max-width:1280px;margin:30px auto;padding:0 32px}h2{font-size:18px;margin:0 0 14px;padding-bottom:6px;border-bottom:2px solid var(--acc)}
h2 small{color:var(--mut);font-weight:400;font-size:13px;margin-left:8px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(290px,100%%),1fr));gap:18px}.grid.big{grid-template-columns:repeat(auto-fill,minmax(min(360px,100%%),1fr));gap:22px}@media(max-width:600px){header,section,nav,footer{padding-left:16px;padding-right:16px}}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:hidden;display:flex;flex-direction:column}
.card a.img{display:block;aspect-ratio:16/10;background:#ddd;overflow:hidden}.card img{width:100%%;height:100%%;object-fit:cover;object-position:top left;display:block;transition:transform .25s}.card:hover img{transform:scale(1.03)}
.card div{padding:11px 13px 13px}.card h3{margin:0 0 5px;font-size:15px;line-height:1.3}.card.big h3{font-size:16.5px}.card h3 a{color:var(--ink);text-decoration:none}.card h3 a:hover{color:var(--acc)}
.desc{margin:0 0 8px;font-size:13.5px;color:#3d4655}.meta{margin:0;font-size:12px;color:var(--mut)}
.tag{display:inline-block;font-size:11px;padding:1px 7px;border-radius:99px;margin-right:6px;background:#eee;color:#444}.tag.gl{background:#e3eefb;color:#1b4f8a}.tag.dashboard{background:#f9e3de;color:#8a2c1b}.tag.\\33 d{background:#e8f3e4;color:#2b6a1d}.tag.albo{background:#efe6f7;color:#5b2a86}
footer{max-width:1280px;margin:40px auto;padding:0 32px 40px;color:var(--mut);font-size:13px}
</style></head><body>
<header><h1>%(t)s</h1><p>%(i)s</p><p><a class="all" href="index_all.html">→ tutte le mappe</a></p></header>
<nav>%(nav)s</nav>
%(secs)s<footer>Le mappe <b>gl</b> usano il motore ixmaps-gl da CDN (jsDelivr); i cruscotti incorporano i propri dati. Apri la pagina da un server locale (<code>python3 -m http.server</code>) o da GitHub Pages.</footer>
</body></html>''' % {'t': e(S['title']), 'i': e(S['intro']), 'nav': nav, 'secs': secs}
open(os.path.join(HERE, 'index.html'), 'w', encoding='utf-8').write(page)
print('index.html', len(page) // 1024, 'kB,', sum(len(s['items']) for s in S['sections']), 'schede')
