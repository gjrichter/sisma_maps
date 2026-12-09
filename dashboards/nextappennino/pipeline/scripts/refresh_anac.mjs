// Monthly refresh of the ANAC progress status (SAL / fine contratto / collaudo) for the Misura A CUPs.
//
//   node scripts/refresh_anac.mjs            -> writes data_anac_status.refreshed.csv and prints a diff vs the current one
//   node scripts/refresh_anac.mjs --apply    -> also replaces data_anac_status.csv (backup .bak) and empties data_anac_status_new.csv
//   node scripts/refresh_anac.mjs --upto 202611   -> ignore monthly files after that month (to reproduce an older state)
//
// Then:  python3 scripts/build_dataset.py . ; python3 scripts/make_map_gl.py <comuni.topojson> ; (dashboard) python3 -I build.py
//
// ANAC's firewall rejects plain HTTP clients (curl, GitHub runners), so the files are streamed inside a real Chromium
// (Playwright) on the dataset's own origin: unzip + filter by CUP/CIG in the page, only the filtered rows leave it.
// Rule (README): collaudato(4) > lavori ultimati(3, fine contratto on a CIG with SAL) > lavori in corso(2, SAL) > solo affidamenti(1).
// Only status >= 2 is written; CUPs absent from the file count as 1 (or 0 if listed in build_dataset.py NO_CIG).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const D = path.join(HERE, '..');
const require = createRequire(import.meta.url);
const PW = process.env.PLAYWRIGHT_PATH || path.join(process.env.HOME, '.claude/skills/playwright/node_modules/playwright');
const { chromium } = require(PW);

const args = process.argv.slice(2);
const apply = args.includes('--apply');
const upto = args.includes('--upto') ? args[args.indexOf('--upto') + 1] : null;

const csv = f => fs.readFileSync(path.join(D, f), 'utf8').trim().split('\n').map(l => l.split(','));
const rows = (f) => { const [h, ...r] = csv(f); return r.map(x => Object.fromEntries(h.map((k, i) => [k, x[i]]))); };

// CUPs to follow: all Misura A CUPs, plus the old CUPs they replace (tenders may hang on the old one).
const cups = new Set();
for (const r of rows('data_cup_list_v2.csv')) if (r.macro === 'A') cups.add(r.cup);
for (const r of rows('data_correzioni_misura_A.csv')) { if (r.old_cup) cups.add(r.old_cup); if (r.new_cup) cups.add(r.new_cup); }

// Monthly files: first of the month, from 2026-04 to the current month (Feb/Mar 2026 never existed on ANAC).
const now = new Date(); const months = [];
for (let y = 2026, m = 4; y < now.getFullYear() || (y === now.getFullYear() && m <= now.getMonth() + 1); m++) {
  if (m > 12) { m = 1; y++; if (y > now.getFullYear()) break; }
  const k = `${y}${String(m).padStart(2, '0')}`; if (!upto || k <= upto) months.push(k);
}

const browser = await chromium.launch();
const page = await (await browser.newContext()).newPage();
await page.goto('https://dati.anticorruzione.it/opendata', { waitUntil: 'domcontentloaded' }); // same origin for fetch()

