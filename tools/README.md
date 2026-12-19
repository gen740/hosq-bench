# Benchmark reports

Run commands from the repository root. [report.py](report.py) collects
measurements and generates plots. [publish_docs.py](publish_docs.py)
embeds the results in [HTML templates](templates/). Running an individual
case leaves the published pages unchanged.

## Run the suite

Run setup once. The reporting script uses Python 3 with Matplotlib.

```sh
./setup.sh
./run all --build-only
build/bench/hosq_bench_json --benchmark_filter='^mixed-types/read-fresh/'
python3 tools/report.py build/bench /tmp/hosq-report --seeds 32 --repetitions 5
```

From a configured benchmark build, a controlled profile can also be run independently.

```sh
./run json/sparse-short
```

## Publish the results

To refresh the [benchmark pages](../docs/index.html), run
`tools/publish_docs.py` with the report directory, measurement platform and
the minimum time used for that run. Use Python with Matplotlib installed.
The report reads the case list from [inputs.sha256](../support/inputs.sha256). The publisher needs
the generated inputs for the document examples.

```sh
python3 tools/report.py build/bench ./build/bench-report --seeds 7 --repetitions 3 --min-time=0.005s
export HOSQ_BENCH_READ_DIR="$PWD/build/bench/read"
python3 tools/publish_docs.py ./build/bench-report --platform "macOS arm64" --min-time=0.005s
```

