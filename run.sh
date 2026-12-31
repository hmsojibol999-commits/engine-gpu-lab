#!/usr/bin/env bash
# One command: voice -> Blender GPU render -> final.mp4. Safe to run again (resumes).
# TEST=1 ALLOW_CPU=1 : tiny CPU run for checking the pipeline.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="${OUT:-/kaggle/working}"; TMP="${TMPD:-/kaggle/tmp}"
W="$TMP/work"; mkdir -p "$W" "$W/assets" "$OUT"
LOG="$OUT/run.log"; exec > >(tee -a "$LOG") 2>&1
step(){ echo; echo "=== $* ($(date +%T))"; }
TEST="${TEST:-0}"; ALLOW_CPU="${ALLOW_CPU:-0}"

NG=$( (nvidia-smi -L 2>/dev/null || true) | grep -c '^GPU' || true)
step "GPU count: $NG"
if [ "$NG" = 0 ] && [ "$ALLOW_CPU" != 1 ]; then echo "NO GPU. Kaggle: Settings -> Accelerator -> GPU T4 x2, Internet ON."; exit 1; fi

step "Tools"
if ! command -v ffmpeg >/dev/null; then (apt-get update -qq || sudo apt-get update -qq) && (apt-get install -y -qq ffmpeg || sudo apt-get install -y -qq ffmpeg); fi
BV=4.5.0; BD="$TMP/blender-$BV-linux-x64"
if [ ! -x "$BD/blender" ]; then
  U=https://download.blender.org/release/Blender4.5
  curl -fsSL --retry 3 -o "$TMP/blender-$BV-linux-x64.tar.xz" "$U/blender-$BV-linux-x64.tar.xz"
  curl -fsSL --retry 3 "$U/blender-$BV.sha256" | grep "linux-x64.tar.xz" > "$TMP/b.sha256"
  (cd "$TMP" && sha256sum -c b.sha256)
  tar -xJf "$TMP/blender-$BV-linux-x64.tar.xz" -C "$TMP"
fi

step "Assets (Poly Haven, CC0)"
[ -s "$W/assets/env.hdr" ] || curl -fsSL --retry 3 -o "$W/assets/env.hdr" https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/autoshop_01_2k.hdr
[ -s "$W/assets/wood.jpg" ] || curl -fsSL --retry 3 -o "$W/assets/wood.jpg" https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/wood_table_001/wood_table_001_diff_2k.jpg

step "Voice (Ming-3.0-TTS 0.5B, US_James, MIT)"
if [ ! -s "$W/timeline.json" ]; then
  M="$TMP/ming"
  if [ ! -d "$M/.git" ]; then
    git init -q "$M"; git -C "$M" remote add origin https://github.com/inclusionAI/Ming-3.0-tts
  fi
  git -C "$M" fetch -q --depth 1 origin c88c023ea6ccc08fd1e7a1d289cb6246c21deff1
  git -C "$M" checkout -q FETCH_HEAD
  python3 -m pip install -q uv
  [ -x "$TMP/venv/bin/python" ] || python3 -m uv venv -q -p 3.10 "$TMP/venv"
  python3 -m uv pip install -q -p "$TMP/venv/bin/python" -r "$M/requirements.txt"
  DEV=cuda:0; [ "$NG" = 0 ] && DEV=cpu
  MING="$M" "$TMP/venv/bin/python" "$HERE/tts.py" "$W" "$DEV"
fi

step "Render"
if [ "$TEST" = 1 ]; then export FPS=2 SCALE=25 SAMPLES=8; fi
export FPS="${FPS:-24}" SCALE="${SCALE:-100}" SAMPLES="${SAMPLES:-64}"
# frames from an older voice or other settings must not be reused
SIG=$(cat "$W/timeline.json" "$HERE/scene.py" <(echo "$FPS $SCALE $SAMPLES") | sha256sum | cut -c1-12)
F="$W/frames-$SIG"; mkdir -p "$F"
render(){ "$BD/blender" -b --factory-startup --python-exit-code 1 -P "$HERE/scene.py" -- "$W" "$F" "$@"; }
# time one frame first and say how long the whole render will take
CUDA_VISIBLE_DEVICES=0 render probe
N=$(cat "$F/count"); P=$(cat "$F/probe"); K=$(( NG > 0 ? NG : 1 ))
echo ">>> $N frames, about ${P}s each, $K worker(s): about $(( N * P / K / 60 )) min"
PIDS=()
for i in $(seq 0 $((K-1))); do
  CUDA_VISIBLE_DEVICES=$i render "$i" "$K" > "$OUT/render$i.log" 2>&1 & PIDS+=($!)
done
while :; do
  alive=0; for p in "${PIDS[@]}"; do kill -0 "$p" 2>/dev/null && alive=1; done
  echo "frames: $(find "$F" -name 'f*.png' | wc -l)/$N"
  [ $alive = 1 ] || break; sleep 30
done
for p in "${PIDS[@]}"; do wait "$p" || { tail -40 "$OUT"/render*.log; exit 1; }; done
[ "$(find "$F" -name 'f*.png' | wc -l)" = "$N" ] || { echo "MISSING FRAMES: run the same command again"; exit 1; }

step "Encode"
VF="format=yuv420p"
ffmpeg -hide_banner -filters 2>/dev/null | grep -q ' subtitles ' && VF="subtitles=$W/captions.ass,$VF" || echo "WARNING: no subtitle filter, captions skipped"
ffmpeg -y -v error -framerate "$FPS" -i "$F/f%05d.png" -i "$W/voice.wav" -vf "$VF" \
  -af loudnorm=I=-14:TP=-1.5:LRA=11 -ar 48000 -c:v libx264 -crf 17 -preset slow -c:a aac -b:a 192k -shortest -movflags +faststart "$OUT/final.mp4"
ffmpeg -y -v error -i "$OUT/final.mp4" -vf "fps=1,scale=270:-1,tile=4x4" -frames:v 1 "$OUT/contact.jpg"
step "DONE: $OUT/final.mp4"
