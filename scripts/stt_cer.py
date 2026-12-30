#!/usr/bin/env python3
"""정답 글이 있는 예비 시험에서 글자 오류율(띄어쓰기·문장부호 제외)을 숫자로만 출력한다. 사용: stt_cer.py 결과폴더 ref.json"""
import json, os, re, sys, unicodedata

norm = lambda s: re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", s).lower())
def dist(a, b):                       # (바뀜, 빠짐, 더해짐)
    row = [(j, 0, 0, j) for j in range(len(b) + 1)]
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], (i, 0, i, 0)
        for j, y in enumerate(b, 1):
            c, s, d, n = prev
            best = (c, s, d, n) if x == y else (c + 1, s + 1, d, n)
            u, l = row[j], row[j - 1]
            if u[0] + 1 < best[0]: best = (u[0] + 1, u[1], u[2] + 1, u[3])
            if l[0] + 1 < best[0]: best = (l[0] + 1, l[1], l[2], l[3] + 1)
            prev, row[j] = row[j], best
    return row[-1]
ref = json.load(open(sys.argv[2], encoding="utf-8"))
hyp = {}
for line in open(os.path.join(sys.argv[1], "parts.jsonl"), encoding="utf-8"):
    j = json.loads(line); hyp[j["file"]] = j["text"]
tot, n, per = [0, 0, 0, 0], 0, []
for k in sorted(ref):
    a, b = norm(ref[k]), norm(hyp.get(k, ""))
    e = dist(a, b); n += len(a); per.append(round(100 * e[0] / len(a), 2))
    tot = [x + y for x, y in zip(tot, e)]
m = {"cer_pct": round(100 * tot[0] / n, 2), "ref_chars": n, "sub": tot[1], "del": tot[2], "ins": tot[3], "cer_per_part": per}
json.dump(m, open(os.path.join(sys.argv[1], "cer.json"), "w"))
for k, v in m.items(): print(f"{k}: {v}")
