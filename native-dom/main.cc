#include <benchmark/benchmark.h>

#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <memory>
#include <stdexcept>
#include <string>

#include "benchmark.hh"
#include "bson/read.hh"
#include "cbor/read.hh"
#include "flexbuffers/read.hh"
#include "json/read.hh"
#include "msgpack/read.hh"
#include "toml/read.hh"
#include "yaml/read.hh"

namespace native_dom {

void register_case(const std::string& name, const std::filesystem::path& path,
                   std::ostream& checks) {
  std::ifstream f(path, std::ios::binary);
  Wire wire = std::make_shared<std::string>(std::istreambuf_iterator<char>(f),
                                            std::istreambuf_iterator<char>());
  if (wire->empty()) throw std::runtime_error("empty fixture");
  for (const auto& format : {bson, cbor, flexbuffers, json, msgpack, toml, yaml}) {
    if (name.starts_with(format.prefix)) return format.register_case(name, wire, checks);
  }
  throw std::runtime_error("unknown benchmark format");
}

}  // namespace native_dom

int main(int argc, char** argv) {
  benchmark::Initialize(&argc, argv);
  if (argc != 3) return 2;
  std::ifstream manifest(argv[1]);
  std::ofstream checks(argv[2]);
  if (!manifest || !checks) return 2;
  checks << "name,bytes,input,output,calls,requested\n";
  for (std::string name; std::getline(manifest, name);) {
    try {
      native_dom::register_case(name, std::filesystem::path(argv[1]).parent_path() / name, checks);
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
