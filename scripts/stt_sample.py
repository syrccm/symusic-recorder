#!/usr/bin/env python3
"""예비 시험용 음성: 공개 한국어 낭독 모음(google/fleurs ko_kr test, CC BY 4.0)을 이어 붙여 약 10분 조각을 만든다.

예배 녹음이 없을 때 속도와 기본 정확도만 먼저 보려는 것으로, 카드의 합격 기준을 대신하지 않는다.
숫자·로마자가 든 문장은 표기 차이가 오류로 잡히므로 뺀다. 모든 엔진이 같은 문장·같은 순서를 받는다.
사용: stt_sample.py test.tsv test.tar.gz 작업폴더 → in.wav, parts/partNN.wav, parts/parts.txt, ref.json
"""
import csv, json, os, re, subprocess, sys, tarfile, wave

PART, TOTAL, GAP, SR = 600, 3000, 0.7, 16000
tsv, tgz, w = sys.argv[1:]
ref = {}
for r in csv.reader(open(tsv, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
    if not re.search(r"[0-9A-Za-z]", r[2]):
        ref[r[1]] = r[2]
os.makedirs(f"{w}/parts", exist_ok=True)
pcm, gap = {}, b"\0\0" * int(GAP * SR)
with tarfile.open(tgz) as t:
    for m in t:
        n = os.path.basename(m.name)
        if m.isfile() and n in ref:
            pcm[n] = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-ar", str(SR), "-ac", "1", "-f", "s16le", "pipe:1"],
                                    input=t.extractfile(m).read(), stdout=subprocess.PIPE, check=True).stdout
parts, total = [[b"", []]], 0
for n in sorted(pcm):
    if total >= TOTAL * SR * 2:
        break
    if len(parts[-1][0]) >= PART * SR * 2:
        parts.append([b"", []])
    parts[-1][0] += pcm[n] + gap; parts[-1][1].append(ref[n]); total += len(pcm[n] + gap)

def save(p, b):
    with wave.open(p, "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes(b)
paths = []
for i, (b, _) in enumerate(parts, 1):
    paths.append(f"{w}/parts/part{i:02d}.wav"); save(paths[-1], b)
save(f"{w}/in.wav", b"".join(b for b, _ in parts))
open(f"{w}/parts/parts.txt", "w").write("\n".join(paths) + "\n")
json.dump({f"part{i:02d}": " ".join(s) for i, (_, s) in enumerate(parts, 1)}, open(f"{w}/ref.json", "w"), ensure_ascii=False)
print(f"예비 시험 음성: 문장 {sum(len(s) for _, s in parts)}개, 조각 {len(parts)}개, {total / SR / 2 / 60:.1f}분")
