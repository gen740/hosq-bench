#include <flatbuffers/flexbuffers.h>

#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <stdexcept>
#include <string>

namespace {

using namespace flexbuffers;

enum class Layout { regular, typed, fixed };

void append(Reference r, Builder& b, Layout layout, std::size_t& pairs) {
  if (r.IsMap()) {
    auto map = r.AsMap();
    auto start = b.StartMap();
    for (std::size_t i = 0; i < map.size(); ++i) {
      b.Key(map.Keys()[i].AsKey());
      append(map.Values()[i], b, layout, pairs);
    }
    b.EndMap(start);
  } else if (r.IsVector()) {
    auto v = r.AsVector();
    auto start = b.StartVector();
    bool pair = v.size() == 2 && v[0].IsFloat() && v[1].IsFloat();
    if (pair) ++pairs;
    for (std::size_t i = 0; i < v.size(); ++i) append(v[i], b, layout, pairs);
    b.EndVector(start, pair && layout != Layout::regular, pair && layout == Layout::fixed);
  } else if (r.IsString())
    b.String(r.AsString());
  else if (r.IsInt())
    b.Int(r.AsInt64());
  else if (r.IsUInt())
    b.UInt(r.AsUInt64());
  else if (r.IsFloat())
    b.Double(r.AsDouble());
  else
    throw std::runtime_error("unexpected Natural Earth value");
}

void save(Builder& b, const std::filesystem::path& path) {
  b.Finish();
  const auto& bytes = b.GetBuffer();
  if (!VerifyBuffer(bytes.data(), bytes.size()))
    throw std::runtime_error("invalid FlexBuffers fixture");
  if (!std::ofstream(path, std::ios::binary)
           .write(reinterpret_cast<const char*>(bytes.data()), bytes.size()))
    throw std::runtime_error("cannot write FlexBuffers fixture");
}

}  // namespace

int main(int argc, char** argv) {
  if (argc != 3) return 2;
  std::ifstream f(argv[1], std::ios::binary);
  std::string input((std::istreambuf_iterator<char>(f)), {});
  auto* bytes = reinterpret_cast<const std::uint8_t*>(input.data());
  if (input.empty() || !VerifyBuffer(bytes, input.size()))
    throw std::runtime_error("prepare Natural Earth with ./setup.sh");
  auto root = GetRoot(bytes, input.size());
  std::filesystem::path dir(argv[2]);
  for (auto mode : {Layout::regular, Layout::typed, Layout::fixed}) {
    std::size_t pairs = 0;
    Builder b(0);
    append(root, b, mode, pairs);
    if (pairs != 60636) throw std::runtime_error("unexpected coordinate count");
    save(b, dir / (mode == Layout::regular ? "earth-vector"
                   : mode == Layout::typed ? "earth-typed"
                                           : "earth-fixed"));
  }
  for (std::string name : {"int", "uint", "bool", "key", "float", "string-deprecated", "fixed-int2",
                           "fixed-int3", "fixed-int4", "fixed-uint2", "fixed-uint3", "fixed-uint4",
                           "fixed-float2", "fixed-float3", "fixed-float4", "typed-tail"}) {
    Builder b(0);
    auto root_vector = b.StartVector();
    const bool fixed = name.starts_with("fixed-");
    const auto width = fixed ? name.back() - '0' : 8;
    if (name == "typed-tail")
      for (int i = 0; i < 8192; ++i) b.Int(i);
    for (int i = 0; i < (name == "typed-tail" ? 1 : 1024); ++i) {
      auto start = b.StartVector();
      for (int j = 0; j < width; ++j) {
        if (name == "uint" || name.starts_with("fixed-uint"))
          b.UInt((std::uint64_t{1} << 63) + j);
        else if (name == "int" || name.starts_with("fixed-int"))
          b.Int(-j);
        else if (name == "bool")
          b.Bool(j % 2);
        else if (name == "key")
          b.Key(j % 2 ? "odd" : "even");
        else if (name == "string-deprecated")
          b.String(j % 2 ? "odd" : "even");
        else
          b.Double(1.25 + j);
      }
      b.EndVector(start, true, fixed);
    }
    b.EndVector(root_vector, false, false);
    save(b, dir / name);
  }
  for (std::string name : {"indirect", "blob"}) {
    Builder b(0);
    auto start = b.StartVector();
    for (int i = 0; i < 2048; ++i) {
      if (name == "indirect") {
        b.IndirectInt(-i);
        b.IndirectUInt(i);
        b.IndirectDouble(i + 0.25);
      } else {
        b.Blob("data", 4);
      }
    }
    b.EndVector(start, false, false);
    save(b, dir / name);
  }
}
