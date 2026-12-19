#pragma once

#include <benchmark/benchmark.h>

#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <type_traits>

#include "hosq/hosq.hh"
#include "suite.hh"
#include "verify/value.hh"

namespace hosq_bench {

// The reuse executable uses the same registrations as the fresh suite.
// Only the two default HOSQ readers participate in this comparison.
template <class Reference>
struct Case {
  std::string name;
  std::shared_ptr<const Input> input;

  template <template <class, class, class> class Adapter, class T, class Reader, class Writer>
  void read_hosq(const char* label, std::type_identity<Adapter<T, Reader, Writer>>) const {
    using Codec = Adapter<T, Reader, Writer>;
    const auto id = name + "/read-reuse/" + label;
    benchmark::RegisterBenchmark(id.c_str(), [input = input](benchmark::State& state) {
      const std::string_view wire = input->wire;
      auto doc = Codec::read_model(wire);
      for (auto _ : state) {
        doc.reset();
        doc.assign(wire);
        if (auto error = hosq::parse<Reader>(doc)) {
          state.SkipWithError("reuse parse failed");
          return;
        }
        benchmark::DoNotOptimize(doc);
      }
      if (result_digest<Codec>(doc) != input->expected) {
        state.SkipWithError("reused value differs from expected input");
        return;
      }
      state.SetBytesProcessed(state.iterations() * static_cast<std::int64_t>(wire.size()));
    })->Unit(benchmark::kMicrosecond);
  }

  template <class Codec>
  void read(const char* label) const {
    if constexpr (requires { typename Codec::Writer; }) {
      const std::string_view model = label;
      if (model == "hosq" || model == "hosq-dom") read_hosq(label, std::type_identity<Codec>{});
    }
  }

  template <class Codec, auto ReadModel = Codec::read_model>
  void write(const char*) const {}
};

}  // namespace hosq_bench
