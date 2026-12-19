"""Match HOSQ timing and allocation samples from two builds."""

import csv
import hashlib
import json
import math
import shutil
from html import escape
from collections import defaultdict
from pathlib import Path
from statistics import geometric_mean, median

from heap.collect import MODELS, OPERATIONS, check_rows
from heap_report import summarize


def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def allocations(samples, cases):
    result = {}
    for case in cases:
        entries = summarize(r for r in samples if r["case"] == case)
        result.update({(case, *key): value for key, value in entries.items()})
    return result


def reuse_times(report, samples, reps):
    expected = {(build, r["case"], r["format"], r["library"], r["seed"], str(i)):
                (r["wire_fingerprint"], r["input_bytes"])
                for r in samples if r["operation"] == "read-reuse"
                for build in ("before", "after") for i in range(reps)}
    groups = defaultdict(lambda: defaultdict(list))
    for row in rows(report / "reuse.csv"):
        key = tuple(row[k] for k in ("build", "case", "format", "library", "seed", "repetition"))
        wire = row["wire_fingerprint"]
        if expected.pop(key, None) != (wire, row["input_bytes"]):
            raise ValueError(f"Unknown, duplicate or mismatched reuse timing {key}")
        cpu = float(row["cpu_us"])
        if int(row["iterations"]) < 1 or not 0 < cpu < math.inf:
            raise ValueError(f"Invalid reuse timing {key}")
        groups[key[:4]][wire].append(cpu)
    if expected:
        raise ValueError(f"Missing reuse timings, starting with {next(iter(expected))}")
    times = {"before": {}, "after": {}}
    for (build, case, fmt, model), wires in groups.items():
        times[build][case, fmt, model, "read-reuse"] = median(median(v) for v in wires.values())
    return times


def fresh_times(report):
    hosq, peers = {}, {}
    for r in rows(report / "summary.csv"):
        if r["median_cpu_us"] == "N/A":
            continue
        model = r["library"]
        if model not in MODELS and model.startswith("hosq"):
            continue
        key = r["case"], r["format"], model, r["operation"]
        group = hosq if model in MODELS else peers
        t = float(r["median_cpu_us"])
        if key in group or not 0 < t < math.inf:
            raise ValueError(f"Invalid or duplicate median {key} in {report}")
        group[key] = t
    return hosq, peers


def percent(ratio):
    delta = (ratio - 1) * 100
    return f"{delta:+.1f}%" if abs(delta) >= 0.05 else "0.0%"


def change(before, after, keys):
    return percent(geometric_mean(after[k] / before[k] for k in keys))


def format_changes(before, after, formats, cases):
    groups = "".join(f'<th scope="colgroup" colspan="{len(MODELS)}">{label}</th>'
                     for label in OPERATIONS.values())
    labels = "".join(f'<th scope="col">{v}</th>' for v in MODELS.values()) * len(OPERATIONS)
    body = []
    for fmt, name in formats.items():
        cells = []
        for op in OPERATIONS:
            for model in MODELS:
                keys = [(case, fmt, model, op) for case in cases]
                cells.append(f"<td>{change(before, after, keys)}</td>")
        body.append(f'<tr><th scope="row">{name}</th>{"".join(cells)}</tr>')
    return f"""<h3 id="cpu-by-format">CPU time by format</h3>
<p>Each cell gives equal weight to all {len(cases)} workloads. Negative values mean the new build took less CPU time.</p>
<div class="table-scroll" role="region" tabindex="0" aria-label="Change in CPU time by format and operation">
<table class="summary-matrix"><thead><tr><th scope="col" rowspan="2">Format</th>{groups}</tr>
<tr>{labels}</tr></thead><tbody>{"".join(body)}</tbody></table></div>"""


