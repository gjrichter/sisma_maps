import re, csv, sys, os
base = sys.argv[1]; out = sys.argv[2]
CUP = re.compile(r'\b([A-Z][0-9]{2}[A-Z][0-9]{11})\b')
EUR = re.compile(r'\b\d{1,3}(?:\.\d{3})*,\d{2}\b')
def num(s): return float(s.replace('.','').replace(',','.'))
rows = []
A = {'A3.1':'ordA/A3.1-All-corretto-ord-7-rigenerazione-paesi-citta-e-borghi-sicuri.txt',
     'A4.5':'ordA/Allegato-ord.-6-A4.5-strade-comunali.txt',
     'A2.1':'ordA/A2.1-All-ord-rifunzionalizzazione-edifici-pubblici.txt',
     'A3.3':'ordA/A3.3-All-ord-SAE.txt',
     'A3.2':'ordA/A3.2-All-ord-beni-culturali-CUP-e-CIG.txt'}
for linea, f in A.items():
    for ln in open(os.path.join(base,f), encoding='utf-8', errors='ignore'):
        m = CUP.search(ln)
        if not m: continue
        e = EUR.findall(ln)
        rows.append(dict(cup=m.group(1), macro='A', linea=linea, importo_pnc=num(e[0]) if e else '', fonte=os.path.basename(f)))
B = {'B1.1':'Decreto-n.-6-PNC-del-24.01.2024_CUP_MMB_B1.1_signed.txt',
     'B1.2/B3.3':'Decreto-PNC-n.-8-del-24.01.2024_CUP_MMB_B1.2-B3.3_signed.txt',
     'B1.3a':'Decreto-n.-72-PNC-del-23.12.2025-B1.3a_signed.txt',
     'B1.3b':'Decreto-n.-50-PNC-del-5.08.2025-B1.3b_signed.txt',
     'B1.3c':'Decreto-PNC-n.-47-del-24.07.2025-B1.3c-CUP_signed.txt',
     'B2.1':'Decreto-PNC-n.-32-del-26.08.2026-B2.1-CUP_signed.txt',
     'B2.2':'Decreto-PNC-n.-5-del-17.01.2024-B2.2-CUP-e-anticipazione_signed_signed.txt',
     'B2.3':'Decreto-PNC-n.-33-del-26.08.2026-B2.3-CUP_signed.txt',
     'B3.2':'Decreto-n.-9-PNC-del-25.01.2024-CUP_MMB_B3.2_signed.txt'}
for linea, f in B.items():
    lines = open(os.path.join(base,'decB',f), encoding='utf-8', errors='ignore').read().splitlines()
    start = next(i for i,l in enumerate(lines) if re.match(r'^\s*Allegato\b', l))
    for ln in lines[start:]:
        m = CUP.search(ln)
        if not m: continue
        if linea == 'B2.2':
            e = EUR.findall(ln[:m.start()]); imp = num(e[0]) if e else ''
        else:
            e = EUR.findall(ln[m.end():]); imp = num(e[1]) if len(e) >= 2 else ''
        l2 = linea
        if linea == 'B1.2/B3.3':
            t = ln.split()
            l2 = 'B1.2' if t[1:3] == ['1','2'] else ('B3.3' if t[1:3] == ['3','3'] else linea)
        rows.append(dict(cup=m.group(1), macro='B', linea=l2, importo_pnc=imp, fonte=f))
seen = {}
for r in rows: seen.setdefault(r['cup'], r)
with open(out,'w',newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=['cup','macro','linea','importo_pnc','fonte']); w.writeheader(); w.writerows(seen.values())
from collections import Counter
c = Counter((r['linea']) for r in seen.values()); s = Counter()
for r in seen.values(): s[r['linea']] += r['importo_pnc'] or 0
for k in sorted(c): print(f"{k:8} n={c[k]:5}  PNC={s[k]/1e6:8.1f} M  missing_amt={sum(1 for r in seen.values() if r['linea']==k and r['importo_pnc']=='')}")
print('rows',len(rows),'unique',len(seen))
