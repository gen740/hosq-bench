#pragma once

#include "../benchmark.hh"
#include "hosq/format/bson/reader.hh"
#include "hosq/format/bson/writer.hh"

namespace native_dom {

inline constexpr Format bson{"bson/", add<hosq::bson::Reader<>, hosq::bson::Writer<>>};

}  // namespace native_dom
