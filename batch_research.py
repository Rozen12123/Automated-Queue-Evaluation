"""Bounded multi-document evidence extraction using the existing local model client.

No scientific quality scoring. Unknown is distinct from incomplete coverage.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

from research import MODEL, ENDPOINT, read_framework, extract, verify, write_report


def read_pages(paths):
    pages, sources = [], []
    for n, path in enumerate(paths, 1):
        sid = f"doc{n}"
        if path.suffix.lower() == ".pdf":
            import pymupdf
            with pymupdf.open(path) as doc:
                texts = [p.get_text() for p in doc]
        elif path.suffix.lower() == ".txt":
            texts = [path.read_text(encoding="utf-8-sig")]
        else:
            raise ValueError(f"Unsupported document type: {path.suffix}")
        if not texts:
            raise ValueError(f"No pages in {path.name}")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        sources.append({"source_id": sid, "file": path.name, "sha256": digest,
                        "pages": len(texts)})
        pages.extend({"source_id": sid, "page": i, "text": text}
                     for i, text in enumerate(texts, 1))
    return pages, sources


def make_chunks(pages, max_chars=4500, overlap=300):
    if not 0 <= overlap < max_chars:
        raise ValueError("Require 0 <= overlap < max_chars")
    chunks, blanks = [], []
    for page in pages:
        text = page["text"]
        if not text.strip():
            blanks.append({"source_id": page["source_id"], "page": page["page"]})
            continue
        start = 0
        while start < len(text):
            end = min(start + max_chars, len(text))
            chunks.append(dict(page, text=text[start:end], start=start, end=end))
            if end == len(text):
                break
            start = end - overlap
    # Pack smaller pieces while preventing duplicate source-page keys in a call.
    packs, current, size, keys = [], [], 0, set()
    for chunk in chunks:
        key = (chunk["source_id"], chunk["page"])
        if current and (size + len(chunk["text"]) > max_chars or key in keys):
            packs.append(current)
            current, size, keys = [], 0, set()
        current.append(chunk)
        size += len(chunk["text"])
        keys.add(key)
    if current:
        packs.append(current)
    return packs, blanks


def run_batches(indicators, pages, model=MODEL, batch_size=4, max_calls=80,
                max_chars=4500, call_model=extract):
    if not 1 <= batch_size <= 8 or max_calls < 1 or not 500 <= max_chars <= 6000:
        raise ValueError("Invalid batch size, call budget or chunk length")
    packs, blanks = make_chunks(pages, max_chars, min(300, max_chars // 3))
    groups = [indicators[i:i + batch_size] for i in range(0, len(indicators), batch_size)]
    planned = len(packs) * len(groups)
    if planned > max_calls:
        raise ValueError(f"Need {planned} calls, exceeds max_calls={max_calls}; "
                         "increase budget or select fewer indicators/documents")
    rows = {i["id"]: [] for i in indicators}
    failures = {i["id"]: [] for i in indicators}
    logs = []
    for pi, pack in enumerate(packs, 1):
        # Send only document text and original page identifiers.
        sent = [{k: p[k] for k in ("source_id", "page", "text")} for p in pack]
        for gi, group in enumerate(groups, 1):
            info = {"pack": pi, "group": gi, "indicator_ids": [i["id"] for i in group],
                    "chunks": [{k: p[k] for k in ("source_id", "page", "start", "end")}
                               for p in pack]}
            start = time.monotonic()
            try:
                response, metrics = call_model(group, sent, model)
                checked = verify(group, sent, response)
                for result in checked:
                    ident = result["indicator_id"]
                    if result["extraction_status"] == "reported":
                        evidence = result["evidence"]
                        original = next(p for p in pack if p["source_id"] == evidence["source_id"]
                                        and p["page"] == evidence["page"])
                        offset = original["start"] + original["text"].index(evidence["quote"])
                        evidence["char_start"] = offset
                        evidence["char_end"] = offset + len(evidence["quote"])
                        rows[ident].append({"value": result["value"], "evidence": evidence})
                    elif result["extraction_status"] != "unknown":
                        failures[ident].append({"pack": pi, "reason": "invalid_or_missing"})
                info.update(status="completed", metrics=metrics)
            except (ValueError, OSError, KeyError, TypeError) as exc:
                info.update(status="failed", error_type=type(exc).__name__)
                for indicator in group:
                    failures[indicator["id"]].append({"pack": pi, "reason": type(exc).__name__})
            info["wall_seconds"] = round(time.monotonic() - start, 3)
            logs.append(info)
            print(f"Pack {pi}/{len(packs)} group {gi}/{len(groups)}: {info['status']}", flush=True)
    results = []
    for i in indicators:
        ident = i["id"]
        unique = {}
        for item in rows[ident]:
            e = item["evidence"]
            key = (item["value"].strip(), e["source_id"], e["page"], e["char_start"], e["quote"])
            unique[key] = item
        candidates = list(unique.values())
        values = {c["value"].strip().casefold() for c in candidates}
        incomplete = bool(blanks or failures[ident]) or not packs
        if len(values) > 1:
            status, value, evidence = "needs_review", None, None
        elif candidates:
            status, value, evidence = "reported", candidates[0]["value"], candidates[0]["evidence"]
        else:
            status, value, evidence = ("incomplete" if incomplete else "unknown"), None, None
        results.append({"indicator_id": ident, "dimension": i["dimension"], "question": i["question"],
                        "value": value, "extraction_status": status, "evidence": evidence,
                        "candidates": candidates, "coverage_complete": not incomplete,
                        "failures": failures[ident], "assessment_status": "not_evaluated",
                        "verification_scope": "document text only; semantic review required"})
    return results, {"planned_calls": planned, "calls": logs, "blank_pages": blanks,
                     "packs": len(packs), "indicator_groups": len(groups)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--framework", type=Path, required=True)
    p.add_argument("--document", type=Path, nargs="+", required=True)
    p.add_argument("--cohort", required=True)
    p.add_argument("--rules", type=Path, required=True)
    p.add_argument("--ids", nargs="+", default=["all"])
    p.add_argument("--model", default=MODEL)
    p.add_argument("--batch-size", type=int, default=4)
    p.add_argument("--max-calls", type=int, default=80)
    p.add_argument("--max-chars", type=int, default=4500)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.out.suffix.lower() != ".json" or a.out.exists() or a.out.with_suffix(".xlsx").exists():
        p.error("Use a new .json output path")
    all_indicators, notes = read_framework(a.framework)
    selected = all_indicators if a.ids == ["all"] else [i for i in all_indicators if i["id"] in a.ids]
    if not selected or (a.ids != ["all"] and {i["id"] for i in selected} != set(a.ids)):
        p.error("Unknown or empty indicator selection")
    rules = json.loads(a.rules.read_text(encoding="utf-8-sig"))
    if not isinstance(rules, dict) or any(not isinstance(rules.get(i["id"]), str)
            or not rules[i["id"]].strip() for i in selected):
        p.error("Provide a nonempty extraction rule for every selected indicator")
    selected = [dict(i, extraction_rule=rules[i["id"]]) for i in selected]
    pages, sources = read_pages(a.document)
    results, metrics = run_batches(selected, pages, a.model, a.batch_size, a.max_calls, a.max_chars)
    report = {"pipeline_version": "0.2-batch-extraction", "cohort": a.cohort,
              "model": a.model, "endpoint": ENDPOINT, "sources": sources,
              "framework_indicator_count": len(all_indicators), "ignored_rows": notes,
              "extraction_rules": {i["id"]: rules[i["id"]] for i in selected},
              "metrics": metrics, "results": results,
              "limitations": ["No quality scoring or raw MS verification.",
                              "Exact quote provenance is not semantic entailment.",
                              "Different reported values may be complementary, not contradictory.",
                              "Unknown means not found by this extraction, not proven absent.",
                              "Candidate evidence and detailed coverage are in JSON; Excel is a summary."]}
    print(f"Saved {a.out} and {write_report(report, a.out)}")


if __name__ == "__main__":
    main()
