#pragma once

#include <benchmark/benchmark.h>

#include <cstdint>
#include <memory>
#include <ostream>
#include <stdexcept>
#include <string>
#include <string_view>

#include "counter.hh"
#include "hosq/hosq.hh"

namespace native_dom {

using Doc = hosq::Document<hosq::Dom>;
using Wire = std::shared_ptr<const std::string>;

inline auto digest(std::string_view bytes) -> std::uint64_t {
  std::uint64_t hash = 14695981039346656037ULL;
  for (unsigned char c : bytes) hash = (hash ^ c) * 1099511628211ULL;
  return hash;
}

template <class Reader>
void read(Doc& doc, std::string_view wire) {
  doc.assign(wire);
  if (auto e = hosq::parse<Reader>(doc)) throw std::runtime_error(std::string(e.detail));
}

template <class Reader, class Writer>
void add(const std::string& name, const Wire& wire, std::ostream& checks) {
  for (bool reuse : {false, true}) {
    const auto label = name + (reuse ? "/reuse" : "/fresh");
    Doc doc;
    if (reuse) read<Reader>(doc, *wire);
    hosq_bench::Allocations heap;
    hosq_bench::active_counter = &heap;
    if (reuse) doc.reset();
    read<Reader>(doc, *wire);
    hosq_bench::active_counter = nullptr;
    std::string result;
    if (auto e = hosq::dump<Writer>(*doc, result)) throw std::runtime_error(std::string(e.detail));
    checks << label << ',' << wire->size() << ',' << digest(*wire) << ',' << digest(result) << ','
           << heap.calls << ',' << heap.requested << '\n';
    benchmark::RegisterBenchmark(label.c_str(), [wire, reuse](benchmark::State& state) {
      Doc warm;
      if (reuse) read<Reader>(warm, *wire);
      for (auto _ : state) {
        if (reuse) {
          warm.reset();
          read<Reader>(warm, *wire);
          benchmark::DoNotOptimize(warm);
        } else {
          Doc local;
          read<Reader>(local, *wire);
          benchmark::DoNotOptimize(local);
        }
      }
    })->Unit(benchmark::kMicrosecond);
  }
}

struct Format {
  std::string_view prefix;
  void (*register_case)(const std::string&, const Wire&, std::ostream&);
};

}  // namespace native_dom
