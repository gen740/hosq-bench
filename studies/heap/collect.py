"""Collect per-operation allocation data for the inputs in a completed timing run."""

import argparse
import csv
import io
import json
import subprocess
from pathlib import Path

FIELDS = ("format", "case", "seed", "wire_fingerprint", "input_bytes", "library", "operation",
          "calls", "requested_bytes")
OPERATIONS = {"read-fresh": "Fresh read", "read-reuse": "Read after reset", "write-fresh": "Fresh write"}
MODELS = {"hosq": "Typed", "hosq-dom": "DOM"}


def check_rows(rows, raw, formats, cases, seeds, operations=OPERATIONS):
    expected = {}
    for fmt in formats:
        for seed in range(seeds):
            context = json.loads((raw / f"{fmt}-{seed}.json").read_text())["context"]
            for case in cases:
                wire = context["wire-" + case], context["bytes-" + case]
                for model in MODELS:
                    for op in operations:
                        expected[fmt, case, str(seed), model, op] = wire
    for row in rows:
        key = tuple(row[k] for k in ("format", "case", "seed", "library", "operation"))
        if expected.pop(key, None) != (row["wire_fingerprint"], row["input_bytes"]):
            raise ValueError(f"Unknown, duplicate or mismatched allocation sample {key}")
        if int(row["calls"]) < 0 or int(row["requested_bytes"]) < 0:
            raise ValueError(f"Negative allocation count or size for {key}")
    if expected:
        raise ValueError(f"Missing allocation samples, starting with {next(iter(expected))}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--reuse-output", action="store_true",
                        help="Measure writing again after clearing a warmed output string")
    args = parser.parse_args()
    operations = ("write-reuse",) if args.reuse_output else OPERATIONS
    output = "write-reuse.csv" if args.reuse_output else "heap.csv"
    options = ["--reuse-output"] if args.reuse_output else []
    raw = args.report / "raw"
    seeds = len(list(raw.glob("json-*.json")))
    with (args.report / "summary.csv").open() as stream:
        pairs = {(row["format"], row["case"]) for row in csv.DictReader(stream)}
    if not pairs or not seeds:
        raise ValueError("Expected a complete tools/report.py run")
    formats = sorted({fmt for fmt, _ in pairs})
    cases = {case for _, case in pairs}
    rows = []
    for fmt in formats:
        for seed in range(seeds):
            data = subprocess.check_output([args.build / ("heap_" + fmt), str(seed), *options], text=True)
            for row in csv.DictReader(io.StringIO(data), fieldnames=FIELDS[1:]):
                rows.append({"format": fmt, **row})
    check_rows(rows, raw, formats, cases, seeds, operations)
    with (args.report / output).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Validated {len(rows)} allocation measurements against timing inputs")


if __name__ == "__main__":
    main()
