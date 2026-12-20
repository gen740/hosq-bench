"""Compare native DOM inputs on two HOSQ include trees, retaining each process."""

import argparse
import csv
import json
import math
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from runpy import run_path
from statistics import median

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def cases():
    # Load by path so the json directory never shadows Python's json module.
    for fmt in ("bson", "cbor", "json", "msgpack", "toml", "yaml"):
        generate = run_path(str(HERE / fmt / "fixtures.py"))["cases"]
        for name, wire in generate():
            yield fmt, name, wire


def compile_programs(args):
    deps = ROOT / ".deps"
    common = [
        *shlex.split(os.environ.get("CXX", "c++")),
        "-std=c++23",
        "-O3",
        "-DNDEBUG",
        *shlex.split(os.environ.get("CXXFLAGS", "")),
        "-isystem",
        deps / "src/flatbuffers/include",
    ]
    heap = ROOT / "studies/heap"
    commands = [[*common, HERE / "flexbuffers/fixtures.cc", "-o", args.output / "flex"]]
    for label in ("before", "after"):
        checkout = getattr(args, label)
        commands.append(
            [
                *common,
                "-DHOSQ_USE_FAST_FLOAT=1",
                "-DBENCHMARK_STATIC_DEFINE",
                "-I",
                checkout / "include",
                "-I",
                heap,
                "-isystem",
                deps / "install/include",
                HERE / "main.cc",
                heap / "counter.cc",
                deps / "install/lib/libbenchmark.a",
                "-pthread",
                "-o",
                args.output / label,
            ]
        )
    with (args.output / "build.log").open("w") as log:
        for cmd in commands:
            print(shlex.join(map(str, cmd)), file=log, flush=True)
            subprocess.run(cmd, check=True)


def prepare(out, standard):
    fixtures = out / "inputs"
    names = []
    for fmt, name, wire in cases():
        path = fixtures / fmt / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(wire)
        names.append(f"{fmt}/{name}")
    flex = fixtures / "flexbuffers"
    flex.mkdir(exist_ok=True)
    source = ROOT / "build/bench/read"
    subprocess.run(
        [out / "flex", source / "flexbuffers/natural-earth/input.flexbuffers", flex],
        check=True,
    )
    names.extend(f"flexbuffers/{file.name}" for file in sorted(flex.iterdir()))
    if standard:
        inputs = sorted(source.glob("*/*/input.*"))
        if len(inputs) != 98:
            raise ValueError("Run ./setup.sh to prepare all 98 standard inputs")
        for file in inputs:
            fmt, case = file.relative_to(source).parts[:2]
            name = f"{fmt}/standard-{case}"
            shutil.copyfile(file, fixtures / name)
            names.append(name)
    if len(names) != len(set(names)):
        raise ValueError("duplicate fixture name")
    manifest = fixtures / "manifest"
    manifest.write_text("".join(name + "\n" for name in sorted(names)))
    return manifest, set(names)


def expected(names):
    flex = {n for n in names if n.startswith("flexbuffers/earth-")}
    if len(flex) != 3:
        raise ValueError("Natural Earth requires three layouts")
    checks = {
        f"{n}/{mode}"
        for n in names | {n + "/trusted" for n in flex}
        for mode in ("fresh", "reuse")
    }
    return checks, checks | {n + "/verify-root" for n in flex}


def validate(path, names):
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    data = {r["name"]: r for r in rows}
    if len(data) != len(rows) or data.keys() != expected(names)[0]:
        raise ValueError(f"{path}: missing or duplicate checks")
    for k, row in data.items():
        if k.endswith("/reuse"):
            fresh = data[k.removesuffix("/reuse") + "/fresh"]
            if any(fresh[c] != row[c] for c in ("bytes", "input", "output")):
                raise ValueError(f"{k}: reset changed the result")
    earth = {r["output"] for k, r in data.items() if k.startswith("flexbuffers/earth-")}
    if len(earth) != 1:
        raise ValueError("the three FlexBuffers layouts decoded differently")
    return data


def samples(path, names, reps):
    times = {k: [] for k in expected(names)[1]}
    for row in json.loads(path.read_text())["benchmarks"]:
        if row.get("error_occurred") or row.get("skipped"):
            raise ValueError(f"{path}: failed benchmark {row['name']}")
        if row["run_type"] == "iteration":
            us = (
                row["cpu_time"]
                * {"ns": 0.001, "us": 1, "ms": 1000, "s": 1e6}[row["time_unit"]]
            )
            if not math.isfinite(us) or us <= 0:
                raise ValueError(f"{path}: invalid sample")
            times[row["run_name"]].append(us)
    if any(len(values) != reps for values in times.values()):
        raise ValueError(f"{path}: incomplete timing samples")
    return {k: median(v) for k, v in times.items()}


