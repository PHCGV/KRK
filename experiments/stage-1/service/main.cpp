#include <drogon/drogon.h>
#include <sqlite3.h>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#ifdef _WIN32
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/file.h>
#include <unistd.h>
#endif

namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;
using Callback = std::function<void(const drogon::HttpResponsePtr&)>;

// Same OS lock as Python's runner; automatically released after a crash.
class WorkerLease {
 public:
  explicit WorkerLease(const fs::path& path) {
#ifdef _WIN32
    handle_ = CreateFileW(path.c_str(), GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                          nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (handle_ == INVALID_HANDLE_VALUE) throw std::runtime_error("Cannot open worker lock");
#else
    fd_ = open(path.c_str(), O_CREAT | O_RDWR, 0600);
    if (fd_ < 0) throw std::runtime_error("Cannot open worker lock");
#endif
  }
  ~WorkerLease() {
    release();
#ifdef _WIN32
    CloseHandle(handle_);
#else
    close(fd_);
#endif
  }
  bool acquire() {
    if (held_) return true;
#ifdef _WIN32
    OVERLAPPED overlapped{};
    held_ = LockFileEx(handle_, LOCKFILE_EXCLUSIVE_LOCK | LOCKFILE_FAIL_IMMEDIATELY, 0, 1, 0, &overlapped) != 0;
#else
    held_ = flock(fd_, LOCK_EX | LOCK_NB) == 0;
#endif
    return held_;
  }
  void release() {
    if (!held_) return;
#ifdef _WIN32
    OVERLAPPED overlapped{};
    UnlockFileEx(handle_, 0, 1, 0, &overlapped);
#else
    flock(fd_, LOCK_UN);
#endif
    held_ = false;
  }
 private:
  bool held_ = false;
#ifdef _WIN32
  HANDLE handle_ = INVALID_HANDLE_VALUE;
#else
  int fd_ = -1;
#endif
};

struct Lab {
  fs::path root;
  WorkerLease lease;
  std::unique_ptr<sqlite3, decltype(&sqlite3_close)> db{nullptr, sqlite3_close};
  std::mutex mutex;
  bool singing = false;
  Clock::time_point heartbeat = Clock::now();
  explicit Lab(fs::path path) : root(std::move(path)), lease(root / "worker.lock") {
    sqlite3* connection = nullptr;
    const auto database = (root / "measurements.sqlite").u8string();
    if (sqlite3_open(reinterpret_cast<const char*>(database.c_str()), &connection) != SQLITE_OK) {
      if (connection) sqlite3_close(connection);
      throw std::runtime_error("Cannot open measurement database");
    }
    db.reset(connection);
    sqlite3_busy_timeout(db.get(), 3000);
    if (sqlite3_exec(db.get(), "PRAGMA journal_mode=WAL; CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, at TEXT DEFAULT CURRENT_TIMESTAMP, kind TEXT NOT NULL); PRAGMA user_version=1;", nullptr, nullptr, nullptr) != SQLITE_OK)
      throw std::runtime_error("Cannot initialize measurement database");
  }
  void record(const char* kind) {
    sqlite3_stmt* raw = nullptr;
    if (sqlite3_prepare_v2(db.get(), "INSERT INTO events(kind) VALUES(?)", -1, &raw, nullptr) != SQLITE_OK)
      throw std::runtime_error("Cannot prepare measurement");
    std::unique_ptr<sqlite3_stmt, decltype(&sqlite3_finalize)> statement(raw, sqlite3_finalize);
    sqlite3_bind_text(statement.get(), 1, kind, -1, SQLITE_TRANSIENT);
    if (sqlite3_step(statement.get()) != SQLITE_DONE) throw std::runtime_error("Cannot persist measurement");
  }
};

bool localOrigin(const drogon::HttpRequestPtr& request) {
  const auto origin = request->getHeader("origin");
  if (origin.empty()) return request->getHeader("sec-fetch-site") != "cross-site";
  return origin == "http://127.0.0.1:5173" || origin == "http://localhost:5173" ||
         origin == "http://127.0.0.1:4173" || origin == "http://localhost:4173";
}

void respond(const std::function<void(const drogon::HttpResponsePtr&)>& callback, bool ok,
             const std::string& state, drogon::HttpStatusCode status = drogon::k200OK) {
  Json::Value body;
  body["schema"] = "krk.stage1/v1";
  body["ok"] = ok;
  body["state"] = state;
  auto response = drogon::HttpResponse::newHttpJsonResponse(body);
  response->setStatusCode(status);
  response->addHeader("Cache-Control", "no-store");
  callback(response);
}

#ifdef _WIN32
int wmain(int argc, wchar_t** argv) {
#else
int main(int argc, char** argv) {
#endif
  try {
    const fs::path root = fs::absolute(argc > 1 ? fs::path(argv[1]) : fs::path("runs"));
    fs::create_directories(root);
    auto lab = std::make_shared<Lab>(root);
    drogon::app().setThreadNum(1).setClientMaxBodySize(4096).addListener("127.0.0.1", 8765);
    drogon::app().registerHandler("/lab/health", [lab](const drogon::HttpRequestPtr&, Callback&& callback) {
      std::lock_guard lock(lab->mutex);
      lab->record("health");
      respond(callback, true, lab->singing ? "singing" : "idle");
    }, {drogon::Get});
    drogon::app().registerHandler("/lab/session/start", [lab](const drogon::HttpRequestPtr& request, Callback&& callback) {
      if (!localOrigin(request)) { respond(callback, false, "origin-denied", drogon::k403Forbidden); return; }
      std::lock_guard lock(lab->mutex);
      if (lab->singing) { respond(callback, false, "session-already-active", drogon::k409Conflict); return; }
      // Marker is observed by the runner every 100 ms. Retry after workers exit.
      std::ofstream marker(lab->root / "CANCEL");
      marker << "Live audio requested\n";
      marker.close();
      if (!lab->lease.acquire()) { respond(callback, false, "waiting-for-worker-exit", drogon::k409Conflict); return; }
      lab->record("session-start");
      lab->singing = true;
      lab->heartbeat = Clock::now();
      respond(callback, true, "resources-released");
    }, {drogon::Post});
    drogon::app().registerHandler("/lab/session/heartbeat", [lab](const drogon::HttpRequestPtr& request, Callback&& callback) {
      if (!localOrigin(request)) { respond(callback, false, "origin-denied", drogon::k403Forbidden); return; }
      std::lock_guard lock(lab->mutex);
      if (lab->singing) lab->heartbeat = Clock::now();
      respond(callback, lab->singing, lab->singing ? "singing" : "idle", lab->singing ? drogon::k200OK : drogon::k409Conflict);
    }, {drogon::Post});
    drogon::app().registerHandler("/lab/session/stop", [lab](const drogon::HttpRequestPtr& request, Callback&& callback) {
      if (!localOrigin(request)) { respond(callback, false, "origin-denied", drogon::k403Forbidden); return; }
      std::lock_guard lock(lab->mutex);
      lab->record("session-stop");
      lab->singing = false;
      lab->lease.release();
      // CANCEL remains until the experimenter explicitly resumes preparation.
      respond(callback, true, "idle-preparation-paused");
    }, {drogon::Post});
    drogon::app().getLoop()->runEvery(5, [lab] {
      std::lock_guard lock(lab->mutex);
      if (lab->singing && Clock::now() - lab->heartbeat > std::chrono::seconds(20)) {
        lab->singing = false;
        lab->lease.release();
        lab->record("session-expired");
      }
    });
    std::cout << "KRK lab service: http://127.0.0.1:8765; runs: " << root << '\n';
    drogon::app().run();
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
  }
}
