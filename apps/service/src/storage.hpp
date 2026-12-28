#pragma once
#include <json/json.h>
#include <sqlite3.h>
#include <filesystem>
#include <functional>
#include <memory>
#include <string>

namespace krk {
namespace fs = std::filesystem;
std::string utf8(const fs::path& path);
fs::path fromUtf8(const std::string& value);
std::string uuid();
Json::Int64 now();
Json::Value readJson(const fs::path& path);
void writeJson(const fs::path& path, const Json::Value& value);
std::string json(const Json::Value& value);
std::string sha256(const fs::path& path);
fs::path contained(const fs::path& root, const std::string& relative);

class Store {
 public:
  explicit Store(const fs::path& path);
  Json::Value get(const std::string& table, const std::string& id);
  Json::Value all(const std::string& table);
  void put(const std::string& table, const Json::Value& value);
  Json::Int64 event(const std::string& kind, const Json::Value& payload);
  Json::Value events(Json::Int64 after);
  Json::Int64 sequence();
  void transaction(const std::function<void()>& action);
 private:
  std::unique_ptr<sqlite3, decltype(&sqlite3_close)> db_{nullptr, sqlite3_close};
  using Statement = std::unique_ptr<sqlite3_stmt, decltype(&sqlite3_finalize)>;
  Statement prepare(const std::string& sql);
  void exec(const std::string& sql);
  void tableName(const std::string& table);
};
}
