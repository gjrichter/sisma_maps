# sisma_maps

ixMaps maps about the 2016–2017 Central Italy earthquake (sisma 2016) and the reconstruction of the crater area, collected from the local dev tree and the local repositories.

- `index.html` — front page: a curated selection of the most interesting maps and dashboards (generated from `selezione.json` by `python3 -I build_selezione.py`; to add a map, append an entry to the JSON and rebuild)
- `index_all.html` — the full gallery of every map, with screenshots (open through a local server: `python3 -m http.server`, then http://localhost:8000/)
- `maps/<source>/…` — maps with the folder layout of their source tree, so relative `data/` and `js/` paths still work. Sources: `dev-gl` (~/Sites/ixmaps/dev/gl), `ixmaps-gl`, `sisma-2016-ricostruzione`, `work`.
- `screenshots/` — 1280×800 headless Chromium shots.
- `manifest.json` — per map: source path, engine (`gl`/`flat`), page title.

Maps using ixmaps-gl load the engine from `https://cdn.jsdelivr.net/npm/ixmaps-gl@0/ixmaps-gl.js`; flat maps keep their ixmaps-flat CDN script.
