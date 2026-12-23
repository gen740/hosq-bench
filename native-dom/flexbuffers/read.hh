#pragma once

#include <benchmark/benchmark.h>
#include <flatbuffers/flexbuffers.h>

#include <cstdint>
#include <ostream>
#include <stdexcept>
#include <string>

#include "../benchmark.hh"
#include "hosq/format/flexbuffers/reader.hh"
#include "hosq/format/flexbuffers/writer.hh"

namespace native_dom {

inline void add_flexbuffers(const std::string& name, const Wire& wire, std::ostream& checks) {
  add<hosq::flexbuffers::Reader<>, hosq::flexbuffers::Writer<>>(name, wire, checks);
  if (!name.starts_with("flexbuffers/earth-")) return;
  using Trusted = hosq::flexbuffers::Reader<hosq::flexbuffers::ParseOption().check_utf8(false)>;
  add<Trusted, hosq::flexbuffers::Writer<>>(name + "/trusted", wire, checks);
  benchmark::RegisterBenchmark((name + "/verify-root").c_str(), [wire](benchmark::State& state) {
    const auto* bytes = reinterpret_cast<const std::uint8_t*>(wire->data());
    for (auto _ : state) {
      if (!::flexbuffers::VerifyBuffer(bytes, wire->size()))
        throw std::runtime_error("invalid FlexBuffers");
      auto result = ::flexbuffers::GetRoot(bytes, wire->size());
      benchmark::DoNotOptimize(result);
    }
  })->Unit(benchmark::kMicrosecond);
}

inline constexpr Format flexbuffers{"flexbuffers/", add_flexbuffers};

}  // namespace native_dom
