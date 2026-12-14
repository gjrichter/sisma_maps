import re, csv, sys
src, out = sys.argv[1:3]
CUP = re.compile(r'\b([A-Z][0-9]{2}[A-Z][0-9]{11})\b')
EUR = re.compile(r'(\d{1,3}(?:\.\d{3})*,\d{2})\s*€')
REG = r'(Abruzzo|Lazio|Marche|Umbria)'
rows = []
lines = open(src, errors='ignore').read().splitlines()
for i, ln in enumerate(lines):
    cups = CUP.findall(ln)
    m = re.match(r'\s*(A\d\.\d)\s', ln)
    if not cups or not m: continue
    rg = re.search(REG + r'\s{2,}(.+?)\s{2,}(.+?)\s{2,}', ln)
    e = EUR.search(ln)
    rows.append(dict(cup=cups[0], linea=m.group(1), regione=rg.group(1) if rg else '', provincia=rg.group(2).strip() if rg else '',
                     comune=rg.group(3).strip() if rg else '', importo=e.group(1).replace('.','').replace(',','.') if e else '',
                     extra_cups='|'.join(cups[1:]), line=i))
w = csv.DictWriter(open(out,'w',newline=''), fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
from collections import Counter
print(len(rows), len({r['cup'] for r in rows}), Counter(r['linea'] for r in rows), 'noimp', sum(1 for r in rows if not r['importo']), 'nocom', sum(1 for r in rows if not r['comune']))
