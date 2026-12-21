#!/usr/bin/env python3
"""엔진마다 다른 출력(raw.txt)을 같은 모양으로 맞춘다: parts.jsonl(조각마다 file·text)과 읽기용 <이름>.txt."""
import json, os, sys

engine, name, d = sys.argv[1:]
stem = lambda p: os.path.basename(p).rsplit(".", 1)[0]
rows = []
for line in open(os.path.join(d, "raw.txt"), encoding="utf-8", errors="replace"):
    line = line.rstrip("\n")
    if engine == "tstt":
        if "\t" in line:
            i, t = line.split("\t", 1)
            rows.append({"file": i, "text": t})
    elif line.startswith("{"):
        j = json.loads(line)
        if "file" in j:                       # 첫 줄(batch_header)은 건너뛴다
            rows.append({**j, "file": stem(j["file"])})
with open(os.path.join(d, "parts.jsonl"), "w", encoding="utf-8") as f:
    f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
with open(os.path.join(d, f"{name}.txt"), "w", encoding="utf-8") as f:
    f.writelines(f"[{r['file']}]\n{r['text'].strip()}\n\n" for r in rows)
