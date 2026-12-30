#!/usr/bin/env bash
# 설교 받아쓰기 실험(한 번). 녹음 기능과 무관하며 R2 의 녹음 파일은 읽기만 한다.
# 공개 저장소이므로 받아쓴 글은 로그·아티팩트에 남기지 않고 R2 experiments/ 에만 올린다.
#
#   stt_test.sh prepare | fetch | run | upload      ENGINE=koasr|tstt|longhand  CARD=<카드번호>
#
# R2 비밀값은 fetch·upload 단계에만 준다. 남이 만든 엔진을 빌드·실행하는 prepare·run 은 비밀값 없이 돈다.
set -euo pipefail
: "${ENGINE:?}" "${CARD:?}"
W="${RUNNER_TEMP:-/tmp}/stt"; OUT="$W/out"; mkdir -p "$OUT" "$W/models"
HERE="$(cd "$(dirname "$0")" && pwd)"; T="$(nproc)"
s3() { aws s3 cp --endpoint-url "https://${R2_ACCOUNT_ID:?}.r2.cloudflarestorage.com" --only-show-errors "$@"; }

quiet() { "$@" >>"$W/build.log" 2>&1 || { tail -30 "$W/build.log"; exit 1; }; }
source_at() { git clone -q "$1" "$W/src"; git -C "$W/src" checkout -q "$2"; }

# 허깅페이스 저장소를 정해 둔 커밋에서 받고, 그 커밋의 파일 목록에 적힌 해시와 맞는지 본다.
hf_model() { # 저장소 커밋 폴더
  local f want got; mkdir -p "$3"
  curl -fsSL --retry 3 -o "$3.tree.json" "https://huggingface.co/api/models/$1/tree/$2"
  for f in config.json tokenizer.json model.safetensors; do
    curl -fsSL --retry 3 -o "$3/$f" "https://huggingface.co/$1/resolve/$2/$f"
    want="$(jq -r --arg f "$f" '.[] | select(.path == $f) | .lfs.oid // .oid' "$3.tree.json")"
    if [ "${#want}" = 64 ]; then got="$(sha256sum "$3/$f" | cut -d' ' -f1)"; else got="$(git hash-object --no-filters "$3/$f")"; fi
    [ -n "$want" ] && [ "$want" = "$got" ] || { echo "::error::$1 의 $f 해시가 다릅니다."; exit 1; }
    echo "$1 $f $got"
  done
}

prepare() {
  local t0=$SECONDS m
  case "$ENGINE" in
  koasr)
    source_at https://github.com/handy-computer/transcribe.cpp fcdf11ce393741db1bf7a84c9d3b6d74c6684866   # v0.6.0
    quiet cmake -S "$W/src" -B "$W/build" -DCMAKE_BUILD_TYPE=Release
    quiet cmake --build "$W/build" -j "$T" --target transcribe-cli
    m="$W/models/koasr-nano-450m-v5.1.3-Q8_0.gguf"
    curl -fsSL --retry 3 -o "$m" "https://huggingface.co/minpeter/koasr-nano-450m-gguf/resolve/v5.1.3/$(basename "$m")"
    echo "6d622caeccf1562ae0ba5a58f62c0210abed43f0be16b093015fbf25ab18c93d  $m" | sha256sum -c --quiet ;;
  tstt)
    source_at https://github.com/spelabs-ai/tstt 0a789ffee9aad317c8d79699dfbfb73da0957d4d   # v0.3.0
    quiet make -C "$W/src" -j "$T" build/tstt
    m=https://github.com/spelabs-ai/tstt/releases/download/v0.3.0
    curl -fsSL --retry 3 -o "$W/models/cohere_nano.q8.tstt" "$m/cohere_nano.q8.tstt"
    curl -fsSL --retry 3 -o "$W/models/SHA256SUMS" "$m/SHA256SUMS"
    ( cd "$W/models" && grep -E ' \*?cohere_nano\.q8\.tstt$' SHA256SUMS | sha256sum -c --quiet ) ;;
  longhand)
    # 0.2.0. crates.io 꾸러미(sha256 2d1c4fb2…)의 소스와 같은 커밋이며, 부품은 Cargo.lock 버전 그대로(--locked).
    source_at https://github.com/tirthpatell/longhand c3b231517eabad92d2e3ca04eafd4dce04fb0b0e
    ( cd "$W/src" && quiet cargo build --release --locked )
    hf_model CohereLabs/cohere-transcribe-2.0-nano f99c59783033a47d6258fc658ed64b6e5be9c2de "$W/models/nano"
    hf_model CohereLabs/cohere-transcribe-2.0 2562dea0dd1c526a942d5e5c2b53a2af53d8b401 "$W/models/2b" ;;
  *) echo "모르는 엔진: $ENGINE"; exit 2 ;;
  esac
  echo "준비 $((SECONDS - t0))초, 모델 $(du -sh "$W/models" | cut -f1)"
  lscpu | grep -E 'Model name|^CPU\(s\)'
}