def publish(before, report, site, formats, cases, seeds, reps, samples):
    # Only timings with a matching allocation sample enter the comparison.
    samples = [r for r in samples if r["operation"] in OPERATIONS]
    if not samples:
        raise ValueError("Paired reports require heap measurements in both builds")
    old = rows(before / "heap.csv")
    for fmt in formats:
        for seed in range(seeds):
            name = f"{fmt}-{seed}.json"
            run = json.loads((before / "raw" / name).read_text())
            if run["benchmarks"][0]["repetitions"] != reps:
                raise ValueError(f"Different repetition counts in {name}")
    check_rows(old, before / "raw", formats, cases, seeds)
    check_rows(old, report / "raw", formats, cases, seeds)
    pre, post = allocations(old, cases), allocations(samples, cases)
    a, x = fresh_times(before)
    b, y = fresh_times(report)
    if a.keys() != b.keys() or x.keys() != y.keys() or not x:
        raise ValueError("Different timing coverage between builds")
    fresh = change(a, b, a)
    drift = change(x, y, x)
    fresh_count = len(a)
    reuse = reuse_times(report, samples, reps)
    a.update(reuse["before"])
    b.update(reuse["after"])
    if not a.keys() == b.keys() == pre.keys() == post.keys():
        raise ValueError("Different timing and allocation coverage")
    with (site / "data/build-comparison.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["case", "format", "library", "operation", "before_cpu_us", "after_cpu_us",
                         "before_calls", "after_calls", "before_requested_bytes", "after_requested_bytes"])
        for k in sorted(pre):
            writer.writerow([*k, a[k], b[k], pre[k][0], post[k][0], pre[k][1], post[k][1]])
    shutil.copyfile(report / "reuse.csv", site / "data/reuse.csv")
    lines = []
    for op, title in OPERATIONS.items():
        for model, name in MODELS.items():
            keys = [k for k in pre if k[2:] == (model, op)]
            elapsed = change(a, b, keys)
            values = [f"{sum(stats[k][i] for k in keys):,}" for i in (0, 1) for stats in (pre, post)]
            cells = "".join(f"<td>{v}</td>" for v in values)
            lines.append(f'<tr><th scope="row">{name} · {title.lower()}</th><td>{elapsed}</td>{cells}</tr>')
    count = len(reuse["after"])
    return f"""<details class="study" id="revision" open><summary>Before and after · CPU time and heap allocations</summary>
<p>Each row covers {len(formats)} formats × {len(cases)} workloads with default validation. CPU change uses the geometric mean of after/before times. Negative values mean less time. Calls and bytes sum the workload medians.</p>
<div class="table-scroll" role="region" tabindex="0" aria-label="Changes in default HOSQ CPU time and allocation requests">
<table class="input-study"><thead><tr><th scope="col" rowspan="2">Operation</th><th scope="col" rowspan="2">CPU time</th><th scope="colgroup" colspan="2">Calls</th><th scope="colgroup" colspan="2">Bytes requested</th></tr>
<tr><th scope="col">Before</th><th scope="col">After</th><th scope="col">Before</th><th scope="col">After</th></tr></thead><tbody>{''.join(lines)}</tbody></table></div>
<p>Across all {fresh_count} fresh reads and writes, CPU time changed by {fresh}. The {len(x)} other library comparisons changed by {drift} in aggregate, so small shifts can reflect run-to-run variation.</p>
{format_changes(a, b, formats, cases)}
<p>For the {count} reuse comparisons we alternated builds by format and seed. Each iteration calls <code>reset()</code>, copies the same input with <code>assign()</code>, then parses it. The timer excludes the initial read, final verification and destruction. The <a href="#heap">allocation probe</a> runs separately.</p>
<p><a href="data/build-comparison.csv" download>All {len(a)} comparisons (CSV)</a> · <a href="data/reuse.csv" download>{count * 2 * reps * seeds:,} reuse samples (CSV)</a></p></details>"""


def compiler_table(records, modes, heading, rounds):
    if rounds < 3 or rounds % 3 or len(records) != 2 * rounds * len(modes):
        raise ValueError(f"Unexpected compiler measurement count for {heading}")
    lines = []
    for mode, label in modes.items():
        groups = [[r for r in records if r["mode"] == mode and r["build"] == build]
                  for build in ("base", "head")]
        if (any(sorted(int(r["round"]) for r in group) != list(range(rounds)) for group in groups) or
                len({r["options"] for group in groups for r in group}) != 1):
            raise ValueError(f"Unmatched compiler flags or rounds for {mode}")

        def pair(key):
            values = [[float(r[key]) for r in group] for group in groups]
            if any(not 0 < v < math.inf for group in values for v in group):
                raise ValueError(f"Invalid compiler statistic {key}")
            return [median(group) for group in values]

        cells = []
        for clock in ("wall_s", "cpu_s"):
            first, last = pair(clock)
            cells += [f"{first:.2f}", f"{last:.2f}", percent(last / first)]
        cells += [f"{v / 2**20:.0f}" for v in pair("peak_rss_bytes")]
        cells += [f"{v / 2**20:.2f}" for v in pair("object_bytes")] if mode != "syntax" else ["—", "—"]
        data = "".join(f"<td>{v}</td>" for v in cells)
        lines.append(f'<tr><th scope="row">{label}</th>{data}</tr>')
    return f"""<div class="table-scroll" tabindex="0" role="region" aria-label="Compile time, peak compiler memory and object size">
<table class="input-study"><thead><tr><th scope="col" rowspan="2">{heading}</th><th scope="colgroup" colspan="3">Wall time (s)</th><th scope="colgroup" colspan="3">CPU time (s)</th><th scope="colgroup" colspan="2">Peak RSS (MiB)</th><th scope="colgroup" colspan="2">Object (MiB)</th></tr>
<tr><th scope="col">Before</th><th scope="col">After</th><th scope="col">Change</th><th scope="col">Before</th><th scope="col">After</th><th scope="col">Change</th><th scope="col">Before</th><th scope="col">After</th><th scope="col">Before</th><th scope="col">After</th></tr></thead>
<tbody>{''.join(lines)}</tbody></table></div>
"""


