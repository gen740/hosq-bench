#include "counter.hh"

#include <cstdlib>
#include <new>

thread_local hosq_bench::Allocations* hosq_bench::active_counter = nullptr;

namespace {

void* account(void* p, std::size_t size) {
  if (!p) throw std::bad_alloc();
  if (auto* counter = hosq_bench::active_counter) {
    ++counter->calls;
    counter->requested += size;
  }
  return p;
}

}  // namespace

void* operator new(std::size_t n) { return account(std::malloc(n ? n : 1), n); }

void* operator new[](std::size_t n) { return ::operator new(n); }

void* operator new(std::size_t n, std::align_val_t alignment) {
  void* p;
  if (posix_memalign(&p, static_cast<std::size_t>(alignment), n ? n : 1)) throw std::bad_alloc();
  return account(p, n);
}

void* operator new[](std::size_t n, std::align_val_t a) { return ::operator new(n, a); }

void operator delete(void* p) noexcept { std::free(p); }

void operator delete[](void* p) noexcept { std::free(p); }

void operator delete(void* p, std::size_t) noexcept { std::free(p); }

void operator delete[](void* p, std::size_t) noexcept { std::free(p); }

void operator delete(void* p, std::align_val_t) noexcept { std::free(p); }

void operator delete[](void* p, std::align_val_t) noexcept { std::free(p); }

void operator delete(void* p, std::size_t, std::align_val_t) noexcept { std::free(p); }

void operator delete[](void* p, std::size_t, std::align_val_t) noexcept { std::free(p); }
