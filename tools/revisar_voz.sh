#!/bin/bash
# Transcribe la voz de uno o varios borradores con Whisper (faster-whisper "medium")
# usando el workflow "Prueba de voz" que vive en la rama prueba-voz-wifi.
# Uso: tools/revisar_voz.sh daily-AAAAMMDD-HHMMSS [otro-ID ...]
# Imprime líneas VOZ (frase transcrita) y DUDA (palabras con poca confianza).
# Una DUDA no siempre es error: revisar si la palabra es rara para Whisper.
set -e
R=${REPO:-felipeVillanueva300/faceless-content}
tmp=$(mktemp -d); git clone -q --depth 1 -b prueba-voz-wifi "https://github.com/$R.git" "$tmp/pv"
cd "$tmp/pv"; printf "%s\n" "$@" > ids.txt
git -c user.name=revisor -c user.email=revisor@local commit -qam "Prueba de voz: $*" && git push -q origin prueba-voz-wifi
sleep 15
rid=$(gh api "repos/$R/actions/workflows/prueba_voz.yml/runs?per_page=1" -q '.workflow_runs[0].id')
for i in $(seq 1 45); do s=$(gh api "repos/$R/actions/runs/$rid" -q '.status' 2>/dev/null || true); [ "$s" = completed ] && break; sleep 20; done
for j in $(gh api "repos/$R/actions/runs/$rid/jobs" --jq '.jobs[] | select(.name|startswith("voz")) | .id'); do
  gh api "repos/$R/actions/jobs/$j/logs" | sed -E 's/^[0-9TZ:.-]+ //' | grep -E "^(VOZ|DUDA)"
done
