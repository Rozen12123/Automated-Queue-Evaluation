"""V0.1-bootstrap: local input/output contract; no scientific evaluation yet."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def require_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value


def load_task(path):
    task = json.loads(path.read_text(encoding="utf-8-sig"))
    if task.get("schema_version") != "0.1":
        raise ValueError("Unsupported schema_version")
    require_text(task["cohort"]["name"], "cohort.name")
    for key, fields in (
        ("indicators", ("id", "question")),
        ("sources", ("id", "path")),
    ):
        items = task[key]
        if not isinstance(items, list) or (key == "indicators" and not items):
            raise ValueError(f"Invalid {key} list")
        ids = set()
        for item in items:
            for field in fields:
                require_text(item[field], f"{key}.{field}")
            if item["id"] in ids:
                raise ValueError(f"Duplicate {key} id: {item['id']}")
            ids.add(item["id"])
    return task


def inventory_source(source, base):
    record = {"source_id": source["id"], "path": source["path"],
              "access_status": "unavailable", "sha256": None, "bytes": None}
    path = base / source["path"]
    try:
        digest = hashlib.sha256()
        size = 0
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
                size += len(chunk)
        record.update(access_status="readable", sha256=digest.hexdigest(), bytes=size)
    except OSError as exc:
        record["error_type"] = type(exc).__name__
    return record


def build_report(config):
    task = load_task(config)
    sources = [inventory_source(s, config.parent) for s in task["sources"]]
    return {
        "schema_version": "0.1",
        "pipeline_version": "0.1-bootstrap",
        "run_mode": "schema_bootstrap",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "cohort": task["cohort"],
        "sources": sources,
        "results": [
            {
                "indicator_id": i["id"],
                "question": i["question"],
                "extracted_value": None,
                "assessment_status": "not_evaluated",
                "evidence": [],
                "verification_scope": None,
                "reason": "Extraction and assessment are not implemented in bootstrap."
            }
            for i in task["indicators"]
        ],
        "limitations": ["Local source inventory only; no scientific claims evaluated."]
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    report = build_report(args.config)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    # Do not overwrite an existing report.
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(f"Report saved: {args.out}")


if __name__ == "__main__":
    main()
