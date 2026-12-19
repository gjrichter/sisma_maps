# Aggiornamento dei dati ANAC (stato di avanzamento delle opere)

`scripts/refresh_anac.mjs` ricostruisce `data_anac_status.csv` (stato per CUP di Misura A: lavori in corso / ultimati / collaudati)
dai file mensili ANAC BDNCP (`stati-avanzamento`, `fine-contratto`, `collaudo`, più `cup` per CUP→CIG).

Il firewall ANAC rifiuta i client HTTP semplici (curl, runner GitHub Actions): i file vengono letti in un vero Chromium
(Playwright) sull'origine del dataset; decompressione e filtro per CUP avvengono nella pagina, escono solo le righe filtrate.
Per questo l'aggiornamento si lancia **in locale**, non da GitHub Actions: il 14/12/2026 anche Chromium headless sul runner
GitHub ha ricevuto 403 da ANAC (`.github/workflows/anac-probe.yml`, job `probe-browser`), quindi il blocco è per indirizzo.

```bash
cd dashboards/nextappennino/pipeline
node scripts/refresh_anac.mjs            # prova: scrive data_anac_status.refreshed.csv e mostra le differenze
node scripts/refresh_anac.mjs --apply    # applica (backup .bak); rifiuta se ci sono regressioni
node scripts/refresh_anac.mjs --upto 202611   # ignora i file mensili dopo quel mese
```

Controllo di completezza: per ogni file letto il numero di righe deve coincidere con quello che ANAC dichiara nel suo
`*_csv_logCsv.csv`; se un file risulta incompleto (lettura interrotta) lo script si ferma senza scrivere nulla (codice 3)
e va rilanciato. Lo zip viene decompresso solo fino alla fine dei dati compressi indicata dal suo indice: prima della
correzione del 14/12/2026 i file mensili piccoli venivano letti solo in parte (128 KiB).

Richiede Node e Playwright (`PLAYWRIGHT_PATH` = cartella del modulo, di default `~/.claude/skills/playwright/node_modules/playwright`).

Tutto in un comando: `./run.sh` (prova) e `./run.sh --apply` (applica l'aggiornamento ANAC e rigenera dataset, mappe gl/cratere/sidebar
e cruscotto; non fa commit). Serve anche Python 3. Anche la mappa e l'elenco CRISMAT sono aggiornati, ma le copie pubblicate sono porting a mano (motore gl): per questo vi si applica solo la differenza rispetto all'ultima pagina generata (`baseline/`), invece di sovrascriverle.
Gli elenchi CUP (`data_cup_list_v2.csv`, `data_correzioni_misura_A.csv`) e gli estratti OpenCUP (`data_opencup/`) cambiano solo con nuove ordinanze: aggiornarli a mano.

**Dati separati dalle pagine** (dal 14/12/2026). Il cruscotto (`../index.html`) e la mappa gl
(`maps/sisma-2016-ricostruzione/servizi-isocrone/nextappennino/nextappennino_mappa_gl.html`) non contengono più i dati:
li leggono da due file in `../data/`, caricati con un normale `<script src>` (funziona anche aprendo le pagine da disco):

| File | Scritto da | Contenuto |
|---|---|---|
| `nextappennino_mappa_data.js` | `scripts/make_map_gl.py` | `var NA_MAP`: progetti per comune, confini, torte, contorno del cratere, legenda |
| `nextappennino_dashboard_data.js` | `../build.py` (legge il file sopra) | `var DATA`: comuni, progetti, righe, data dei dati |

