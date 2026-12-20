# Native wire types and DOM reads

A serializer usually produces just one spelling for a value. A reader may
handle that spelling quickly but restart the whole document when a peer
sends a different legal representation. These inputs exercise that boundary
directly. Cases ending in `-tail` place one unusual value after a long,
ordinary prefix.

## Cases by format

Each directory pairs an input generator with a `read.hh` that registers
the reader and writer. For example, [CBOR inputs](cbor/fixtures.py) include
typed arrays that exercise the [CBOR reader](cbor/read.hh). FlexBuffers
uses the [official builder](flexbuffers/fixtures.cc) and adds a
[verification benchmark](flexbuffers/read.hh).

| Format | Cases | Inputs worth checking |
|---|---:|---|
| [FlexBuffers](flexbuffers/) | 21 | Natural Earth in three layouts, all nine fixed numeric vectors, typed vectors including keys, booleans and legacy strings, indirect numbers and blobs |
| [CBOR](cbor/) | 34 | All 21 supported RFC 8746 tags, nested typed arrays, half precision, undefined, transparent tags, indefinite arrays and maps, mixed integers and floating-point pairs |
| [BSON](bson/) | 10 | ObjectId, Decimal128, UTC time, logical timestamp, floating-point pairs and binary subtypes 0, 2 and 4 |
| [MessagePack](msgpack/) | 19 | All five fixed extension sizes, ext8/16/32, 32/64/96-bit timestamps, mixed integers and floating-point pairs |
| [JSON](json/) | 12 | String, number, boolean and null roots, escaped text and surrogate pairs |
| [TOML](toml/) | 17 | Date/time categories, literal and multiline strings, grouped digits, non-decimal integers, tables and arrays of tables |
| [YAML](yaml/) | 15 | Core tags, flow numbers, implicit pairs, aliases and block strings |

The 128 targeted inputs run by default. `--standard` adds the 98 prepared
inputs unchanged, including the ordinary FlexBuffers vector encoding.
Inputs are individual diagnostics. Avoid pooling them into a single score.

[main.cc](main.cc) loads the inputs. All formats share the
[fresh and reuse loops](benchmark.hh) and the [comparison script](compare.py).

## Compare two checkouts

Run from the hosq-bench root with Python 3.10+, a C++23 compiler and the
dependencies prepared by `./setup.sh`. Use a fresh output directory. Both
arguments point to HOSQ checkouts containing `include/hosq`.

```sh
./setup.sh
python3 native-dom/compare.py \
  --before .deps/src/hosq --after ../hosq \
  --standard --require-zero-reuse --require-flex-win --output build/native-dom
```

The example uses the pinned HOSQ as the baseline. Set `CXX` and `CXXFLAGS`
to match the target machine. The script compiles the same reader against both
trees, generates the inputs once and alternates process order. It does not
change the selected checkout or the published reports.

To reproduce the change in [HOSQ #61](https://github.com/gen740/hosq/pull/61),
use its base revision for the earlier headers and the pinned checkout for the
candidate. Run the setup step above first. The example assumes the sibling
HOSQ clone has the base commit.

```sh
mkdir -p build/hosq-before
git -C ../hosq archive c79f927a2ff952f2bf1ca8ad1428af4c76adb9ed include | tar -x -C build/hosq-before
python3 native-dom/compare.py \
  --before build/hosq-before --after .deps/src/hosq \
  --standard --require-zero-reuse --require-flex-win --output build/native-dom-61
```

## Read the results

- `summary.csv` gives median CPU microseconds per read, the median of paired
  percentage changes, faster rounds and C++ heap calls and requested bytes.
  Negative changes mean faster reads. Each process contributes the median
  of five randomized repetitions. Defaults are four paired rounds and
  `--min-time 0.01` seconds per repetition.
- Fresh reads include construction, `assign`, parsing and destruction. Reuse
  starts with a warmed document and includes `reset`, `assign` and parsing.
  The allocation counters measure one separate read of each kind using
  [the shared C++ allocation counter](../studies/heap/counter.cc).
- Each process retains raw Google Benchmark JSON, a log and a check CSV.
  Checks compare wire size, input and re-encoded output fingerprints across
  revisions and across fresh and reused reads. The script fails on missing
  samples, changes in those checks, greater reuse allocations or a median
  paired slowdown above `--max-slowdown` (25 percent by default).
  `--require-zero-reuse` fails on any allocation during a warmed read. Repeat
  measurements on an idle machine before attributing a small change to code.
- For Natural Earth the FlatBuffers builder changes just the representation
  of 60,636 coordinate pairs. All three must give the same re-encoded DOM.
  `verify-root` runs the official `VerifyBuffer` and `GetRoot` on identical
  bytes. It returns a view. HOSQ copies the input and builds an editable DOM.
  The default reader validates UTF-8. The extra `trusted` rows disable that
  check. Pass `--require-flex-win` to require that fresh default HOSQ reads
  beat verification plus root access on all three layouts.
