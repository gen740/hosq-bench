"""Compare reset, input copy and parse in two builds using the fresh suite's fixtures."""

import argparse
import csv
import json
import os
import subprocess
import tempfile
from pathlib import Path


def measure(exe, out, reference, seed, repetitions, min_time, temporary):
    env = dict(os.environ, HOSQ_BENCH_SEED=seed)
    env.pop("HOSQ_BENCH_ORDER", None)
    # One argv per pair, independent of the build and output paths.
    with out.with_suffix(".log").open("w") as log:
        subprocess.run([exe.name, f"--benchmark_repetitions={repetitions}",
                        f"--benchmark_min_time={min_time}", "--benchmark_enable_random_interleaving=true",
                        "--benchmark_report_aggregates_only=false", "--benchmark_out_format=json",
                        f"--benchmark_out={temporary}"], executable=exe.resolve(), env=env,
                       stdout=log, stderr=subprocess.STDOUT,
                       check=True)
    temporary.replace(out)
    run = json.loads(out.read_text())
    context = run["context"]
    expected = {(key[5:], model, i) for key in reference if key.startswith("wire-")
                for model in ("hosq", "hosq-dom") for i in range(repetitions)}
    if context["seed"] != seed or not expected:
        raise ValueError(f"Unexpected seed or empty reference for {out}")
    for key, value in reference.items():
        if key.startswith(("wire-", "bytes-")) and value != context.get(key):
            raise ValueError(f"Different {key} for {out}")
    for row in run["benchmarks"]:
        if row.get("error_occurred"):
            raise ValueError(f"Benchmark error in {out}: {row}")
        if row["run_type"] != "iteration":
            continue
        case, operation, model = row["run_name"].split("/")
        index = row["repetition_index"]
        if (operation != "read-reuse" or row["time_unit"] != "us" or
                row["iterations"] <= 0 or not 0 < row["cpu_time"] < float("inf")):
            raise ValueError(f"Invalid timing in {out}: {row}")
        expected.remove((case, model, index))
        yield [case, model, seed, context["wire-" + case], context["bytes-" + case],
               index, row["iterations"], row["cpu_time"]]
    if expected:
        raise ValueError(f"Incomplete measurements in {out}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("report", type=Path, help="Completed fresh suite report")
    parser.add_argument("--min-time", required=True, help="Google Benchmark duration, e.g. 0.005s")
    args = parser.parse_args()
    dest = args.report / "reuse"
    dest.mkdir(exist_ok=True)
    with (args.report / "summary.csv").open() as stream:
        formats = sorted({row["format"] for row in csv.DictReader(stream)})
    raw = args.report / "raw"
    seeds = range(len(list(raw.glob("json-*.json"))))
    if not formats or not seeds:
        parser.error("The report contains no fresh measurements")
    rows = []
    with tempfile.TemporaryDirectory(dir=dest) as scratch:
        temporary = Path(scratch) / "result.json"
        for seed in seeds:
            for i, fmt in enumerate(formats):
                base = json.loads((raw / f"{fmt}-{seed}.json").read_text())
                repetitions = base["benchmarks"][0]["repetitions"]
                order = [("before", args.before), ("after", args.after)]
                if (i + seed) % 2:
                    order.reverse()
                for build, path in order:
                    out = dest / f"{fmt}-{seed}-{build}.json"
                    for sample in measure(path / f"reuse_{fmt}", out, base["context"],
                                          str(seed), repetitions, args.min_time, temporary):
                        rows.append([build, fmt, *sample])
            print(f"Seed {seed} complete, {len(rows)} measurements", flush=True)
    with (args.report / "reuse.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["build", "format", "case", "library", "seed", "wire_fingerprint",
                         "input_bytes", "repetition", "iterations", "cpu_us"])
        writer.writerows(rows)


if __name__ == "__main__":
    main()