Un aggiornamento cambia quindi solo questi due file; le pagine cambiano solo quando cambia il loro codice. `index.html` non
è più generato (non c'è più `template.html`): si modifica direttamente. Le mappe flat (cratere, sidebar) e quella CRISMAT
hanno ancora i dati dentro la pagina.

## Aggiornamento automatico mensile (Mac + GitHub Action)

ANAC blocca i runner di GitHub, quindi il lavoro è diviso in due:

1. **Mac** – `mac_refresh.sh`, lanciato da launchd il 3 di ogni mese alle 9 (`launchd/it.sisma-maps.nextappennino-anac.plist`;
   se il Mac dorme parte al risveglio). Legge i file ANAC in un worktree temporaneo di `origin/main` (il checkout normale
   non viene toccato), con un nuovo tentativo dopo 10 minuti se un file risulta incompleto. Se lo stato è cambiato,
   pubblica `data_anac_status.csv` su un branch `data/anac-AAAAMMGG` e apre una PR con il riepilogo; altrimenti non fa
   nulla. Le regressioni non bloccano: compaiono nel titolo e nel testo della PR. Log in
   `~/Library/Logs/nextappennino/anac-refresh.log`; in caso di errore arriva una notifica di macOS.
2. **GitHub** – `.github/workflows/nextappennino-data.yml` parte sul push del branch, esegue `./run.sh --rebuild`
   (dataset, mappe, cruscotto, CRISMAT), controlla i dati (183 comuni, opere e risorse plausibili) e fa il commit dei file
   ricostruiti sullo stesso branch, segnando il commit come controllato. Lanciato a mano su un altro branch ricostruisce
   e controlla soltanto.

L'unione della PR resta manuale. Comandi utili:

```bash
./mac_refresh.sh --dry-run                                        # legge ANAC e riporta, senza pubblicare nulla
launchctl kickstart gui/$(id -u)/it.sisma-maps.nextappennino-anac   # esegue subito il job mensile
launchctl bootout gui/$(id -u)/it.sisma-maps.nextappennino-anac     # disattiva il job
```

Installazione del job: vedi il commento in testa al file `.plist`. L'aggiornamento a mano con `./run.sh --apply` resta
possibile.

## Ricostruire gli elenchi CUP e gli estratti OpenCUP (solo con nuove ordinanze o decreti)

Gli script qui sotto servono solo quando escono nuovi atti; non fanno parte di `run.sh`. Lavorano sul testo dei PDF
(`pdftotext -layout`) scaricati da sisma2016.gov.it, che non sono nel repo: i nomi degli allegati sono scritti negli script.

- `scripts/parse_lists.py <cartella testi> <out.csv>` – elenchi CUP: Misura A dagli allegati delle ordinanze PNC 6, 7, 8, 9, 11/2021
  (sottocartella `ordA/`), Misura B dall'Allegato 1 dell'ultimo decreto "Dettaglio CUP" di ogni linea (sottocartella `decB/`;
  i nomi dei decreti vanno aggiornati in `B` quando esce un decreto più recente). Scrive `data_cup_list.csv`.
- `scripts/parse_master.py <testo all. ord. 15/2021> <out.csv>` – elenco della ricognizione CUP dell'ordinanza 15/2021 (`data_master_ord15.csv`).
- `scripts/consolidate_A.py <cartella>` – elenco Misura A consolidato: `data_cup_list.csv` + `data_master_ord15.csv` + `data_ord40.csv`
  + `data_correzioni_misura_A.csv` (correzioni da ord. 18/2022, 40-43/2022-23, decreti 36-37/2023, compilata a mano dagli atti). Scrive `data_cup_list_v2.csv`.
- `scripts/filter_opencup.py <elenco CUP csv> <OpendataCsvCentro|Sud.zip> <out.csv>` – estrae dai file bulk OpenCUP (Centro e Sud:
  l'Abruzzo è nel file Sud) le righe dei CUP dell'elenco; i risultati vanno in `data_opencup/`.
- `scripts/merge_opencup.py` – unione elenco + OpenCUP della prima versione; oggi la fa `build_dataset.py`, tenuto per riferimento.

Regola di stato: collaudato (4) > lavori ultimati (3, fine contratto su un CIG con SAL) > lavori in corso (2, SAL) > solo affidamenti (1).
Sono scritti tutti i CUP con almeno un CIG (stati 1-4); un CUP assente da `data_anac_status.csv` non ha CIG in ANAC e vale 0 (dal 19/12/2026; prima valeva 1, o 0 se elencato a mano in `NO_CIG`).
Input: `data_cup_list_v2.csv` (elenco CUP), `data_correzioni_misura_A.csv` (CUP sostituiti).
