#!/usr/bin/env bash
# Mix original music + VO with sidechain ducking and loudnorm -16 LUFS.
# amix normalize=0. 48 kHz stereo. TOTAL is picture length, not VO length.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
AUDIO="$ROOT/remotion/public/audio"

mix_one () {
  local music="$1"
  local vo="$2"
  local out="$3"
  local total="$4"
  ffmpeg -y -i "$music" -i "$vo" -filter_complex \
    "[1:a]apad=whole_dur=${total},atrim=0:${total},asplit=2[vo][sc];\
     [0:a]atrim=0:${total},volume=0.5[mus];\
     [mus][sc]sidechaincompress=threshold=0.02:ratio=8:attack=12:release=320[ducked];\
     [ducked][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11[out]" \
    -map "[out]" -ar 48000 "$out"
  echo "wrote $out ($total s)"
}

mix_one "$AUDIO/music.wav" "$AUDIO/vo.wav" "$AUDIO/soundtrack.wav" 92
mix_one "$AUDIO/music-short.wav" "$AUDIO/vo-short.wav" "$AUDIO/soundtrack-short.wav" 31.5