const result = await page.evaluate(async ({ cups, months }) => {
  const CUPS = new Set(cups), log = [];
  async function zipGrep(url, test) {
    const res = await fetch(url); if (!res.ok) return { status: res.status };
    const reader = res.body.getReader();
    let head = new Uint8Array(0);
    while (head.length < 4096) { const { value, done } = await reader.read(); if (done) break; const n = new Uint8Array(head.length + value.length); n.set(head); n.set(value, head.length); head = n; }
    const dv = new DataView(head.buffer);
    if (dv.getUint32(0, true) !== 0x04034b50) return { err: 'not a zip' };
    const nl = dv.getUint16(26, true), el = dv.getUint16(28, true), start = 30 + nl + el;
    const ds = new DecompressionStream('deflate-raw'), w = ds.writable.getWriter();
    (async () => { try { await w.write(head.slice(start)); while (true) { const { value, done } = await reader.read(); if (done) break; await w.write(value); } await w.close(); } catch (e) { } })();
    const tr = ds.readable.pipeThrough(new TextDecoderStream()).getReader();
    let buf = '', header = null, kept = [], lines = 0, err = null;
    try { while (true) { const { value, done } = await tr.read(); if (done) break; buf += value; let i;
      while ((i = buf.indexOf('\n')) >= 0) { const l = buf.slice(0, i); buf = buf.slice(i + 1); lines++; if (header === null) { header = l; continue; } if (test(l)) kept.push(l); } } } catch (e) { err = String(e); }
    if (buf && test(buf)) kept.push(buf);
    return { header, lines, kept, err };
  }
  const sp = l => l.replace(/"/g, '').split(';');
  // 1. CUP -> CIG
  const rc = await zipGrep('/opendata/download/dataset/cup/filesystem/cup_csv.zip', l => CUPS.has(sp(l)[1]));
  if (rc.status || rc.err && !/Junk/.test(rc.err)) return { fatal: 'cup file: ' + JSON.stringify(rc).slice(0, 200) };
  const pairs = rc.kept.map(sp); const cigCup = {};
  for (const [cig, cup] of pairs) (cigCup[cig] = cigCup[cig] || []).push(cup);
  log.push(`cup file: ${rc.lines} lines, ${pairs.length} CIG-CUP pairs, ${new Set(pairs.map(p => p[1])).size} CUPs with a CIG`);
  // 2. progress datasets, full file + monthly files
  const data = {}, H = {}, got = {};
  const test = l => { const i = l.indexOf(';'); return !!cigCup[l.slice(0, i).replace(/"/g, '')]; };
  for (const d of ['stati-avanzamento', 'fine-contratto', 'collaudo']) {
    data[d] = []; got[d] = [];
    for (const f of ['', ...months.map(m => m + '01-')]) {
      const r = await zipGrep(`/opendata/download/dataset/${d}/filesystem/${f}${d}_csv.zip`, test);
      if (r.status) { log.push(`${d} ${f || 'full'}: HTTP ${r.status} (skipped)`); continue; }
      if (r.err && !/Junk/.test(r.err)) log.push(`${d} ${f || 'full'}: ${r.err}`);
      H[d] = r.header.replace(/"/g, '').split(';'); data[d].push(...r.kept); got[d].push(f ? f.slice(0, 6) : 'full');
    }
    log.push(`${d}: ${data[d].length} rows from ${got[d].join(',')}`);
  }
  // 3. status per CUP
  const dIso = s => { if (!s) return ''; const m = s.match(/^(\d{4})-(\d{2})-(\d{2})/); if (m) return m[0]; const n = s.match(/^(\d{2})\/(\d{2})\/(\d{4})/); return n ? `${n[3]}-${n[2]}-${n[1]}` : s.slice(0, 10); };
  const B = {}; for (const [cig, cup] of pairs) { B[cup] = B[cup] || { sal: new Set(), imp: 0, last: '', fine: new Set(), coll: new Set() }; }
  const ix = (d, c) => H[d].indexOf(c), seen = new Set();
  for (const l of data['stati-avanzamento']) { if (seen.has(l)) continue; seen.add(l); const p = sp(l);
    const dt = dIso(p[ix('stati-avanzamento', 'data_emissione_sal')]); const imp = parseFloat((p[ix('stati-avanzamento', 'importo_sal')] || '0').replace(',', '.')) || 0;
    for (const cup of cigCup[p[0]] || []) { const b = B[cup]; b.sal.add(p[0]); b.imp += imp; if (dt > b.last) b.last = dt; } }
  for (const l of data['fine-contratto']) { const p = sp(l); for (const cup of cigCup[p[0]] || []) B[cup].fine.add(p[0]); }
  for (const l of data['collaudo']) { const p = sp(l); for (const cup of cigCup[p[0]] || []) B[cup].coll.add(p[0]); }
  const out = [];
  for (const [cup, b] of Object.entries(B)) {
    const wf = [...b.fine].some(c => b.sal.has(c)), wc = [...b.coll].some(c => b.sal.has(c));
    const s = wc ? 4 : wf ? 3 : b.sal.size ? 2 : 1;
    if (s >= 2) out.push([cup, s, b.last.slice(0, 7), Math.round(b.imp / 1000)]);
  }
  return { out, log };
}, { cups: [...cups], months });
await browser.close();

if (result.fatal) { console.error(result.fatal); process.exit(1); }
console.log(result.log.join('\n'));

const lines = ['cup,stato,ultimo_sal,importo_sal_k', ...result.out.sort((a, b) => a[0].localeCompare(b[0])).map(r => r.join(','))];
const outF = path.join(D, 'data_anac_status.refreshed.csv');
fs.writeFileSync(outF, lines.join('\n') + '\n');

// diff vs the current state (status file + the _new override, as build_dataset.py reads them)
const cur = {};
for (const f of ['data_anac_status.csv', 'data_anac_status_new.csv']) for (const r of rows(f)) cur[r.cup] = r;
const nw = Object.fromEntries(result.out.map(r => [r[0], r]));
const up = [], down = [], added = [], gone = [];
for (const [c, r] of Object.entries(nw)) { const o = cur[c]; if (!o) added.push(c); else if (+r[1] > +o.stato) up.push(`${c} ${o.stato}->${r[1]}`); else if (+r[1] < +o.stato) down.push(`${c} ${o.stato}->${r[1]}`); }
for (const c of Object.keys(cur)) if (!nw[c]) gone.push(c);
const dist = o => [2, 3, 4].map(s => Object.values(o).filter(r => +(r.stato ?? r[1]) === s).length).join('/');
console.log(`\ncurrent  (2/3/4): ${dist(cur)}   refreshed: ${dist(nw)}`);
console.log(`new CUPs with progress: ${added.length}  advanced: ${up.length}  REGRESSED: ${down.length}  disappeared: ${gone.length}`);
if (added.length) console.log('  new:', added.slice(0, 15).join(' '));
if (up.length) console.log('  advanced:', up.slice(0, 15).join(' '));
if (down.length) console.log('  regressed (check!):', down.join(' '));
if (gone.length) console.log('  disappeared (check!):', gone.join(' '));
const lastSal = result.out.map(r => r[2]).sort().pop();
console.log(`latest SAL month in refreshed data: ${lastSal}`);

if (apply) {
  if (down.length || gone.length) { console.error('\nNot applied: regressions/disappeared CUPs found; inspect first.'); process.exit(2); }
  for (const f of ['data_anac_status.csv', 'data_anac_status_new.csv']) fs.copyFileSync(path.join(D, f), path.join(D, f + '.bak'));
  fs.copyFileSync(outF, path.join(D, 'data_anac_status.csv'));
  fs.writeFileSync(path.join(D, 'data_anac_status_new.csv'), 'cup,stato,ultimo_sal,importo_sal_k\n');
  console.log('\nApplied (backups: *.bak). Now run build_dataset.py, the map script and the dashboard build.');
} else console.log(`\nDry run: wrote ${path.basename(outF)}. Re-run with --apply to use it.`);
