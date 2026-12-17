#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-}" in
  -h|--help)
    echo "Usage: ./setup.sh [--hosq PATH | --pinned] [target ... | -- command ... | --clear]"
    echo "  --clear  Remove dependencies, build outputs and generated links. Keep case inputs."
    exit 0
    ;;
  --clear)
    if (( $# != 1 )); then
      echo "Run --clear on its own." >&2
      exit 2
    fi
    if [[ -L build ]]; then
      echo "Refusing to clear through a symlinked build directory." >&2
      exit 1
    fi
    remove_link() {
      if [[ -L "$1" && $(readlink "$1") == "$2" ]]; then
        rm -- "$1"
      fi
    }
    remove_link run build/bench/run
    remove_link dom/main ../build/bench/hosq_bench_dom
    for dir in */*; do
      [[ -d "$dir" && ! -L "$dir" && ! -L "${dir%/*}" ]] || continue
      format=${dir%/*}
      name=${dir##*/}
      remove_link "$dir/main" "../../build/bench/${format##*/}_${name//-/_}"
    done
    rm -rf -- .deps build/bench
    echo "Benchmark build and dependencies cleared. Case inputs preserved."
    exit 0
    ;;
esac

if [[ -z ${HOSQ_BENCH_TOOLS:-} ]]; then
  exec nix develop .#default -c bash ./setup.sh "$@"
fi

export HOSQ_BENCH_ROOT="$PWD"
export HOSQ_BENCH_DEPS="$HOSQ_BENCH_ROOT/.deps"
export CMAKE_PREFIX_PATH="$HOSQ_BENCH_DEPS/install${CMAKE_PREFIX_PATH:+:$CMAKE_PREFIX_PATH}"
export PKG_CONFIG_PATH="$HOSQ_BENCH_DEPS/install/lib/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
export YYJSON_SOURCE="$HOSQ_BENCH_DEPS/src/yyjson/src/yyjson.c"
export GLAZE_SOURCE_DIR="$HOSQ_BENCH_DEPS/src/glaze"
export HOSQ_BENCH_READ_DIR="$HOSQ_BENCH_ROOT/build/bench/read"
# The Nix compiler wrapper normally strips native CPU selection for reproducible packages.
unset NIX_ENFORCE_NO_NATIVE
case "$(uname -m)" in
  arm64|aarch64) arch=-mcpu ;;
  x86_64) arch=-march ;;
  *) echo "Unsupported CPU architecture" >&2; exit 1 ;;
esac
cpu=$(clang "$arch=native" -### -E -x c /dev/null 2>&1 | sed -n 's/.*"-target-cpu" "\([^"]*\)".*/\1/p')
[[ -n "$cpu" ]] || { echo "Clang did not identify the host CPU" >&2; exit 1; }
export CFLAGS="-O3 -DNDEBUG $arch=$cpu"
export CXXFLAGS="$CFLAGS"
unset arch cpu
deps=$HOSQ_BENCH_DEPS
mkdir -p "$deps"
case "${1:-}" in
  --hosq)
    path=$(cd "${2:?Provide a HOSQ checkout}" && pwd -P)
    [[ -f "$path/include/hosq/hosq.hh" ]] || { echo "Invalid HOSQ checkout" >&2; exit 2; }
    printf '%s\n' "$path" > "$deps/local-root"
    shift 2 ;;
  --pinned) rm -f "$deps/local-root"; shift ;;
esac
HOSQ_ROOT="$deps/src/hosq"
if [[ -f "$deps/local-root" ]]; then
  HOSQ_ROOT=$(cat "$deps/local-root")
fi
export HOSQ_ROOT
echo "HOSQ source: $HOSQ_ROOT"
export GIT_CEILING_DIRECTORIES="$deps"
export CMAKE_BUILD_PARALLEL_LEVEL=${CMAKE_BUILD_PARALLEL_LEVEL:-4}
signature=$(
  printf '%s\n' "$CXXFLAGS" "$(command -v clang++)" "$(command -v cmake)" "$PWD"
  clang++ --version
  cmake -E sha256sum support/dependencies.lock setup.sh flake.lock
)
ready() {
  [[ -f "$deps/.ready" && "$(cat "$deps/.ready")" == "$signature" ]] || return 1
  local name digest url
  while read -r name digest url; do
    [[ -f "$deps/src/$name/.digest" ]] || return 1
  done < support/dependencies.lock
  for name in benchmark simdjson ryml cbor bson-static-1.0; do
    [[ -f "$deps/install/lib/lib$name.a" ]] || return 1
  done
}

