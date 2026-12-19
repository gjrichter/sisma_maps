# Piano: separare dati e cruscotto, refresh dei dati con GitHub Actions

Stato al 14/12/2026: **passi 1 e 2 fatti**, **passo 3 fatto nella variante Mac + GitHub Action** (vedi sotto); passo 4 da fare.

## Situazione oggi

- `run.sh --apply` gira **in locale**: `refresh_anac.mjs` (Chromium/Playwright) → `build_dataset.py` → mappe → `build.py`.
- I dati sono **incorporati** nelle pagine: `build.py` legge `PROJ`, `COMUNI_GEO`, `CENTR` dall'HTML della mappa gl e li
  scrive dentro `index.html` (`var DATA = …`, ~540 kB). Anche le mappe hanno i dati dentro. Ogni aggiornamento riscrive
  quindi le pagine intere, e un cambio di grafica del cruscotto e un cambio di dati finiscono nello stesso file.
- Da un runner GitHub, ANAC risponde **403** (server `volt-adc`) a una richiesta semplice: provato il 09/12/2026 con
  `.github/workflows/anac-probe.yml` su tutti i file. Un vero browser dal runner non è ancora stato provato.

## Obiettivo

1. **Dati separati dalle pagine**: un'unica cartella di dati versionati, letti dalle pagine al caricamento. Un refresh
   cambia solo i dati; un cambio di grafica cambia solo le pagine.
2. **Refresh automatico** (mensile, ANAC pubblica i file il 1° del mese) che apre una PR con i dati nuovi, senza
   dover lanciare `run.sh` a mano.

## Passo 1 – Dati come file (nessun cambio visibile) — FATTO

Esito: fatto per il cruscotto e la mappa gl, con una differenza rispetto alla proposta qui sotto. I dati sono in
`dashboards/nextappennino/data/` come file **`.js`** (`var NA_MAP = {...}`, `var DATA = {...}`) caricati con `<script src>`,
non come `.json` con `fetch()`: così il codice di avvio delle pagine non va riscritto in forma asincrona e le pagine si
aprono ancora da disco. I file sono scritti da `make_map_gl.py` e `build.py`; `index.html` è ora la pagina vera
(`template.html` rimosso). Verificato: dati identici prima/dopo, codice delle pagine identico a parte il blocco dati,
cruscotto e mappa caricano senza errori. Restano con i dati dentro: mappe flat cratere/sidebar e CRISMAT.
Non fatto: l'esportazione "direttamente dai CSV" (i dati del cruscotto si ricavano ancora da quelli della mappa).

Proposta originale:

- Nuova cartella `dashboards/nextappennino/data/` (servita da GitHub Pages):
  - `progetti.json`: comuni, progetti, righe (oggi `DATA.comuni/items/rows`), più `generated` e `ref`;
  - `comuni.geojson` (o `.topojson`): poligoni dei 183 comuni con i totali; `centroidi.json`; `meta.json` con date e fonti.
- `build_dataset.py` + un nuovo `export_data.py` scrivono questi file **direttamente dai CSV** (`nextappennino_interventi.csv`,
  `cratere_comuni.csv`, topologia ISTAT), invece di ricavarli dall'HTML della mappa come fa oggi `build.py`.
- `template.html` diventa la pagina vera (`index.html`) e carica `data/*.json` con `fetch()`; stesso per la mappa gl e la
  sidebar (oggi `var PROJ/COMUNI_GEO/PIES` inline). Le pagine si aprono via http (Pages, server locale); da `file://`
  il `fetch` non funziona: se serve, `build.py` resta come opzione per una copia "tutto in uno".
- Verifica: cruscotto e mappe identici prima/dopo (stessi numeri, screenshot a confronto).

## Passo 2 – Prova: un vero browser dal runner raggiunge ANAC? — FATTO: NO

Esito (14/12/2026, run 49401545092, branch `probe/anac-browser`): Chromium headless sul runner `ubuntu-latest` riceve
**403** ("Error Page", server `volt-adc`) sia sulla pagina `/opendata` sia su tutti i file, come curl. Il blocco è per
indirizzo (reti cloud), non per tipo di client. Per il passo 3 vale quindi **3b**.

Proposta originale:

- Estendere `anac-probe.yml`: installare Playwright Chromium sul runner e aprire `https://dati.anticorruzione.it/opendata`,
  poi scaricare 1 KB di un file mensile **come fa `refresh_anac.mjs`** (stesso browser, nessuno spoofing di user agent o
  altri trucchi per aggirare il firewall).
- Esito probabile: ancora 403, se il blocco è per indirizzo (reti cloud). Il passo 3 dipende da questo esito.

## Passo 3 – Refresh automatico — FATTO (Mac + GitHub Action)

