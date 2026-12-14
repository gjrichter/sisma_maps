import csv, sys
from collections import defaultdict
lst, out, *oc = sys.argv[1:]
O = defaultdict(list)
for f in oc:
    for r in csv.DictReader(open(f)): O[r['CUP']].append(r)
f = ['cup','macro','linea','importo_pnc','fonte','istat','comune','prov','regione','n_comuni','titolo','titolare','costo','fin_pubblico','stato_cup','anno']
w = csv.DictWriter(open(out,'w',newline=''), fieldnames=f); w.writeheader()
for r in csv.DictReader(open(lst)):
    v = O.get(r['cup'])
    if v:
        x = v[0]; com = {y['CODICE_COMUNE'] for y in v}
        r.update(istat=x['CODICE_COMUNE'], comune=x['COMUNE'], prov=x['SIGLA_PROVINCIA'], regione=x['REGIONE'], n_comuni=len(com),
                 titolo=x['DESCRIZIONE_SINTETICA_CUP'][:200], titolare=x['SOGGETTO_TITOLARE'], costo=x['COSTO_PROGETTO'],
                 fin_pubblico=x['FINANZIAMENTO_PROGETTO'], stato_cup=x['STATO_PROGETTO'], anno=x['ANNO_DECISIONE'])
    w.writerow(r)
