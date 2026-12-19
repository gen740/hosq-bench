#pragma once

#include <cstddef>

namespace hosq_bench {

struct Allocations {
  std::size_t calls = 0;
  std::size_t requested = 0;
};

extern thread_local Allocations* active_counter;

}  // namespace hosq_bench
