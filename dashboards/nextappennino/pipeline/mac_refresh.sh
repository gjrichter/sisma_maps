#!/bin/bash
# Monthly ANAC refresh, run on the Mac by launchd (launchd/it.sisma-maps.nextappennino-anac.plist).
#
# ANAC blocks GitHub's runners (403 by address, tested 14/12/2026), so only this step runs locally:
#   1. read the ANAC files (refresh_anac.mjs, headless Chromium) in a temporary worktree of origin/main,
#      so the normal checkout is never touched;
#   2. if the status file changed: commit it on a branch data/anac-YYYYMMDD, push it, open a pull request;
#   3. the GitHub Action .github/workflows/nextappennino-data.yml then rebuilds dataset, maps and dashboard on that
#      branch and commits them there. Merging the PR stays manual.
# Nothing from GitHub is executed here: the script runs only code from origin/main of this repo.
#
#   ./mac_refresh.sh            normal run
#   ./mac_refresh.sh --dry-run  read ANAC and report, push nothing
# Log: ~/Library/Logs/nextappennino/anac-refresh.log (launchd appends stdout/stderr there).
set -uo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
REPO="${REPO:-$HOME/Repositories/GitHub/sisma_maps}"
DRY=0; [ "${1:-}" = "--dry-run" ] && DRY=1
stamp=$(date +%Y%m%d)
echo "=== $(date '+%Y-%m-%d %H:%M:%S') NextAppennino ANAC refresh$([ $DRY = 1 ] && echo ' (dry run)')"

notify() { osascript -e "display notification \"$1\" with title \"NextAppennino ANAC\"" >/dev/null 2>&1 || true; }
fail() { echo "FAILED: $1"; notify "$1 (vedi ~/Library/Logs/nextappennino)"; exit 1; }

WT=$(mktemp -d "${TMPDIR:-/tmp}/nextappennino-anac.XXXXXX")
REPORT=$(mktemp)
cleanup() { git -C "$REPO" worktree remove --force "$WT" >/dev/null 2>&1; rm -rf "$WT" "$REPORT"; }
trap cleanup EXIT

git -C "$REPO" fetch -q origin main || fail "git fetch non riuscito"
git -C "$REPO" worktree add -q --detach "$WT" origin/main || fail "worktree non creato"
cd "$WT/dashboards/nextappennino/pipeline" || fail "cartella pipeline mancante"

# One retry: an incomplete ANAC file (exit 3) or a network error is usually transient.
for attempt in 1 2; do
  node scripts/refresh_anac.mjs --apply --allow-regressions > "$REPORT" 2>&1; rc=$?
  [ $rc -eq 0 ] && break
  echo "attempt $attempt: exit $rc"; cat "$REPORT"; [ $attempt = 1 ] && sleep 600
done
cat "$REPORT"
[ $rc -eq 0 ] || fail "lettura ANAC non riuscita (codice $rc)"

if git diff --quiet -- data_anac_status.csv data_anac_status_new.csv; then
  echo "No change in the ANAC status: nothing to publish."; exit 0
fi
summary=$(grep -E '^(row counts|current|new CUPs|  (new|advanced|regressed|disappeared)|latest SAL)' "$REPORT")
regress=$(grep -cE '^  (regressed|disappeared)' "$REPORT")
echo "Changes found:"; git --no-pager diff --stat -- data_anac_status.csv
[ $DRY = 1 ] && { echo "Dry run: nothing pushed."; exit 0; }

branch="data/anac-$stamp"
git switch -q -c "$branch" || fail "branch $branch non creato"
git add data_anac_status.csv data_anac_status_new.csv
git commit -q -F - <<EOF || fail "commit non riuscito"
data(nextappennino): ANAC status refresh $stamp

Read on the Mac by mac_refresh.sh (ANAC blocks GitHub's runners). The GitHub
Action nextappennino-data.yml rebuilds dataset, maps and dashboard on this
branch.

$summary
EOF
git push -q origin "$branch" || fail "push di $branch non riuscito"

title="NextAppennino: aggiornamento dati ANAC $(date +%d/%m/%Y)"
[ "$regress" -gt 0 ] && title="$title – da controllare: regressioni"
body=$(cat <<EOF
Aggiornamento mensile dello stato delle opere (Misura A) letto da ANAC sul Mac (\`pipeline/mac_refresh.sh\`).

\`\`\`
$summary
\`\`\`

La GitHub Action **NextAppennino – ricostruzione** aggiunge a questo branch dataset, mappe e cruscotto ricostruiti.
Unire solo quando la sua esecuzione è riuscita. Se sopra compaiono *regressed* o *disappeared*, verificare quei CUP prima.
EOF
)
gh pr create --repo gjrichter/sisma_maps --base main --head "$branch" --title "$title" --body "$body" || fail "PR non creata (branch $branch pubblicato)"
notify "PR aperta: $title"
echo "Done: $branch pushed, PR opened."
