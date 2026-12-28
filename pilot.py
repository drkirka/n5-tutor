"""Recompute the original pilot counts from the saved model outputs and labels."""
from collections import Counter
import json
from pathlib import Path
from statistics import median

FILE = Path(__file__).parent / "evidence" / "pilot.json"


def audit():
    data = json.loads(FILE.read_text(encoding="utf-8"))
    by_case = {(r["model"], r["case"]): r for r in data["results"]}
    expected = {(m, i) for m, n in [("plamo", 60), ("qwen", 72)]
                for i in range(1, n + 1)}
    if set(by_case) != expected or len(by_case) != len(data["results"]):
        raise ValueError("Missing or repeated pilot records")
    for i in range(1, 61):
        a, b = by_case["plamo", i], by_case["qwen", i]
        if (a["question"], a["task"]) != (b["question"], b["task"]):
            raise ValueError(f"Different input in case {i}")
    for name in ("plamo", "qwen"):
        rows = [by_case[name, i] for i in range(1, 61)]
        if Counter(r["task"] for r in rows) != {"ja-en": 30, "en-ja": 30}:
            raise ValueError("Incorrect translation split")
        passed = sum(all(t["grade"] != "fix" for t in rows[start:start+2])
                     for start in range(0, 60, 2))
        yield name, "translation", rows, passed
    yield "qwen", "tutoring", [by_case["qwen", i] for i in range(61, 73)], None


if __name__ == "__main__":
    print("Model   Task         Accept  Note  Fix  Median ms  Pairs without a fix")
    for name, task, rows, passed in audit():
        cnt = Counter(r["grade"] for r in rows)
        p = f"{passed}/30" if passed is not None else "-"
        print(f"{name:7} {task:12} {cnt['ok']:6} {cnt['note']:5} {cnt['fix']:4}"
              f" {median(r['ms'] for r in rows):10.1f}  {p}")