def run(args, manifest, names):
    checks = {}
    timings = {"before": [], "after": []}
    for i in range(args.rounds):
        for label in ("after", "before") if i % 2 else ("before", "after"):
            prefix = args.output / f"{label}-{i}"
            raw = prefix.with_suffix(".json")
            csv_path = prefix.with_suffix(".csv")
            print(prefix, flush=True)
            with prefix.with_suffix(".log").open("w") as log:
                subprocess.run(
                    [
                        args.output / label,
                        manifest,
                        csv_path,
                        "--benchmark_enable_random_interleaving=true",
                        f"--benchmark_min_time={args.min_time}s",
                        f"--benchmark_repetitions={args.repetitions}",
                        "--benchmark_out_format=json",
                        f"--benchmark_out={raw}",
                    ],
                    stdout=log,
                    check=True,
                )
            result = validate(csv_path, names)
            if result != checks.setdefault(label, result):
                raise ValueError(
                    f"{prefix}: results or allocations changed across runs"
                )
            timings[label].append(samples(raw, names, args.repetitions))
    for k, row in checks["before"].items():
        if any(row[c] != checks["after"][k][c] for c in ("bytes", "input", "output")):
            raise ValueError(f"{k}: input or output mismatch")
    return checks, timings


def report(args, checks, timings):
    failures = []
    with (args.output / "summary.csv").open("w") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "name",
                "before_us",
                "after_us",
                "paired_change_pct",
                "wins",
                "calls_before",
                "calls_after",
                "bytes_before",
                "bytes_after",
            ]
        )
        for k in sorted(timings["before"][0]):
            old = [r[k] for r in timings["before"]]
            new = [r[k] for r in timings["after"]]
            ratios = [b / a for a, b in zip(old, new, strict=True)]
            change = 100 * (median(ratios) - 1)
            values = (
                [
                    checks[label][k][c]
                    for c in ("calls", "requested")
                    for label in ("before", "after")
                ]
                if k in checks["before"]
                else [""] * 4
            )
            writer.writerow(
                [
                    k,
                    median(old),
                    median(new),
                    change,
                    sum(r < 1 for r in ratios),
                    *values,
                ]
            )
            if k.endswith("/verify-root"):
                fresh = k.removesuffix("/verify-root") + "/fresh"
                reference = median(new)
                dom = median(row[fresh] for row in timings["after"])
                print(
                    f"{fresh} {dom:.2f} us, verify + root {reference:.2f} us, {reference / dom:.2f}x"
                )
                if args.require_flex_win and dom >= reference:
                    failures.append(f"{fresh} slower than verify + root")
            elif change > args.max_slowdown:
                failures.append(f"{k} {change:+.1f}%")
            if k.endswith("/reuse"):
                if args.require_zero_reuse and (int(values[1]) or int(values[3])):
                    failures.append(f"{k} allocated during reuse")
                elif int(values[1]) > int(values[0]) or int(values[3]) > int(values[2]):
                    failures.append(f"{k} increased reuse allocations")
    if failures:
        sys.exit("\n".join(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "after", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument(
        "--min-time", type=float, default=0.01, help="seconds per repetition"
    )
    parser.add_argument(
        "--max-slowdown",
        type=float,
        default=25.0,
        help="fail above this median paired percent increase",
    )
    parser.add_argument(
        "--standard", action="store_true", help="also measure all 98 unmodified inputs"
    )
    parser.add_argument(
        "--require-flex-win",
        action="store_true",
        help="require faster fresh DOM on each Natural Earth layout",
    )
    parser.add_argument(
        "--require-zero-reuse",
        action="store_true",
        help="fail if the candidate allocates on any warmed read",
    )
    args = parser.parse_args()
    if (
        not math.isfinite(args.min_time)
        or min(args.rounds, args.repetitions, args.min_time) <= 0
    ):
        parser.error("rounds, repetitions and min-time must be positive")
    if not math.isfinite(args.max_slowdown) or args.max_slowdown < 0:
        parser.error("max-slowdown must be finite and non-negative")
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    compile_programs(args)
    manifest, names = prepare(args.output, args.standard)
    report(args, *run(args, manifest, names))


if __name__ == "__main__":
    main()
