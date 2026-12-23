#pragma once

#include "../benchmark.hh"
#include "hosq/format/toml/reader.hh"
#include "hosq/format/toml/writer.hh"

namespace native_dom {

inline constexpr Format toml{"toml/", add<hosq::toml::Reader<>, hosq::toml::Writer<>>};

}  // namespace native_dom
