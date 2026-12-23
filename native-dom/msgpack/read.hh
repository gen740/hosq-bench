#pragma once

#include "../benchmark.hh"
#include "hosq/format/msgpack/reader.hh"
#include "hosq/format/msgpack/writer.hh"

namespace native_dom {

inline constexpr Format msgpack{"msgpack/", add<hosq::msgpack::Reader<>, hosq::msgpack::Writer<>>};

}  // namespace native_dom
