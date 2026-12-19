#pragma once

#include <array>
#include <cstdint>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <string_view>
#include <type_traits>

#include "counter.hh"
#include "hosq/hosq.hh"
#include "suite.hh"
#include "verify/value.hh"

namespace hosq_bench {

extern std::uint32_t heap_seed;
extern bool reuse_output;

// The heap target gives this adapter precedence over support/case.hh. Each
// callback executes the same target as the suite, for exactly one iteration.
template <class Reference>
struct Case {
  std::string name;
  std::shared_ptr<const Input> input;

  void measure(std::string_view label, const char* operation, auto run) const {
    Allocations stats;
    {
      struct StopCounting {
        ~StopCounting() { active_counter = nullptr; }
      } stop;

      active_counter = &stats;
      run();
    }

    std::uint64_t fingerprint = 14695981039346656037ULL;
    for (unsigned char c : input->wire) fingerprint = (fingerprint ^ c) * 1099511628211ULL;
    std::cout << name << ',' << heap_seed << ',' << fingerprint << ',' << input->wire.size() << ','
              << label << ',' << operation << ',' << stats.calls << ',' << stats.requested << '\n';
  }

  template <template <class, class, class> class Adapter, class T, class Reader, class Writer>
  void read_hosq(std::string_view label, std::type_identity<Adapter<T, Reader, Writer>>) const {
    using Codec = Adapter<T, Reader, Writer>;
    if (!verify_read<Codec>(*input)) throw std::runtime_error("Read mismatch: " + name);
    std::array once{[](const auto& result) { benchmark::DoNotOptimize(std::addressof(result)); }};
    measure(label, "read-fresh", [&] { Codec::read_target(once, input->wire); });

    auto doc = Codec::read_model(input->wire);
    measure(label, "read-reuse", [&] {
      doc.reset();
      doc.assign(std::string_view(input->wire));
      if (auto e = hosq::parse<Reader>(doc)) throw std::runtime_error("Reuse failed: " + name);
      benchmark::DoNotOptimize(doc);
    });
    if (result_digest<Codec>(doc) != input->expected)
      throw std::runtime_error("Reused value mismatch: " + name);
  }

  template <class Codec>
  void read(std::string_view label) const {
    if constexpr (requires { typename Codec::Writer; }) {
      if (!reuse_output && (label == "hosq" || label == "hosq-dom")) read_hosq(label, std::type_identity<Codec>{});
    }
  }

  template <class Codec, auto ReadModel = Codec::read_model>
  void write(std::string_view label) const {
    if constexpr (requires { typename Codec::Writer; }) {
      if (label != "hosq" && label != "hosq-dom") return;
      // Verification can warm document-owned writer storage. Measure a separate model.
      if (!verify_write<Codec, Reference>(ReadModel(input->wire), *input))
        throw std::runtime_error("Write mismatch: " + name);
      const auto model = ReadModel(input->wire);
      if (reuse_output) {
        // Keep the prepared model and caller's output string between calls.
        // Each dump constructs a new writer and counts its temporary allocations.
        std::string output;
        auto encode = [&] {
          if (auto e = hosq::dump<typename Codec::Writer>(model, output))
            throw std::runtime_error("Write failed: " + name);
        };
        encode();
        const auto expected = output;
        measure(label, "write-reuse", [&] {
          output.clear();
          encode();
        });
        if (output != expected) throw std::runtime_error("Reused output mismatch: " + name);
        return;
      }
      std::array once{[](std::string_view out) {
        benchmark::DoNotOptimize(out.data());
        benchmark::ClobberMemory();
      }};
      measure(label, "write-fresh", [&] { Codec::write_target(once, model); });
    }
  }
};

}  // namespace hosq_bench
