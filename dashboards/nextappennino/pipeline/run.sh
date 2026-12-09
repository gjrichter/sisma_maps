#!/bin/bash
# Monthly refresh of the NextAppennino data, maps and dashboard.
#   ./run.sh            dry run: show what the new ANAC files would change, rebuild nothing
#   ./run.sh --apply    apply the ANAC refresh, rebuild dataset + maps + dashboard (nothing is committed)
set -euo pipefail
cd "$(dirname "$0")"
MAPS=../../../maps/sisma-2016-ricostruzione/servizi-isocrone/nextappennino
TOPO=topo/comuni.topojson   # ISTAT municipalities 500 m, gjrichter/geo @ 0153a0e
if [ "${1:-}" != "--apply" ]; then node scripts/refresh_anac.mjs; echo; echo "Dry run only. ./run.sh --apply to rebuild."; exit 0; fi
node scripts/refresh_anac.mjs --apply
mkdir -p topo
[ -s "$TOPO" ] || curl -fsSL -o "$TOPO" https://raw.githubusercontent.com/gjrichter/geo/0153a0e14da5dae877b8c94d6deb11f210d4660a/italy/boundaries/italy_istat_municipalities_4326_500m.topojson
python3 -I scripts/build_dataset.py
python3 -I scripts/make_list.py cratere
python3 -I scripts/make_map_gl.py "$TOPO"
python3 -I scripts/make_map_cratere.py "$TOPO"
python3 -I scripts/make_map_cratere.py "$TOPO" --sidebar
cp nextappennino_mappa_cratere.html nextappennino_mappa_sidebar.html "$MAPS"/
sed 's#ixmaps-gl@0.2.60/#ixmaps-gl@0/#' nextappennino_mappa_gl.html > "$MAPS"/nextappennino_mappa_gl.html
(cd .. && python3 -I build.py)
echo "Done. Review with git diff, then commit."
