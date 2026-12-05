#!/bin/bash
# Renderiza un guion fijo (o rehace un ID) en GitHub Actions y espera el resultado.
# Uso:  tools/render_guion.sh guiones/x.json [sin-aviso]
#       tools/render_guion.sh daily-AAAAMMDD-HHMMSS
# Imprime el run y el "ID para publicar" del borrador nuevo.
# Requiere: gh (con sesión iniciada en una cuenta con acceso al repo).
set -e
R=${REPO:-felipeVillanueva300/faceless-content}
valor="$1"; [ -n "$2" ] && valor="$valor $2"
antes=$(gh api "repos/$R/actions/workflows/publish.yml/runs?per_page=1" -q '.workflow_runs[0].id')
gh api -X POST "repos/$R/actions/workflows/publish.yml/dispatches" -f ref=main -f "inputs[rehacer_id]=$valor"
for i in $(seq 1 30); do sleep 5; rid=$(gh api "repos/$R/actions/workflows/publish.yml/runs?per_page=1" -q '.workflow_runs[0].id'); [ "$rid" != "$antes" ] && break; done
echo "run $rid"
for i in $(seq 1 60); do s=$(gh api "repos/$R/actions/runs/$rid" -q '.status+" "+(.conclusion//"")' 2>/dev/null || true); [ "${s%% *}" = completed ] && break; sleep 20; done
echo "estado: $s"
j=$(gh api "repos/$R/actions/runs/$rid/jobs" --jq '.jobs[-1].id')
gh api "repos/$R/actions/jobs/$j/logs" | sed -E 's/^[0-9TZ:.-]+ //' > "/tmp/render_$rid.log"
sed -n '/\[4\/7\]/,/\[5\/7\]/p' "/tmp/render_$rid.log"
grep -E "voz por bloques|card '|ID para publicar" "/tmp/render_$rid.log"
echo "(log completo: /tmp/render_$rid.log)"
