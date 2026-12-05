#!/bin/bash
# Baja el reel de un borrador y arma una hoja de cuadros (cada 2.5 s, con el tiempo).
# Uso: tools/hoja_cuadros.sh daily-AAAAMMDD-HHMMSS [carpeta]
# Deja <carpeta>/<ID>.mp4 y <carpeta>/<ID>.png
set -e
R=${REPO:-felipeVillanueva300/faceless-content}; id=$1; dir=${2:-.}
mkdir -p "$dir"
aid=$(gh api "repos/$R/releases/tags/$id" --jq '.assets[]|select(.name=="reel.mp4").id')
gh api -H "Accept: application/octet-stream" "repos/$R/releases/assets/$aid" > "$dir/$id.mp4"
ffmpeg -v error -y -i "$dir/$id.mp4" -vf "fps=1/2.5,scale=180:-1,drawtext=text='%{pts\:hms}':x=4:y=4:fontsize=16:fontcolor=yellow:box=1:boxcolor=black,tile=10x3" -frames:v 1 "$dir/$id.png"
echo "$id dur=$(ffprobe -v quiet -show_entries format=duration -of csv=p=0 "$dir/$id.mp4")s -> $dir/$id.png"
