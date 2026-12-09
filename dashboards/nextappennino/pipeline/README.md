# Aggiornamento dei dati ANAC (stato di avanzamento delle opere)

`scripts/refresh_anac.mjs` ricostruisce `data_anac_status.csv` (stato per CUP di Misura A: lavori in corso / ultimati / collaudati)
dai file mensili ANAC BDNCP (`stati-avanzamento`, `fine-contratto`, `collaudo`, più `cup` per CUP→CIG).

Il firewall ANAC rifiuta i client HTTP semplici (curl, runner GitHub Actions): i file vengono letti in un vero Chromium
(Playwright) sull'origine del dataset; decompressione e filtro per CUP avvengono nella pagina, escono solo le righe filtrate.
Per questo l'aggiornamento si lancia **in locale**, non da GitHub Actions.

```bash
cd dashboards/nextappennino/pipeline
node scripts/refresh_anac.mjs            # prova: scrive data_anac_status.refreshed.csv e mostra le differenze
node scripts/refresh_anac.mjs --apply    # applica (backup .bak); rifiuta se ci sono regressioni
node scripts/refresh_anac.mjs --upto 202611   # ignora i file mensili dopo quel mese
```

Richiede Node e Playwright (`PLAYWRIGHT_PATH` = cartella del modulo, di default `~/.claude/skills/playwright/node_modules/playwright`).

Tutto in un comando: `./run.sh` (prova) e `./run.sh --apply` (applica l'aggiornamento ANAC e rigenera dataset, mappe gl/cratere/sidebar
e cruscotto; non fa commit). Serve anche Python 3. Anche la mappa e l'elenco CRISMAT sono aggiornati, ma le copie pubblicate sono porting a mano (motore gl): per questo vi si applica solo la differenza rispetto all'ultima pagina generata (`baseline/`), invece di sovrascriverle.
Gli elenchi CUP (`data_cup_list_v2.csv`, `data_correzioni_misura_A.csv`) e gli estratti OpenCUP (`data_opencup/`) cambiano solo con nuove ordinanze: aggiornarli a mano.

Regola di stato: collaudato (4) > lavori ultimati (3, fine contratto su un CIG con SAL) > lavori in corso (2, SAL) > solo affidamenti (1).
Solo gli stati ≥ 2 sono scritti; un CUP assente vale 1 (o 0 se elencato in `NO_CIG` di `build_dataset.py`).
Input: `data_cup_list_v2.csv` (elenco CUP), `data_correzioni_misura_A.csv` (CUP sostituiti).
