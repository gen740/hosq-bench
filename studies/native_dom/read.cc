#include <benchmark/benchmark.h>
#include <flatbuffers/flexbuffers.h>

#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <memory>
#include <stdexcept>
#include <string>
#include <string_view>

#include "counter.hh"
#include "hosq/format/bson/reader.hh"
#include "hosq/format/bson/writer.hh"
#include "hosq/format/cbor/reader.hh"
#include "hosq/format/cbor/writer.hh"
#include "hosq/format/flexbuffers/reader.hh"
#include "hosq/format/flexbuffers/writer.hh"
#include "hosq/format/json/reader.hh"
#include "hosq/format/json/writer.hh"
#include "hosq/format/msgpack/reader.hh"
#include "hosq/format/msgpack/writer.hh"
#include "hosq/format/toml/reader.hh"
#include "hosq/format/toml/writer.hh"
#include "hosq/format/yaml/reader.hh"
#include "hosq/format/yaml/writer.hh"
#include "hosq/hosq.hh"

namespace {

using Doc = hosq::Document<hosq::Dom>;
using Wire = std::shared_ptr<const std::string>;

auto digest(std::string_view bytes) -> std::uint64_t {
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
void add(const std::string& name, Wire wire, std::ostream& checks) {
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

void add_flex(const std::string& name, Wire wire, std::ostream& checks) {
  using Trusted = hosq::flexbuffers::Reader<hosq::flexbuffers::ParseOption().check_utf8(false)>;
  add<Trusted, hosq::flexbuffers::Writer<>>(name + "/trusted", wire, checks);
  benchmark::RegisterBenchmark((name + "/verify-root").c_str(), [wire](benchmark::State& state) {
    const auto* bytes = reinterpret_cast<const std::uint8_t*>(wire->data());
    for (auto _ : state) {
      if (!flexbuffers::VerifyBuffer(bytes, wire->size()))
        throw std::runtime_error("invalid FlexBuffers");
      auto result = flexbuffers::GetRoot(bytes, wire->size());
      benchmark::DoNotOptimize(result);
    }
  })->Unit(benchmark::kMicrosecond);
}

void register_case(const std::string& name, const std::filesystem::path& path,
                   std::ostream& checks) {
  std::ifstream f(path, std::ios::binary);
  Wire wire = std::make_shared<std::string>(std::istreambuf_iterator<char>(f),
                                            std::istreambuf_iterator<char>());
  if (wire->empty()) throw std::runtime_error("empty fixture");
  using namespace hosq;
  if (name.starts_with("flexbuffers/")) {
    add<hosq::flexbuffers::Reader<>, hosq::flexbuffers::Writer<>>(name, wire, checks);
    if (name.starts_with("flexbuffers/earth-")) add_flex(name, wire, checks);
  } else if (name.starts_with("bson/"))
    add<bson::Reader<>, bson::Writer<>>(name, wire, checks);
  else if (name.starts_with("cbor/"))
    add<cbor::Reader<>, cbor::Writer<>>(name, wire, checks);
  else if (name.starts_with("msgpack/"))
    add<msgpack::Reader<>, msgpack::Writer<>>(name, wire, checks);
  else if (name.starts_with("json/"))
    add<json::Reader<>, json::Writer<>>(name, wire, checks);
  else if (name.starts_with("yaml/"))
    add<yaml::Reader<>, yaml::Writer<>>(name, wire, checks);
  else if (name.starts_with("toml/"))
    add<toml::Reader<>, toml::Writer<>>(name, wire, checks);
  else
    throw std::runtime_error("unknown benchmark format");
}

}  // namespace

int main(int argc, char** argv) {
  benchmark::Initialize(&argc, argv);
  if (argc != 3) return 2;
  std::ifstream manifest(argv[1]);
  std::ofstream checks(argv[2]);
  if (!manifest || !checks) return 2;
  checks << "name,bytes,input,output,calls,requested\n";
  for (std::string name; std::getline(manifest, name);) {
    try {
      register_case(name, std::filesystem::path(argv[1]).parent_path() / name, checks);
    } catch (const std::exception& e) {
      hosq_bench::active_counter = nullptr;
      std::cerr << name << " " << e.what() << '\n';
      return 1;
    }
  }
  checks.close();
  if (!checks) return 2;
  benchmark::RunSpecifiedBenchmarks();
  benchmark::Shutdown();
}
