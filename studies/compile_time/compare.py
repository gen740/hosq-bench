"""Compile the same C++20 workload against two header trees, one process at a time."""

import argparse
import csv
import hashlib
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MODES = {"syntax": ["-O0", "-fsyntax-only"], "debug": ["-O0", "-g"],
         "plain": ["-O0"], "release": ["-O3", "-DNDEBUG"]}
FORMATS = ("json", "msgpack", "cbor", "bson", "flexbuffers", "toml", "yaml")
SOURCE = Path(__file__).resolve().with_name("decode_schema.cc")
FIELDS = ["source", "sha256", "compiler", "options", "mode", "build", "headers_sha256",
          "round", "wall_s", "cpu_s", "peak_rss_bytes", "object_bytes"]


def header_hash(folder):
    result = hashlib.sha256()
    for header in sorted((folder / "hosq").rglob("*.hh")):
        result.update(header.relative_to(folder).as_posix().encode() + b"\0")
        result.update(hashlib.sha256(header.read_bytes()).digest())
    return result.hexdigest()


def measure(compiler, options, tree, mode, obj, source):
    command = [compiler, *options, "-I" + str(tree), *MODES[mode], str(source)]
    if mode != "syntax":
        command += ["-c", "-o", str(obj)]
    env = os.environ.copy()
    start = time.perf_counter()
    pid = os.posix_spawn(compiler, command, env)
    _, status, usage = os.wait4(pid, 0)
    wall = time.perf_counter() - start
    if status:
        raise subprocess.CalledProcessError(os.waitstatus_to_exitcode(status), command)
    peak = usage.ru_maxrss * (1024 if sys.platform == "linux" else 1)
    size = obj.stat().st_size if mode != "syntax" else ""
    return [f"{wall:.6f}", f"{usage.ru_utime + usage.ru_stime:.6f}", peak, size]


def previous_rounds(path, info, flags, hashes):
    with path.open() as stream:
        reader = csv.reader(stream)
        if next(reader, None) != FIELDS:
            raise ValueError(f"Unknown compiler report layout in {path}")
        records = list(reader)
    rounds = len(records) // (len(flags) * len(hashes))
    expected = {(*info, options, mode, build, digest, str(n))
                for mode, options in flags.items() for build, digest in hashes.items()
                for n in range(rounds)}
    if (not rounds or len(records) != len(expected) or
            any(len(r) != len(FIELDS) for r in records) or
            {tuple(r[:8]) for r in records} != expected):
        raise ValueError(f"Incomplete or incompatible compiler measurements in {path}")
    return records, rounds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path, help="Baseline include directory")
    parser.add_argument("after", type=Path, help="New include directory")
    parser.add_argument("report", type=Path)
    parser.add_argument("--compiler", default="c++")
    parser.add_argument("--flag", action="append", default=[], help="Extra common option, e.g. --flag=-march=native")
    parser.add_argument("--formats", action="store_true",
                        help="Also compile a complete read and write example for each format at -O3")
    parser.add_argument("--append", action="store_true",
                        help="Add three paired rounds to matching compiler reports")
    args = parser.parse_args()
    compiler = shutil.which(args.compiler)
    if not compiler or sys.platform not in ("darwin", "linux"):
        parser.error("Use an installed C++ compiler on macOS or Linux")
    trees = {"base": args.before.resolve(), "head": args.after.resolve()}
    for tree in trees.values():
        if not (tree / "hosq/hosq.hh").is_file():
            parser.error(f"Missing HOSQ headers in {tree}")
    hashes = {name: header_hash(tree) for name, tree in trees.items()}
    version = subprocess.check_output([compiler, "--version"], text=True).splitlines()[0]
    runs = [(SOURCE, "compile.csv", [(mode, mode, []) for mode in MODES])]
    if args.formats:
        formats = [(fmt, "release", [f"-DHOSQ_BENCH_FORMAT={fmt}"]) for fmt in FORMATS]
        runs.append((SOURCE.with_name("round_trip.cc"), "compile-formats.csv", formats))
    if args.append and args.formats != (args.report / "compile-formats.csv").exists():
        parser.error("Use the same --formats setting as the first run")
    batch = {}
    for source, name, workloads in runs:
        info = [source.name, hashlib.sha256(source.read_bytes()).hexdigest(), version]
        flags = {label: shlex.join(["-std=c++20", *args.flag, *extra, *MODES[mode]])
                 for label, mode, extra in workloads}
        data, start = previous_rounds(args.report / name, info, flags, hashes) if args.append else ([], 0)
        batch[name] = info, flags, data, start
    if len({start for _, _, _, start in batch.values()}) != 1:
        parser.error("The two compiler reports have different numbers of rounds")
    with tempfile.TemporaryDirectory() as tmp:
        # Equal length paths keep absolute path lengths out of size comparisons.
        for build, tree in trees.items():
            (Path(tmp) / build).symlink_to(tree, target_is_directory=True)
        for source, name, workloads in runs:
            info, flags, data, start = batch[name]
            for i, (label, mode, extra) in enumerate(workloads):
                options = ["-std=c++20", *args.flag, *extra]
                if i == 0 or extra:
                    for build in trees:
                        measure(compiler, options, Path(tmp) / build, "syntax", None, source)
                for n in range(start, start + 3):
                    order = ["base", "head"] if (i + n) % 2 == 0 else ["head", "base"]
                    for build in order:
                        result = measure(compiler, options, Path(tmp) / build, mode,
                                         Path(tmp) / "schema.o", source)
                        data.append([*info, flags[label], label, build, hashes[build], n, *result])
                print(f"Measured {source.name} ({label})", flush=True)
            if info[1] != hashlib.sha256(source.read_bytes()).hexdigest():
                raise RuntimeError("Source changed during the comparison")
    if any(hashes[k] != header_hash(v) for k, v in trees.items()):
        raise RuntimeError("HOSQ headers changed during the comparison")
    args.report.mkdir(exist_ok=True, parents=True)
    for name, (_, _, rows, _) in batch.items():
        with (args.report / name).open("w", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(FIELDS)
            writer.writerows(rows)


if __name__ == "__main__":
    main()
