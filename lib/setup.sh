#!/usr/bin/env bash
# Prepares a fresh machine for an episode: packages, fonts, voice model. Safe to re-run.
# Usage: bash lib/setup.sh [voice folder, default /tmp/kk]
set -euo pipefail
KK="${1:-/tmp/kk}"
PIP="pip install --break-system-packages -q --root-user-action=ignore"
$PIP cairocffi opencv-python-headless numpy scipy soundfile kokoro-onnx onnx spacy addict regex librosa   # librosa: Line(semitones=)
$PIP --no-deps num2words misaki          # their other requirements are not needed
python3 -c "import en_core_web_sm" 2>/dev/null || \
  $PIP https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
mkdir -p ~/.fonts "$KK"
G=https://raw.githubusercontent.com/google/fonts/main
for f in ofl/anton/Anton-Regular.ttf ofl/creepster/Creepster-Regular.ttf apache/permanentmarker/PermanentMarker-Regular.ttf; do
  [ -s ~/.fonts/"$(basename "$f")" ] || curl -sfL -o ~/.fonts/"$(basename "$f")" "$G/$f"
done
fc-cache -f
R=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  [ -s "$KK/$f" ] || { curl -sfL -o "$KK/$f.part" "$R/$f" && mv "$KK/$f.part" "$KK/$f"; }
done
echo "ready: voice model in $KK"
