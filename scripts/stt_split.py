#!/usr/bin/env python3
"""16kHz 모노 WAV 를 약 10분 단위로, 조용한 지점에서 나눈다.

tstt 명령줄은 파일 하나의 글을 64KB 버퍼에 담으므로(약 50분 한국어 설교면 넘칠 수 있음)
두 엔진 모두 같은 조각을 받아 같은 조건으로 비교한다.
사용: stt_split.py 입력.wav 출력폴더  →  part01.wav … 과 parts.txt(경로 목록)
"""
import array, os, sys, wave

SEC, SEARCH = 600, 30          # 목표 길이, 경계 앞뒤로 조용한 곳을 찾는 폭(초)

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
with wave.open(src) as w:
    assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2), "16kHz 모노 16비트가 아님"
    pcm = array.array("h", w.readframes(w.getnframes()))
sr, n = 16000, len(pcm)
hop, win = sr // 10, 3         # 0.1초 단위, 0.3초 창

def quiet(center):
    lo, hi = max(0, center - SEARCH * sr), min(n, center + SEARCH * sr)
    e = [sum(abs(x) for x in pcm[i:i + hop:4]) for i in range(lo, hi - hop, hop)]
    best = min(range(len(e) - win), key=lambda k: sum(e[k:k + win]))
    return lo + (best * hop) + hop * win // 2

cuts = [0]
while n - cuts[-1] > SEC * sr * 1.25:
    cuts.append(quiet(cuts[-1] + SEC * sr))
cuts.append(n)
paths = []
for i, (a, b) in enumerate(zip(cuts, cuts[1:]), 1):
    p = os.path.join(out, f"part{i:02d}.wav")
    with wave.open(p, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm[a:b].tobytes())
    paths.append(p)
    print(f"조각 {i}: 시작 {a / sr:.1f}초, 길이 {(b - a) / sr:.1f}초")
open(os.path.join(out, "parts.txt"), "w").write("\n".join(paths) + "\n")
