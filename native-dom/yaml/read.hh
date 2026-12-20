#pragma once

#include "../benchmark.hh"
#include "hosq/format/yaml/reader.hh"
#include "hosq/format/yaml/writer.hh"

namespace native_dom {

inline constexpr Format yaml{"yaml/", add<hosq::yaml::Reader<>, hosq::yaml::Writer<>>};

}  // namespace native_dom
