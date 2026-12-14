import csv, sys, zipfile, io
lst, zf, out = sys.argv[1:4]
want = {r['cup'] for r in csv.DictReader(open(lst))}
keep = ['CUP','DESCRIZIONE_SINTETICA_CUP','ANNO_DECISIONE','STATO_PROGETTO','COSTO_PROGETTO','FINANZIAMENTO_PROGETTO','CODICE_REGIONE','REGIONE','SIGLA_PROVINCIA','CODICE_COMUNE','COMUNE','SOGGETTO_TITOLARE','NATURA_INTERVENTO','SETTORE_INTERVENTO','DATA_CHIUSURA_REVOCA','COPERTURA_FINANZIARIA']
csv.field_size_limit(10**8)
w = csv.DictWriter(open(out,'w',newline=''), fieldnames=keep, extrasaction='ignore'); w.writeheader()
n = 0
with zipfile.ZipFile(zf) as z:
    for name in z.namelist():
        with z.open(name) as fh:
            for r in csv.DictReader(io.TextIOWrapper(fh, encoding='utf-8', errors='replace'), delimiter=';'):
                if r['CUP'] in want: w.writerow(r); n += 1
print('rows', n)