fetch() {
  # 녹음이 없으면 남아 있는 녹음의 이름·크기만 보여 주고 멈춘다(키 이름은 녹음 로그에도 이미 공개돼 있다).
  if ! aws s3 ls --endpoint-url "https://${R2_ACCOUNT_ID:?}.r2.cloudflarestorage.com" "s3://${R2_BUCKET:?}/${SRC_KEY:?}" >/dev/null; then
    echo "::error::녹음이 없습니다: ${SRC_KEY}"; echo "남아 있는 녹음:"
    aws s3 ls --recursive --endpoint-url "https://${R2_ACCOUNT_ID}.r2.cloudflarestorage.com" "s3://${R2_BUCKET}/recordings/" | awk '$NF ~ /\.mp3$/ { print $1, $2, $3, $NF }' || true
    exit 1
  fi
  s3 "s3://${R2_BUCKET:?}/${SRC_KEY:?}" "$W/in.mp3"
  ffmpeg -v error -y -i "$W/in.mp3" -ar 16000 -ac 1 -c:a pcm_s16le "$W/in.wav"
  python3 "$HERE/stt_split.py" "$W/in.wav" "$W/parts"
}

one() { # 이름 명령… : 한 번 돌려 시간을 재고 out/<이름>/ 에 모은다
  local name="$1" d="$OUT/$1" rc=0 s took; shift; mkdir -p "$d"
  s="$(date +%s.%N)"
  "$@" >"$d/raw.txt" 2>"$d/stderr.txt" || rc=$?
  took="$(awk -v a="$s" -v b="$(date +%s.%N)" 'BEGIN { printf "%.1f", b - a }')"
  python3 "$HERE/stt_collect.py" "$ENGINE" "$name" "$d"
  echo "== $name (종료 코드 $rc)"
  if [ ! -s "$d/parts.jsonl" ]; then
    echo "::error::$name: 받아쓴 결과가 없습니다."; tail -20 "$d/stderr.txt"; return 1   # 글이 없을 때만 오류를 찍는다
  fi
  python3 "$HERE/stt_report.py" "$d" "$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$W/in.wav")" "$took" \
    | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
  return "$rc"
}

run() {
  local rc=0 p; mapfile -t p <"$W/parts/parts.txt"
  case "$ENGINE" in
  koasr)
    one koasr "$W/build/bin/transcribe-cli" -m "$W/models/koasr-nano-450m-v5.1.3-Q8_0.gguf" -l ko --style clean --timestamps word \
      --backend cpu --threads "$T" --batch "$W/parts/parts.txt" --batch-jsonl || rc=1 ;;
  tstt)
    awk -F/ '{ f=$NF; sub(/\.wav$/, "", f); print f "\t" $0 }' "$W/parts/parts.txt" >"$W/parts/list.tsv"
    one tstt "$W/src/build/tstt" -m "$W/models/cohere_nano.q8.tstt" -t "$T" --lang "${STT_LANG:-ko}" --clean --chunk -l "$W/parts/list.tsv" || rc=1 ;;
  longhand)
    one longhand-nano "$W/src/target/release/longhand" "$W/models/nano" "${p[@]}" -l ko -t "$T" --json --timings || rc=1
    one longhand-2b "$W/src/target/release/longhand" "$W/models/2b" "${p[@]}" -l ko -t "$T" --json --timings || rc=1 ;;
  esac
  return "$rc"
}

upload() { s3 --recursive "$OUT/" "s3://${R2_BUCKET:?}/experiments/${CARD}/"; echo "R2 experiments/${CARD}/ 에 올렸습니다."; }

case "${1:-}" in prepare|fetch|run|upload) "$1" ;; *) echo "사용: $0 prepare|fetch|run|upload"; exit 2 ;; esac
