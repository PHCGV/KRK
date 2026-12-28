#include "storage.hpp"
#include <drogon/utils/Utilities.h>
#include <openssl/evp.h>
#include <array>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <set>
#include <sstream>
#include <stdexcept>

namespace krk {
std::string utf8(const fs::path& path) { const auto s=path.u8string(); return {reinterpret_cast<const char*>(s.data()), s.size()}; }
fs::path fromUtf8(const std::string& value) { return fs::u8path(value); }
std::string uuid() { return drogon::utils::getUuid(); }
Json::Int64 now() { return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::system_clock::now().time_since_epoch()).count(); }
std::string json(const Json::Value& value) { Json::StreamWriterBuilder writer; writer["indentation"]=""; return Json::writeString(writer,value); }
Json::Value readJson(const fs::path& path) {
  std::ifstream stream(path);
  Json::Value value; Json::CharReaderBuilder reader; std::string error;
  if (!stream || !Json::parseFromStream(reader, stream, &value, &error)) throw std::runtime_error("Invalid JSON file");
  return value;
}
void writeJson(const fs::path& path, const Json::Value& value) {
  fs::create_directories(path.parent_path());
  const auto temporary=path.parent_path()/(path.filename().string()+"."+uuid()+".tmp");
  { std::ofstream stream(temporary,std::ios::binary); stream << json(value); stream.flush(); if(!stream) throw std::runtime_error("Cannot write JSON"); }
  fs::rename(temporary,path);
}
std::string sha256(const fs::path& path) {
  std::ifstream stream(path,std::ios::binary);
  if(!stream) throw std::runtime_error("Artifact is unavailable");
  std::unique_ptr<EVP_MD_CTX, decltype(&EVP_MD_CTX_free)> ctx(EVP_MD_CTX_new(),EVP_MD_CTX_free);
  if(!ctx || EVP_DigestInit_ex(ctx.get(),EVP_sha256(),nullptr)!=1) throw std::runtime_error("Digest unavailable");
  std::array<char,65536> buffer{};
  while(stream) { stream.read(buffer.data(),buffer.size()); if(EVP_DigestUpdate(ctx.get(),buffer.data(),stream.gcount())!=1) throw std::runtime_error("Digest failed"); }
  if(!stream.eof()) throw std::runtime_error("Artifact read failed");
  unsigned char digest[EVP_MAX_MD_SIZE]; unsigned int length=0;
  if(EVP_DigestFinal_ex(ctx.get(),digest,&length)!=1) throw std::runtime_error("Digest failed");
  std::ostringstream result; result << std::hex << std::setfill('0');
  for(unsigned int i=0;i<length;i++) result << std::setw(2) << static_cast<unsigned int>(digest[i]);
  return result.str();
}
fs::path contained(const fs::path& root, const std::string& relative) {
  auto part=fromUtf8(relative);
  if(part.is_absolute()) throw std::invalid_argument("Absolute artifact path");
  const auto base=fs::weakly_canonical(root), path=fs::weakly_canonical(base/part);
  auto a=base.begin(),b=path.begin();
  for(;a!=base.end();++a,++b) if(b==path.end() || *a!=*b) throw std::invalid_argument("Path leaves managed storage");
  return path;
}
Store::Statement Store::prepare(const std::string& sql) {
  sqlite3_stmt* raw=nullptr;
  if(sqlite3_prepare_v2(db_.get(),sql.c_str(),-1,&raw,nullptr)!=SQLITE_OK) throw std::runtime_error("Database query failed");
  return Statement(raw,sqlite3_finalize);
}
void Store::exec(const std::string& sql) { if(sqlite3_exec(db_.get(),sql.c_str(),nullptr,nullptr,nullptr)!=SQLITE_OK) throw std::runtime_error("Database operation failed"); }
Store::Store(const fs::path& path) {
  fs::create_directories(path.parent_path()); sqlite3* raw=nullptr;
  if(sqlite3_open(utf8(path).c_str(),&raw)!=SQLITE_OK) { if(raw)sqlite3_close(raw); throw std::runtime_error("Cannot open catalog"); }
  db_.reset(raw); sqlite3_busy_timeout(raw,3000);
  exec("PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;");
  auto version=prepare("PRAGMA user_version"); sqlite3_step(version.get()); const int current=sqlite3_column_int(version.get(),0); version.reset();
  if(current>1)throw std::runtime_error("Catalog requires a newer KRK version");
  if(current==0) transaction([&]{
    exec("CREATE TABLE tracks(id TEXT PRIMARY KEY,sha256 TEXT NOT NULL UNIQUE,data TEXT NOT NULL CHECK(json_valid(data)));");
    for(const auto* name:{"jobs","attempts","artifacts","profiles","sessions","queue_items","results"})
      exec(std::string("CREATE TABLE ")+name+"(id TEXT PRIMARY KEY,data TEXT NOT NULL CHECK(json_valid(data)));");
    exec("CREATE TABLE events(sequence INTEGER PRIMARY KEY AUTOINCREMENT,kind TEXT NOT NULL,payload TEXT NOT NULL,at INTEGER NOT NULL); PRAGMA user_version=1;");
  });
}
void Store::tableName(const std::string& table) {
  static const std::set<std::string> allowed={"tracks","jobs","attempts","artifacts","profiles","sessions","queue_items","results"};
  if(!allowed.contains(table))throw std::invalid_argument("Invalid table");
}
Json::Value Store::get(const std::string& table,const std::string& id) {
  tableName(table); auto statement=prepare("SELECT data FROM "+table+" WHERE id=?");
  sqlite3_bind_text(statement.get(),1,id.c_str(),-1,SQLITE_TRANSIENT);
  if(sqlite3_step(statement.get())!=SQLITE_ROW)return Json::Value();
  Json::Value result; std::istringstream stream(reinterpret_cast<const char*>(sqlite3_column_text(statement.get(),0))); stream>>result; return result;
}
Json::Value Store::all(const std::string& table) {
  tableName(table); auto statement=prepare("SELECT data FROM "+table+" ORDER BY rowid DESC"); Json::Value result(Json::arrayValue);
  while(sqlite3_step(statement.get())==SQLITE_ROW) { Json::Value row; std::istringstream stream(reinterpret_cast<const char*>(sqlite3_column_text(statement.get(),0)));stream>>row;result.append(row); }
  return result;
}
void Store::put(const std::string& table,const Json::Value& value) {
  tableName(table); const bool tracks=table=="tracks";
  auto statement=prepare("INSERT INTO "+table+(tracks?"(id,data,sha256) VALUES(?,?,?)":"(id,data) VALUES(?,?)")+" ON CONFLICT(id) DO UPDATE SET data=excluded.data");
  const auto id=value["id"].asString(),data=json(value),sha=value["sha256"].asString();
  sqlite3_bind_text(statement.get(),1,id.c_str(),-1,SQLITE_TRANSIENT);sqlite3_bind_text(statement.get(),2,data.c_str(),-1,SQLITE_TRANSIENT);
  if(tracks)sqlite3_bind_text(statement.get(),3,sha.c_str(),-1,SQLITE_TRANSIENT);
  if(sqlite3_step(statement.get())!=SQLITE_DONE)throw std::runtime_error("Cannot persist catalog record");
}
Json::Int64 Store::event(const std::string& kind,const Json::Value& payload) {
  auto statement=prepare("INSERT INTO events(kind,payload,at) VALUES(?,?,?)");const auto data=json(payload);
  sqlite3_bind_text(statement.get(),1,kind.c_str(),-1,SQLITE_TRANSIENT);sqlite3_bind_text(statement.get(),2,data.c_str(),-1,SQLITE_TRANSIENT);sqlite3_bind_int64(statement.get(),3,now());
  if(sqlite3_step(statement.get())!=SQLITE_DONE)throw std::runtime_error("Cannot persist event");return sqlite3_last_insert_rowid(db_.get());
}
Json::Int64 Store::sequence() { auto s=prepare("SELECT COALESCE(MAX(sequence),0) FROM events");sqlite3_step(s.get());return sqlite3_column_int64(s.get(),0); }
Json::Value Store::events(Json::Int64 after) {
  auto s=prepare("SELECT sequence,kind,payload,at FROM events WHERE sequence>? ORDER BY sequence LIMIT 500");sqlite3_bind_int64(s.get(),1,after);Json::Value result(Json::arrayValue);
  while(sqlite3_step(s.get())==SQLITE_ROW) { Json::Value row,payload;std::istringstream stream(reinterpret_cast<const char*>(sqlite3_column_text(s.get(),2)));stream>>payload;row["sequence"]=Json::Int64(sqlite3_column_int64(s.get(),0));row["kind"]=reinterpret_cast<const char*>(sqlite3_column_text(s.get(),1));row["payload"]=payload;row["at"]=Json::Int64(sqlite3_column_int64(s.get(),3));result.append(row); }return result;
}
void Store::transaction(const std::function<void()>& action) { exec("BEGIN IMMEDIATE");try{action();exec("COMMIT");}catch(...){exec("ROLLBACK");throw;} }
}
