#!/bin/bash
# Assemble a final video: picture from one file, narration (and optional music) mixed,
# loudness normalised, web-ready H.264/AAC with faststart.
#
# Usage: assemble_ffmpeg.sh VIDEO NARRATION OUT [MUSIC]
# Env:   LUFS=-14  TP=-1  CRF=20  (override as needed; -14 LUFS suits most platforms)
set -euo pipefail
VIDEO="$1"; VOICE="$2"; OUT="$3"; MUSIC="${4:-}"
LUFS="${LUFS:--14}"; TP="${TP:--1}"; CRF="${CRF:-20}"

if [ -n "$MUSIC" ]; then
  # Music ducked under narration (sidechain), then both loudness-normalised together.
  ffmpeg -y -i "$VIDEO" -i "$VOICE" -i "$MUSIC" -filter_complex \
    "[1:a]asplit=2[vsc][vmix];[2:a]volume=0.12[m];[m][vsc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck];[vmix][duck]amix=inputs=2:normalize=0,loudnorm=I=${LUFS}:TP=${TP}:LRA=11[a]" \
    -map 0:v -map "[a]" -c:v libx264 -crf "$CRF" -preset medium -pix_fmt yuv420p \
    -c:a aac -b:a 192k -movflags +faststart -shortest "$OUT"
else
  ffmpeg -y -i "$VIDEO" -i "$VOICE" -filter_complex "[1:a]loudnorm=I=${LUFS}:TP=${TP}:LRA=11[a]" \
    -map 0:v -map "[a]" -c:v libx264 -crf "$CRF" -preset medium -pix_fmt yuv420p \
    -c:a aac -b:a 192k -movflags +faststart -shortest "$OUT"
fi

ffprobe -v error -show_entries format=duration:stream=codec_type,codec_name,width,height \
  -of default=noprint_wrappers=1 "$OUT"
echo "ASSEMBLED $OUT"
