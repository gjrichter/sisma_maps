#!/bin/bash
# Monthly refresh of the NextAppennino data, maps and dashboard.
#   ./run.sh            dry run: show what the new ANAC files would change, rebuild nothing
#   ./run.sh --apply    apply the ANAC refresh, rebuild dataset + maps (incl. CRISMAT) + dashboard (nothing is committed)
#   ./run.sh --rebuild  rebuild only, from the data_anac_status.csv already in place (GitHub Action nextappennino-data.yml:
#                       ANAC blocks GitHub's runners, so the Mac reads ANAC and pushes the CSV, see mac_refresh.sh)
# The gl map and the dashboard keep their data in ../data/ (nextappennino_mappa_data.js, nextappennino_dashboard_data.js):
# a refresh rewrites those files; the pages change only when their code does.
set -euo pipefail
cd "$(dirname "$0")"
MAPS=../../../maps/sisma-2016-ricostruzione/servizi-isocrone/nextappennino
TOPO=topo/comuni.topojson   # ISTAT municipalities 500 m, gjrichter/geo @ 0153a0e
case "${1:-}" in
  --apply)   node scripts/refresh_anac.mjs --apply ;;
  --rebuild) echo "Rebuild from the current data_anac_status.csv" ;;
  *)         node scripts/refresh_anac.mjs; echo; echo "Dry run only. ./run.sh --apply to rebuild."; exit 0 ;;
esac
mkdir -p topo
[ -s "$TOPO" ] || curl -fsSL -o "$TOPO" https://raw.githubusercontent.com/gjrichter/geo/0153a0e14da5dae877b8c94d6deb11f210d4660a/italy/boundaries/italy_istat_municipalities_4326_500m.topojson
python3 -I scripts/build_dataset.py
python3 -I scripts/make_list.py cratere
python3 -I scripts/make_map_gl.py "$TOPO"
python3 -I scripts/make_map_cratere.py "$TOPO"
python3 -I scripts/make_map_cratere.py "$TOPO" --sidebar
cp nextappennino_mappa_cratere.html nextappennino_mappa_sidebar.html "$MAPS"/
# published copy: engine on the @0 range, data file read from the dashboard's data/ folder
sed -e 's#ixmaps-gl@0.2.60/#ixmaps-gl@0/#' -e 's#src="../data/#src="../../../../dashboards/nextappennino/data/#' \
  nextappennino_mappa_gl.html > "$MAPS"/nextappennino_mappa_gl.html
# CRISMAT map + list: the published copies are hand-edited ports (gl engine, own view/opacity), so the freshly generated
# page is not copied over: only its difference from the previous generated page (baseline/) is patched into them.
CR=../../../maps/ixmaps-gl/ports/borghi_e_territori_in_rete/nextappennino
python3 -I scripts/make_map.py --prov AP,FM,MC,PG,RI,TE --highlight 44001,44006,44064,109002,43007,43024,43049,54035,57001,57002,67046 \
  --highlight-label "11 comuni della Mappatura dei bisogni CRISMAT" --out nextappennino_mappa_crismat.html \
  --title "NextAppennino – province della Mappatura dei bisogni" --view 42.85,13.5,9
python3 -I scripts/make_list.py crismat
patch_from_baseline() {  # $1 baseline, $2 new generated, $3 published copy
  if cmp -s "$1" "$2"; then return; fi
  P=$(mktemp); diff -u "$1" "$2" > "$P" || true
  patch --no-backup-if-mismatch "$3" < "$P" || { echo "CRISMAT patch failed on $3: update it by hand"; exit 1; }
  cp "$2" "$1"
}
patch_from_baseline baseline/crismat_map_flat.html nextappennino_mappa_crismat.html "$CR/nextappennino_mappa_crismat.html"
patch_from_baseline baseline/crismat_list.html nextappennino_progetti_crismat.html "$CR/nextappennino_progetti_crismat.html"
cp nextappennino_progetti_crismat.csv "$CR/data/"
(cd .. && python3 -I build.py)
echo "Done. Review with git diff, then commit."
