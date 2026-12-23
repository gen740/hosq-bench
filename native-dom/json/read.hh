#pragma once

#include "../benchmark.hh"
#include "hosq/format/json/reader.hh"
#include "hosq/format/json/writer.hh"

namespace native_dom {

inline constexpr Format json{"json/", add<hosq::json::Reader<>, hosq::json::Writer<>>};

}  // namespace native_dom
