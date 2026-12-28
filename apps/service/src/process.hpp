#pragma once
#include "storage.hpp"
#include <optional>
#include <vector>
#ifdef _WIN32
#include <windows.h>
#else
#include <sys/types.h>
#endif

namespace krk {
class Lease {
 public:
  explicit Lease(const fs::path& path);
  ~Lease();
  bool acquire();
  void release();
 private:
  bool held_=false;
#ifdef _WIN32
  HANDLE handle_=INVALID_HANDLE_VALUE;
#else
  int fd_=-1;
#endif
};
class Child {
 public:
  explicit Child(const std::vector<std::string>& args);
  ~Child();
  std::optional<int> poll();
  void cancel();
 private:
  std::optional<int> exit_;
#ifdef _WIN32
  HANDLE process_=nullptr, input_=nullptr;
#else
  pid_t pid_=-1;
  int input_=-1;
#endif
};
}
