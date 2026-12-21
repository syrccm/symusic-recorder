#!/usr/bin/env python3
"""받아쓴 글의 '숫자로 된 지표'만 출력한다. 공개 로그이므로 글은 한 글자도 찍지 않는다.
사용: stt_report.py 결과폴더 음성길이초 걸린초
"""
import json, os, re, sys

d, audio, took = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
parts = [json.loads(l) for l in open(os.path.join(d, "parts.jsonl"), encoding="utf-8")]
texts = [p["text"].strip() for p in parts]
full = "\n".join(texts)
num = r"(?:\d+|[일이삼사오육칠팔구십백]+)"
def repeats(t):
    w = t.split()
    return sum(1 for i in range(len(w) - 5) if len(set(w[i:i + 6])) == 1)
m = {
    "audio_sec": round(audio, 1), "stt_sec": round(took, 1), "speed_x": round(audio / took, 1) if took else 0,
    "parts": len(parts), "empty_parts": sum(1 for t in texts if not t),
    "part_errors": sum(1 for p in parts if p.get("error")),
    "chars_per_part": [len(re.sub(r"\s", "", t)) for t in texts],
    "loop_spots": sum(repeats(t) for t in texts),
    "chapter_marks": len(re.findall(num + r"\s*(?:장|편)", full)),
    "verse_marks": len(re.findall(num + r"\s*절", full)),
    "bare_verse_marks": len(re.findall(r"(?:^|\s)절", full)),
}
json.dump(m, open(os.path.join(d, "metrics.json"), "w"), ensure_ascii=False, indent=1)
for k, v in m.items():
    print(f"{k}: {v}")
