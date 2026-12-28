#pragma once
#include "storage.hpp"
#include "process.hpp"
#include <atomic>
#include <chrono>
#include <mutex>
#include <thread>

namespace krk {
struct ApiError:std::runtime_error { int status;std::string code; ApiError(int s,std::string c,std::string m):std::runtime_error(m),status(s),code(std::move(c)){} };
class Catalog {
 public:
  Catalog(fs::path root,Json::Value config,fs::path repo);
  ~Catalog();
  Json::Value tracks(const std::string& query,const std::string& language,const std::string& state);
  Json::Value detail(const std::string& id);
  Json::Value officialLyrics(const std::string& id);
  Json::Value references(const std::string& id);
  Json::Value updateReference(const std::string& id,Json::Value metadata,const std::string& removeId="");
  Json::Value jobs();
  Json::Value profiles();
  Json::Value createProfile(const Json::Value& input);
  Json::Value profileResults(const std::string& profileId);
  Json::Value upload(const fs::path& path,const Json::Value& metadata);
  Json::Value link(const Json::Value& input);
  Json::Value confirm(const std::string& id,const Json::Value& input);
  Json::Value refine(const std::string& id,const Json::Value& input);
  Json::Value retryJob(const std::string& id);
  Json::Value cancel(const std::string& id);
  Json::Value retry(const std::string& id);
  Json::Value events(Json::Int64 after);
  Json::Int64 sequence();
  Json::Value health();
  std::pair<Json::Value, bool> beginSolo(const std::string& id, const Json::Value& input);
  Json::Value soloSession(const std::string& id);
  Json::Value renewSolo(const std::string& id);
  Json::Value endSolo(const std::string& id);
  std::pair<Json::Value, bool> saveSoloResult(const std::string& id, const Json::Value& input);
  fs::path artifact(const std::string& id);
  fs::path root;
 private:
  Json::Value config_;
  fs::path repo_,lockRoot_;
  Store store_;
  Lease lease_,instance_;
  std::mutex mutex_;
  std::unique_ptr<Child> child_;
  std::string active_;
  using SoloClock = std::chrono::steady_clock;
  Json::Value solo_;
  std::chrono::milliseconds soloLease_;
  SoloClock::time_point soloExpiry_, soloDrainDeadline_, soloRestartDeadline_;
  std::string soloRestartId_;
  std::atomic_bool stop_{false};
  std::thread thread_;
  void tick();
  void start(Json::Value job);
  void complete(Json::Value job,int code);
  void recoverSolo();
  void expireSolo();
  void advanceSolo();
  Json::Value getSolo(const std::string& id);
  Json::Value soloSnapshot(Json::Value session) const;
  Json::Value finishSolo(const char* state, const char* reason, const Json::Value* result = nullptr);
  fs::path checkedArtifact(const Json::Value& record);
  fs::path checkedTrackArtifact(const std::string& id, const std::string& trackId, const char* kind,
                                std::string* digest = nullptr);
  void saveJob(Json::Value job);
  void fail(Json::Value job,const std::string& message,const std::string& code);
  void ingested(Json::Value& job,const Json::Value& data);
  void published(Json::Value& job,const Json::Value& manifest,const fs::path& directory);
  std::string addArtifact(const fs::path& path,const std::string& kind,const std::string& track,const std::string& hash="");
  bool validStep(const Json::Value& step);
};
}
