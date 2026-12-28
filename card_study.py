"""Measure the effect of one preselected grammar card with the model held fixed."""
import argparse
import csv
from datetime import datetime
import hashlib
from pathlib import Path
import random
from statistics import median
import time

import N5_compare as benchmark
import N5_local as tutor

ROOT = Path(__file__).resolve().parent
DEV = ROOT / "study" / "dev.tsv"
SYSTEM = ("You teach Japanese to a beginner in English. Answer in at most three short "
          "sentences. Use hiragana for readings. Admit uncertainty. If a study note "
          "is present, use it when relevant. Do not mention the note.")
SETTINGS = dict(temperature=0, seed=42, num_predict=256, num_ctx=2048)
TITLES = {"plain": "Qwen · без карточки", "card": "Qwen · с карточкой"}


def questions(path=DEV):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != ["id", "topic", "question", "check"]:
            raise ValueError("Expected TSV columns id, topic, question, check")
        rows = list(reader)
    if not rows:
        raise ValueError("The study has no items.")
    for row in rows:
        if set(row) != {"id", "topic", "question", "check"} or not all(
                (v or "").strip() for v in row.values()):
            raise ValueError("Invalid or missing field in the question file.")
        if row["topic"] not in tutor.GRAMMAR:
            raise ValueError("Unknown topic in "+row["id"])
    for key in ("id", "question"):
        if len(set(r[key].strip() for r in rows)) != len(rows):
            raise ValueError("Duplicate "+key)
    return rows


def payload(row, variant):
    if variant not in TITLES:
        raise ValueError("Unknown test condition.")
    system = SYSTEM
    if variant == "card":
        system += "\n\nStudy note\n" + tutor.GRAMMAR[row["topic"]][2]
    return dict(model=tutor.QWEN, stream=False, keep_alive="3m", options=SETTINGS.copy(),
                messages=[dict(role="system", content=system),
                          dict(role="user", content=row["question"])])


def generate(row, variant):
    body = payload(row, variant)
    start = time.perf_counter()
    res = benchmark.request("chat", body)
    elapsed = time.perf_counter() - start
    answer = res.get("message", {}).get("content", "")
    if not isinstance(answer, str) or not answer.strip() or res.get("done") is False:
        raise RuntimeError("Missing or incomplete Ollama reply for "+row["id"])
    return dict(model=variant, text=answer.strip(), seconds=round(elapsed, 3),
                finish=res.get("done_reason", ""), tokens=res.get("eval_count"))


def run(path=DEV, parent=ROOT/".runs"):
    rows = questions(path)
    installed = benchmark.request("tags", timeout=10).get("models", [])
    item = next((r for r in installed if r["name"] == tutor.QWEN), None)
    if item is None:
        raise RuntimeError("Run ollama pull "+tutor.QWEN)
    run_id = datetime.now().strftime("cards_%Y%m%d_%H%M%S_%f")
    output = parent / run_id
    output.mkdir(parents=True, exist_ok=False)
    print("Writing results to", output)
    warm = generate({"id":"warmup", "question":"Say hello."}, "plain")
    mem = benchmark.memory("qwen")
    models = {k:dict(tag=v, digest=item.get("digest"), median_s=None, vram_mib=mem,
                     metric="медиана ответа") for k,v in TITLES.items()}
    report = dict(run=run_id, study="grammar", status="partial", models=models, cases=[],
                  model_tag=tutor.QWEN, options=SETTINGS, warmup_s=warm["seconds"],
                  system=SYSTEM, questions_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    # Counterbalance generation order. The review page shuffles independently.
    order = [list(TITLES)[::1 if i % 2 == 0 else -1] for i in range(len(rows))]
    random.Random(42).shuffle(order)
    times = {key:[] for key in TITLES}
    try:
        for i, (row, variants) in enumerate(zip(rows, order), 1):
            case = dict(number=i, item_id=row["id"], task="grammar", source=row["question"],
                        reference=row["check"], note="Check every factual claim and reading.",
                        topic=row["topic"], card=tutor.GRAMMAR[row["topic"]][2],
                        generation_order=variants, answers=[])
            for variant in variants:
                result = generate(row, variant)
                case["answers"].append(result)
                times[variant].append(result["seconds"])
            report["cases"].append(case)
            print(f"{i}/{len(rows)} pairs", flush=True)
        for key in TITLES:
            models[key]["median_s"] = round(median(times[key]), 4)
        report["status"] = "complete"
    finally:
        if report["status"] != "complete":
            for entry in models.values():
                entry["error"] = "Incomplete run. Do not use this for model selection."
        benchmark.write_report(output, report)
    print("Open", output/"review.html")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", type=Path, default=DEV)
    args = parser.parse_args()
    try:
        run(args.questions)
    except (RuntimeError, ValueError, OSError) as exc:
        raise SystemExit(str(exc)) from exc