For the ARM64 and x86-64 switch, generate one complete report per host
and follow [two-platform publication](../studies/json_dom/README.md#two-platform-publication).
The selected architecture applies to both operations and all workload pages.

The [revision history](../docs/history.html) keeps earlier paired comparisons
separate from the latest cross-library run. Regenerating the overview preserves
that page. Include the measured HOSQ revision in `--platform`. To reproduce
the pinned build, start with `./setup.sh --pinned suite heap`.

## JSON lookup and memory

The optional lookup report measures access to an existing JSON DOM separately
from serialization. Run this after the timing suite and before publishing.

```sh
./setup.sh hosq_bench_dom
build/bench/hosq_bench_dom --benchmark_repetitions=5 --benchmark_min_time=0.10s \
  --benchmark_enable_random_interleaving=true --benchmark_out_format=json \
  --benchmark_out=./build/bench-report/lookup.json
```

If the report also includes a separate [JSON memory probe](../docs/data/json-heap.csv),
the publisher checks all five models for every workload and seed. It matches
the input sizes, HOSQ call counts and requested bytes against the fresh reads in
`heap.csv`. It reports live bytes at the end of parsing and the high-water mark
during parsing. The C++ allocation counter below only measures calls and total
requested bytes.

## Include heap measurements

After completing the timing run, use the same checkout, build configuration
and fixture directory for a separate allocation run. Publish the report
after collecting the allocation samples.

```sh
cmake --build build/bench --target heap
python3 studies/heap/collect.py build/bench ./build/bench-report
```

To count allocations when reusing the output string, run the same collector
a second time with `--reuse-output`. It writes `write-reuse.csv` next to
`heap.csv`. The warm-up prepares the document and fills the output once. The
probe counts `clear()` and a second `dump` with that same document and string.
Each call constructs a writer. FlexBuffers can reuse the document's scratch
blocks for pending values and key sorting. The probe compares both outputs
byte for byte after counting.
The extra samples appear in the allocation tables. The paired timing table
uses fresh writes only.

```sh
python3 studies/heap/collect.py build/bench ./build/bench-report --reuse-output
```

The collector matches each seed, wire fingerprint and input size against
the timing run. It writes `heap.csv` only after validating all samples.
The publisher automatically includes this CSV when present.

The heap binaries use the same case registrations with an alternate
[case adapter](../studies/heap/case.hh). They count calls and requested
bytes for global C++ allocations on the benchmark thread. The counters
include scalar, array and aligned allocations. They exclude the original
input, verification, allocator rounding, metadata and direct C allocations.
HOSQ uses the default validation policy for each format. Fresh reads
include the copy into a new document. A reused document is warmed up once
on the same input. The counter covers reset, assign and parse. The
result digest is checked outside the counter. The fresh-write allocation probe uses
a newly parsed document and a fresh output string. Verification runs on a
separate document so it cannot warm the measured writer's storage. In the
timing suite, each fresh write starts a new output string but uses the same
prepared model across iterations. Allocation counts include temporary
storage. A zero count on reuse still requires the capacity retained by the
document and, for repeated writes, the output string.

## Reading the report

The report retains the raw samples by format and seed, writes `summary.csv`,
and produces one histogram per case and operation. Each histogram observation
is the median CPU time in µs/document for a distinct wire input. Raw reports
contain wire fingerprints for identifying identical inputs across seeds.
Set `HOSQ_BENCH_SEED` to replay a seed with an individual executable.

The format matrix uses re-encoded inputs. For JSON this changes both key
order and whitespace. The report also runs a separate seven-document
JSON DOM comparison against yyjson with the same executable. It alternates
the original file (seed unset) and the compact shuffle (seed set, including
zero) in successive rounds, with both readers timed on identical bytes.
See `raw/json-inputs/` and the published `data/json-inputs.csv`. These
measurements stay out of the format aggregates.

The separate JSON lifecycle table is a dated experiment. Publishing the
suite reads its archived samples without mixing them into the CPU-time
matrix. The CSV identifies the two HOSQ revisions, the order in which their
object files were linked, the input layout, shuffle seed and round. Group
by case, mode and reader, then take the median of `elapsed_us` for rows with
`input=shuffle`. Original files and compact files in original key order are
included as controls.

## Read and write measurements

The [Document benchmarks](../studies/document/) measure fresh and reused DOMs over
all seven formats and isolate key and value order on three binary formats.
HOSQ typed reads copy the input into a fresh document and decode text
and sequences as `String` (string view) and `Array` (read-only span).
Glaze reads the same bytes into records with strings and vectors. Both
results are destroyed inside the read timer. During writes the prepared
document stays alive until encoding finishes.

For each case and seed, all readers receive identical wire bytes. The common
series are HOSQ typed, HOSQ DOM, Glaze typed, Glaze generic and the native
reference adapter. JSON also includes yyjson 0.12.0, which reads an immutable
DOM and writes from a prepared DOM. The format benchmark compiles both the
C++ adapters and `yyjson.c` with `-O3 -DNDEBUG`. Setup builds yyjson 0.12.0 and
simdjson 5.0.2 from pinned sources. Each simdjson read creates a fresh
parser and includes its copy of the unpadded input. The native JSON, TOML, YAML, MessagePack and CBOR readers
parse a fresh document tree on each iteration. The BSON and FlexBuffers
readers validate the bytes and return a view into the input. Their timings
include validation. Conversion to records for comparison happens before timing.
Glaze uses `glz::generic_u64` to preserve 64-bit integers.
Glaze 9.1.0 lacks direct generic BSON I/O and a FlexBuffers codec. These
entries appear as N/A. CBOR uses ordinary arrays for all adapters.

A write starts from prepared typed records or an already parsed dynamic
document and creates a fresh output buffer. The reference implementation
decodes writer output outside timing to verify all record values.
With no seed, the runner reads the verified `input.<format>` byte for byte.
With `HOSQ_BENCH_SEED`, the seven document workloads recursively shuffle
object keys in the canonical JSON and encode one shared wire input before
timing. The seven controlled profiles shuffle keys within each record. Values and array order are identical across seeds. Typed writers emit
their schema order. Some formats also order keys during serialization.

The five document shapes are generated by [workloads/fixtures.py](../support/workloads/fixtures.py).
Their JSON fixtures hold the expected values independently of all timed parsers.
Reads compare every decoded value with that document before timing. Write output
is decoded by the format-specific reference and compared with the same document.
The benchmark uses block-style YAML for the seven document inputs. Native writers start
with their parsed native model. libbson and FlatBuffers traverse their views
to build fresh wire output. On the controlled profiles the format-specific
writers start from typed records, except yyjson, which starts from its DOM.
The seven controlled input profiles are defined in [cases/](../support/cases/).

## UTF-8 validation

The typed comparison checks UTF-8 in both JSON readers. For TOML, YAML,
MessagePack, CBOR and BSON it uses `hosq-trusted` with
`ReaderOptions{.check_utf8 = false}` and the standard Glaze reader on valid text.
The default HOSQ reader is timed separately for validation cost
measurements. The policy is fixed per format before timing and never selects
the faster result per workload.

For DOM reads the matrix selects the UTF-8 policy per peer. yyjson and
toml++ reject malformed text. rapidyaml, msgpack-cxx, libcbor and FlatBuffers
accept our malformed text probes, so those columns use `hosq-dom-trusted`.
Glaze generic follows Glaze typed, including trusted TOML. libbson 1.30.3
rejects invalid keys but accepts invalid nested strings. The BSON read column
uses `libbson-utf8`, which also walks string values with `bson_utf8_validate`.
Workload pages include the original libbson time. libbson and FlatBuffers
return borrowed views while HOSQ builds an owned DOM.

The [DOM probes](../docs/data/dom-utf8-probes.csv) record
0 for rejection and 1 for acceptance. Each zero-based offset identifies the
byte replaced with `0xff` in a name or dictionary key. Offset −1 is the intact
input. The native and matched columns differ only for BSON.

For Glaze writes, both the typed and generic comparisons select the trusted
HOSQ writer. [Writer probes](../docs/data/writer-utf8-probes.csv)
test 5- and 4,096-byte keys and values with and without a malformed byte.
Glaze 9.1.0 preserved that byte in all 264 invalid cases, including strings
containing a quote. Benchmarks use
valid text only. The standard HOSQ writer is also measured for all formats.
The DOM fast paths can reuse previously validated text. [Profile writer probes](../docs/data/library-write-probes.csv)
also support trusted HOSQ output against rapidyaml, msgpack-cxx, libcbor,
libbson and FlatBuffers for the tested string values. The yyjson and toml++
comparisons retain default timings with a validation mismatch label.

[Encoding probes](../docs/data/utf8-probes.csv) record Glaze 9.1.0
and HOSQ behavior separately from timing. For each shuffled seed (0–6), we
replaced the first, middle or last byte of the first record's name in
`long-unicode` and the lexicographically first message key in `translation-map`
with `0xff`. The fingerprint identifies the original bytes. Both default
readers rejected these mutations in JSON. Only HOSQ rejected them in the
other five formats. This aligns UTF-8 work for the tested text paths without
implying identical semantics on all inputs. HOSQ copies input into its
document and Glaze reads directly. The translation dictionary uses
`MappingValue` in HOSQ and `std::map` in Glaze.

## Compare two fresh builds

Point both builds at the same fixtures. To alternate the two builds by
format and seed, include the earlier binary and report directories in the run.

```sh
python3 tools/report.py build/bench build/bench-report --before build/before build/before-report \
  --seeds 7 --repetitions 3 --min-time=0.005s
```

Each pair uses the same arguments. The runner checks the input fingerprints
and lengths, then writes a separate summary and raw measurements for each build.

## Time document reuse

To compare two configured HOSQ builds, point each one at the same fixture
directory. Build the optional reuse targets and supply a completed fresh report.

```sh
cmake --build build/before --target reuse
cmake --build build/bench --target reuse
python3 studies/reuse/compare.py build/before build/bench ./build/bench-report --min-time=0.005s
```

The two builds alternate order by format and seed. The runner checks the
input fingerprints and lengths against the fresh suite, uses its repetition
count and writes raw runs in `reuse/` and per-repetition times in `reuse.csv`.
Each iteration resets the warmed document, copies the input and parses it.
The timer excludes initial construction, result verification and final
destruction. The reuse executable uses the default HOSQ readers without
allocation counters.

To include the paired table, collect heap data in both reports, use the
same compiler, flags and minimum time for both runs, then pass
`--before-report ./build/before-report` to `tools/publish_docs.py`.
The publisher matches input fingerprints, sizes and repetition counts
and keeps the paired results separate from the fresh comparison matrix.

## Compare compiler resource usage

On macOS or Linux, use the same two include trees with the
[compile-time workload](../studies/compile_time/README.md).

```sh
python3 studies/compile_time/compare.py path/to/before/include path/to/after/include ./build/bench-report --compiler clang++
```

Pass one `--flag=-option` per extra common compiler option. This runner
checks each tree before and after timing and saves `compile.csv`. It uses
three alternating rounds for each set of flags, with one syntax check per
tree for warm-up. Keep other builds and timed programs idle during the run.

Add `--formats` to also compile [round_trip.cc](../studies/compile_time/round_trip.cc)
for each of the seven formats. Each translation unit includes the selected
reader and writer and instantiates the same three-field schema. The runner
warms the headers for each format, alternates the two builds for three
rounds at `-O3 -DNDEBUG`, and saves 42 measurements in `compile-formats.csv`.
Both compiler tables measure compilation only and exclude linking.

Repeat the same compiler command with `--append` to collect three more
rounds and reverse the starting order. The script checks the sources,
header trees, compiler, flags and previous rounds before it starts. The
HTML uses the median across all rounds for each build and workload. Keep
`--formats` consistent between batches.
