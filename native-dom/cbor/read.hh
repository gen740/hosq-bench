#pragma once

#include "../benchmark.hh"
#include "hosq/format/cbor/reader.hh"
#include "hosq/format/cbor/writer.hh"

namespace native_dom {

inline constexpr Format cbor{"cbor/", add<hosq::cbor::Reader<>, hosq::cbor::Writer<>>};

}  // namespace native_dom