if ready; then
  echo "Using cached dependencies ($CXXFLAGS)"
else
  echo "Preparing dependencies ($CXXFLAGS)"
  mkdir -p "$deps"/{cache,src,build,install}
  : > "$deps/.ready"
  while read -r name digest url; do
    archive="$deps/cache/$name.tar.gz"
    if [[ ! -f "$archive" || $(cmake -E sha256sum "$archive" | cut -d' ' -f1) != "$digest" ]]; then
      curl -fLsS --retry 3 "$url" -o "$archive.part"
      if [[ $(cmake -E sha256sum "$archive.part" | cut -d' ' -f1) != "$digest" ]]; then
        echo "Checksum mismatch for $url" >&2
        exit 1
      fi
      mv "$archive.part" "$archive"
    fi
    src="$deps/src/$name"
    if [[ ! -f "$src/.digest" || $(cat "$src/.digest") != "$digest" ]]; then
      tmp=$(mktemp -d "$deps/src/$name.XXXXXX")
      tar -xzf "$archive" --strip-components=1 -C "$tmp"
      echo "$digest" > "$tmp/.digest"
      if [[ -d "$src" ]]; then mv "$src" "$tmp.old"; fi
      mv "$tmp" "$src"
    fi
  done < support/dependencies.lock

  build_dep() {
    local name=$1
    shift
    local out="$deps/build/$name"
    cmake -S "$deps/src/$name" -B "$out" -G Ninja \
      -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$deps/install" \
      -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
      -DCMAKE_C_FLAGS_RELEASE="$CFLAGS" -DCMAKE_CXX_FLAGS_RELEASE="$CXXFLAGS" \
      -DCMAKE_EXPORT_COMPILE_COMMANDS=ON -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF -DBUILD_SHARED_LIBS=OFF "$@"
    cmake --build "$out"
    cmake --install "$out"
  }
  build_dep benchmark -DBENCHMARK_ENABLE_TESTING=OFF -DBENCHMARK_ENABLE_WERROR=OFF
  build_dep simdjson -DSIMDJSON_DEVELOPER_MODE=OFF
  build_dep rapidyaml -DRYML_BUILD_TESTS=OFF
  build_dep libcbor -DWITH_EXAMPLES=OFF
  build_dep bson -DBUILD_VERSION=1.30.3 -DENABLE_MONGOC=OFF -DENABLE_TESTS=OFF \
    -DENABLE_EXAMPLES=OFF -DENABLE_AUTOMATIC_INIT_AND_CLEANUP=OFF

  printf '%s\n' "$signature" > "$deps/.ready"
fi

[[ -f "$HOSQ_ROOT/include/hosq/hosq.hh" ]] || { echo "Missing HOSQ headers. Try --pinned" >&2; exit 1; }
signature="$signature $HOSQ_ROOT"
if [[ ! -f build/bench/build.ninja || ! -f build/bench/.configured ||
      "$(cat build/bench/.configured)" != "$signature" ]]; then
  cmake -S . -DHOSQ_ROOT="$HOSQ_ROOT" -B build/bench -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
    -DCMAKE_C_FLAGS_RELEASE="$CFLAGS" -DCMAKE_CXX_FLAGS_RELEASE="$CXXFLAGS"
  printf '%s\n' "$signature" > build/bench/.configured
fi

if [[ ${1:-} == -- ]]; then
  cmake --build build/bench --target bench_inputs run
else
  cmake --build build/bench --target bench_inputs run "$@"
fi
ln -sfn build/bench/run run
while read -r digest path; do
  dir=${path%/*}
  target="$dir/${dir##*/}.${path##*.}"
  [[ -e "$target" ]] || cp -n "build/bench/read/$path" "$target"
done < support/inputs.sha256
if [[ ${1:-} == -- ]]; then
  shift
  exec "$@"
fi