Scelta (14/12/2026): né runner GitHub (bloccato da ANAC) né runner self-hosted (il repo è pubblico: una PR da un fork
potrebbe eseguire codice sul Mac). Il Mac legge solo ANAC con un job launchd (`mac_refresh.sh`) e pubblica il CSV su un
branch con una PR; la GitHub Action `nextappennino-data.yml` ricostruisce e controlla il resto su quel branch. Dettagli
nel README della pipeline.

Proposta originale:

## Passo 3 – Refresh automatico

**3a. Se il runner GitHub passa:** workflow `nextappennino-refresh.yml`
- `schedule` (es. il 3 di ogni mese) + `workflow_dispatch`;
- `node scripts/refresh_anac.mjs --apply` (con il controllo righe: se un file è incompleto il job fallisce e non scrive nulla)
  → `build_dataset.py` → `export_data.py`;
- apre una **pull request** con i soli file di `data/` e il riepilogo del refresh (avanzati, regressioni, ultimo SAL) nel testo;
  il merge resta manuale (le regressioni vanno guardate da una persona, come oggi).

**3b. Se il runner resta bloccato (più probabile):** il dato ANAC si può prendere solo da una rete "normale".
- **Runner self-hosted sul Mac** (`runs-on: self-hosted`): stesso workflow di 3a, gira quando il Mac è acceso;
  GitHub tiene lo storico dei run e apre la PR. Va registrato il runner (una tantum) e tenuto aggiornato.
- **Oppure job locale pianificato** (`launchd`): `run.sh --apply` + `gh pr create` il 3 del mese.
- In entrambi i casi GitHub Actions può comunque fare la parte che non tocca ANAC: al merge della PR dati, ricostruire e
  controllare le pagine (numeri, link) e pubblicarle.
- Da escludere: proxy, VPN o servizi terzi per aggirare il blocco di ANAC.

## Passo 4 – Pulizia

- Spostare in `data/` anche gli intermedi che servono al refresh (`data_anac_status.csv`, elenchi CUP, OpenCUP) o lasciarli
  in `pipeline/`; togliere dal repo i `.bak` e `*.refreshed.csv` (nel `.gitignore`).
- Aggiornare `README.md` della pipeline e la sezione "Dati e metodo" del cruscotto (data dei dati da `meta.json`).

## Ordine e dipendenze

Passo 1 e passo 2 sono indipendenti e si possono fare insieme. Il passo 3 richiede il passo 1 (il workflow deve scrivere
solo `data/`) e l'esito del passo 2 (3a o 3b). Il passo 4 viene alla fine.

## Fonte da valutare – BDAP-MOP (17/12/2026)

Per il Fondo complementare (PNC) il monitoraggio ufficiale è BDAP-MOP della Ragioneria generale dello Stato
(art. 1, comma 7, DL 59/2021; ReGiS vale solo per gli interventi cofinanziati dal PNRR). Il catalogo open data BDAP
pubblica i dataset MOP per CUP (licenza CC BY, API OData): MOP_PRG (progetti, iter procedurale con date di inizio/fine
esecuzione), MOP_PGA (pagamenti), MOP_SAL, MOP_PDC (piano dei costi), MOP_GAR (gare), MOP_LOC, MOP_SOG.
Nessuna etichetta PNC: l'elenco dei CUP resta quello dei decreti. Potrebbe integrare o sostituire ANAC per lo stato
(pagamenti da SIOPE, fasi ufficiali) e forse è raggiungibile da GitHub.
Prova non ancora fatta: il 17/12/2026 tutto il catalogo era in "manutenzione straordinaria" (anche l'API OData).
Da fare quando torna: copertura degli 804 CUP della Misura A, campi di fase e pagamenti, confronto con lo stato ANAC.

## Fonte da valutare – RNA, Registro nazionale aiuti (19/12/2026)

Gli incentivi della Macro-misura B sono aiuti di Stato registrati in RNA. Il MIMIT pubblica ogni mese, in XML con
licenza CC BY 4.0, i file «Misure» (con il codice CAR) e «Aiuti» (concessioni con COR, beneficiario, data, importo,
forse il CUP): http://www.incentivitalia.gov.it/open-data/{misura,aiuti}/OpenData_{Misura,Aiuti}_AAAA_MM.xml.
Serve a verificare la lista B dei decreti (concessioni, importi, date), non l'avanzamento: RNA non registra i pagamenti.
Prova non ancora fatta: il 19/12/2026 incentivitalia.gov.it (e rna.gov.it) era in "manutenzione straordinaria".
Il task pianificato nextappennino-bdap-mop-check ricontrolla ogni giorno BDAP-MOP e RNA e scrive
BDAP_MOP_prova.md / RNA_prova.md quando ciascuna fonte torna online.

