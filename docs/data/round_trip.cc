// Compile one complete typed reader and writer at a time.
#include <string>
#include <string_view>

#define HOSQ_HEADER_PATH(path) <path>
#define HOSQ_CODEC_HEADER(name, component) HOSQ_HEADER_PATH(hosq/format/name/component.hh)
#include HOSQ_CODEC_HEADER(HOSQ_BENCH_FORMAT, reader)
#include HOSQ_CODEC_HEADER(HOSQ_BENCH_FORMAT, writer)
#include <hosq/hosq.hh>

#undef HOSQ_CODEC_HEADER
#undef HOSQ_HEADER_PATH

namespace compile_time {
namespace t = hosq::types;
namespace codec = hosq::HOSQ_BENCH_FORMAT;

struct User {
  hosq::Field<"name", t::String> name;
  hosq::Field<"roles", t::Array<t::String>> roles;
  hosq::Default<"active", t::Bool> active{true};
};

auto round_trip(std::string_view input, std::string& output) -> hosq::Error {
  hosq::Document<User> user;
  user.assign(input);
  if (auto error = hosq::parse<codec::Reader<>>(user)) return error;
  return hosq::dump<codec::Writer<>>(user, output);
}

}  // namespace compile_time
