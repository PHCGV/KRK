#pragma once
#include "storage.hpp"
#include <map>

namespace krk {
class MirrorDemo {
 public:
  MirrorDemo(const fs::path& manifestPath, const fs::path& webRoot);

  const Json::Value& snapshot() const { return snapshot_; }
  fs::path checkedAsset(const std::string& kind) const;

 private:
  struct Asset {
    fs::path path;
    std::string digest;
    std::uintmax_t bytes;
  };
  std::map<std::string, Asset> assets_;
  Json::Value snapshot_;
};
}