def compiler(report, site):
    source = report / "compile.csv"
    if not source.exists():
        return ""
    records = rows(source)
    modes = {"syntax": "Syntax only", "plain": "-O0", "debug": "-O0 -g", "release": "-O3 -DNDEBUG"}
    rounds = len({r["round"] for r in records})
    if ({r["source"] for r in records} != {"decode_schema.cc"} or
            len({(r["sha256"], r["compiler"]) for r in records}) != 1):
        raise ValueError("Expected paired runs of the same schema and compiler")
    for build in ("base", "head"):
        if len({r["headers_sha256"] for r in records if r["build"] == build}) != 1:
            raise ValueError(f"Header tree changed within {build}")
    schema_table = compiler_table(records, modes, "Flags", rounds)
    formats = {"json": "JSON", "msgpack": "MessagePack", "cbor": "CBOR", "bson": "BSON",
               "flexbuffers": "FlexBuffers", "toml": "TOML", "yaml": "YAML"}
    sweep = report / "compile-formats.csv"
    per_format = ""
    if sweep.exists():
        extra = rows(sweep)

        def revisions(data):
            return {(r["build"], r["headers_sha256"], r["compiler"]) for r in data}

        if (revisions(extra) != revisions(records) or len({r["sha256"] for r in extra}) != 1 or
                any(r["source"] != "round_trip.cc" or
                    f"-DHOSQ_BENCH_FORMAT={r['mode']}" not in r["options"].split() or
                    "-O3" not in r["options"].split() for r in extra)):
            raise ValueError("Format compilation uses different sources, flags or builds")
        example = Path(__file__).resolve().parents[1] / "studies/compile_time/round_trip.cc"
        if hashlib.sha256(example.read_bytes()).hexdigest() != extra[0]["sha256"]:
            raise ValueError("Example source does not match the compiler measurements")
        shutil.copyfile(example, site / "data/round_trip.cc")
        per_format = f"""<h3>Compile one reader and writer</h3>
<p>Each row compiles a separate C++20 translation unit at <code>-O3 -DNDEBUG</code>. The same three-field <code>User</code> schema reads a name, a list of roles and an active flag that defaults to true, then writes the document in the same format. Times exclude linking and execution.</p>
{compiler_table(extra, formats, "Format", rounds)}
<p><a href="data/compile-formats.csv" download>Download {len(extra)} compiler runs, flags and hashes (CSV)</a> · <a href="data/round_trip.cc" download>Example source (C++)</a></p>"""
        shutil.copyfile(sweep, site / "data/compile-formats.csv")
    shutil.copyfile(source, site / "data/compile.csv")
    return f"""<details class="study" id="compile" open><summary>Compile time and memory · C++20</summary>
<p>One translation unit instantiates five decoders for nested schemas. Each cell shows the median of {rounds} runs per build with {escape(records[0]["compiler"])}. Lower is better.</p>
<p>Wall time includes waiting for the CPU. Other work on the machine can affect it. CPU time adds the compiler’s user and system time. Both measurements exclude linking.</p>
{schema_table}
<p>We warmed the file cache with a syntax check for each build, then ran one compiler at a time, alternating the order by round. RSS measures compiler memory. The object size includes debug information under <code>-g</code>. Syntax checks emit no object file.</p>
<p><a href="data/compile.csv" download>Download {len(records)} compiler runs, flags and hashes (CSV)</a> · <a href="https://github.com/gen740/hosq-bench/blob/main/studies/compile_time/decode_schema.cc">Schema source</a></p>
{per_format}</details>"""
