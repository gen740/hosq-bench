# HOSQ benchmarks

[Interactive results](https://gen740.github.io/hosq-bench/) · [HOSQ](https://github.com/gen740/hosq) · [Library documentation](https://gen740.github.io/hosq/)

Compare structured data reads and writes across seven formats. The suite builds
[HOSQ and the comparison libraries](support/dependencies.lock) from pinned sources.
The published reports describe the revisions and machines used for those runs.

Start with [JSON / station-window](json/station-window/). Each library's
`read_target` and `write_target` contain the timed loops. Compare
[bench_hosq.hh](json/station-window/bench_hosq.hh) and
[bench_glaze.hh](json/station-window/bench_glaze.hh) side by side.

- Read creates and destroys a fresh result in each iteration.
- Write starts with a prepared model and creates a fresh output buffer in each iteration.

[main.cc](json/station-window/main.cc) registers the benchmarks with
[Case](support/case.hh), which runs [sample checks](support/README.md#checking-results)
before timing. In `Case<NativeJson>`, nlohmann/json reads back a sample of
each writer’s output. The types in `suite.read<T>` and `suite.write<T>`
select the implementation being timed.

[JSON](json/) · [BSON](bson/) · [CBOR](cbor/) · [MessagePack](msgpack/) · [FlexBuffers](flexbuffers/) · [TOML](toml/) · [YAML](yaml/)

## Run benchmarks

Install Nix and Make. Setup builds [locked dependencies](support/dependencies.lock)
for the host CPU, prepares 98 inputs and builds the [HOSQ CLI](run.cc).

```sh
git clone https://github.com/gen740/hosq-bench.git
cd hosq-bench
./setup.sh
./run --help
./run --list
./run json/station-window
./run json/all
./run all
```

Use `--build-only` to compile without measuring. Both `./run` and `make`
call setup automatically and reuse the local build. No shell activation is needed.

Run `./setup.sh --clear` to remove downloaded sources, caches, build outputs
and generated links. It keeps your case inputs. Run `./setup.sh` to rebuild.

## Select a HOSQ checkout

The default build uses the revision in `support/dependencies.lock`. To measure
local changes, select a checkout once. Subsequent `make` and `./run` commands
reuse that selection until you switch back or clear the build.

```sh
./setup.sh --hosq ../hosq
./run json/service-config
./setup.sh --pinned
```

## Run one case

```sh
cd json/station-window   # from the repository root
make
./main
```

Edit `station-window.json` and run `./main` again. Keep the schema unchanged.
Git ignores local inputs. Move the file aside and run `make` to restore it.
A single case uses the local file. Suites use the verified inputs.

## Compare key order and UTF-8 validation

From the repository root, pass Google Benchmark flags after `--`.

```sh
./run json/station-window --order ordered -- --benchmark_filter='/read-fresh/hosq-dom'
./run json/station-window --seed 42 -- --benchmark_filter='/read-fresh/hosq-dom'
```

Each command runs the same DOM read with UTF-8 checks on (`hosq-dom`) and
off (`hosq-dom-trusted`). Without either setting the runner uses the file as
written. [Generate both layouts across all seven formats](support/README.md#key-order).

## Benchmark inputs

Each format runs the same 14 workloads. [Generate and verify all 98 inputs](support/README.md#benchmark-inputs)
or [browse compact and pretty JSON examples](reference/).

| Group | Cases | Examples |
|---|---:|---|
| [Document schemas](support/README.md#document-workloads) | 5 | Service configuration, orders, routes |
| [Geographic data](support/README.md#large-json-documents) | 2 | Polygons and city records |
| [Controlled profiles](support/README.md#controlled-profiles) | 7 | Array sizes, escaping, Unicode |

### Large JSON documents

[Natural Earth and GeoNames](support/README.md#large-json-documents) are the
sources for all seven formats. See the linked section for licenses and transformations.

## Results and studies

- [Median times](docs/data/summary.csv)
- [Run the suite, compare validation policies and publish results](tools/README.md)
- [Compare native DOM reads and allocations by format](native-dom/)
- [Measure lookup and aggregation on an existing DOM](dom/)
- [Field selection, parser reuse, JIT, compile time and revision comparisons](studies/README.md)
