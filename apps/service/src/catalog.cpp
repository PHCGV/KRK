#include "catalog.hpp"
#include <drogon/utils/Utilities.h>
#include <algorithm>
#include <bit>
#include <cmath>
#include <fstream>
#include <iostream>
#include <set>
#include <string_view>
#ifdef _WIN32
#include <process.h>
#else
#include <unistd.h>
#endif

namespace krk {
static const std::vector<std::string> stages={"normalize","separate","transcribe","align","melody","reading","publish"};
static bool active(const std::string& state){return state=="importing"||state=="queued"||state=="processing"||state=="awaiting-confirmation";}
static std::string lower(std::string value){std::transform(value.begin(),value.end(),value.begin(),[](unsigned char c){return std::tolower(c);});return value;}
static std::string text(const Json::Value& value,const char* key,size_t maximum=300){
  if(!value.isMember(key))return "";
  if(!value[key].isString()||value[key].asString().size()>maximum)throw ApiError(422,"invalid-input","Campo inválido: "+std::string(key));
  return value[key].asString();
}
static bool validProfileName(std::string_view name) {
  bool hasText = false;
  for (std::size_t pos = 0; pos < name.size();) {
    const auto first = static_cast<unsigned char>(name[pos++]);
    unsigned codePoint = first;
    if (first >= 0x80) {
      const auto length = std::countl_one(first);
      if (length < 2 || length > 4 || name.size() - pos < static_cast<std::size_t>(length - 1)) return false;
      codePoint = first & (0x7F >> length);
      for (int index = 1; index < length; ++index) {
        const auto next = static_cast<unsigned char>(name[pos++]);
        if ((next & 0xC0) != 0x80) return false;
        codePoint = (codePoint << 6) | (next & 0x3F);
      }
      constexpr unsigned minimum[] = {0, 0, 0x80, 0x800, 0x10000};
      if (codePoint < minimum[length] || codePoint > 0x10FFFF ||
          (codePoint >= 0xD800 && codePoint <= 0xDFFF)) return false;
    }
    if (codePoint < 0x20 || (codePoint >= 0x7F && codePoint <= 0x9F) ||
        codePoint == 0x2028 || codePoint == 0x2029) return false;
    // Unicode White_Space, excluding control and line-break characters already rejected above.
    const bool space = codePoint == 0x20 || codePoint == 0xA0 || codePoint == 0x1680 ||
        (codePoint >= 0x2000 && codePoint <= 0x200A) || codePoint == 0x202F ||
        codePoint == 0x205F || codePoint == 0x3000;
    hasText |= !space;
  }
  return hasText;
}
static void language(Json::Value& value){const auto lang=value.get("language","auto").asString();if(lang!="auto"&&lang!="pt"&&lang!="en"&&lang!="ja")throw ApiError(422,"invalid-language","Idioma inválido.");value["language"]=lang;}
static bool soloActive(const Json::Value& session) {
  return session["state"] == "draining" || session["state"] == "ready";
}
static bool isCanonicalUuid(std::string_view id) {
  return id.size() == 36 && id[8] == '-' && id[13] == '-' && id[18] == '-' && id[23] == '-' &&
      std::count(id.begin(), id.end(), '-') == 4 && id.find_first_not_of("0123456789abcdef-") == id.npos;
}
static void checkSoloId(const std::string& id) {
  if (!isCanonicalUuid(id)) throw ApiError(422, "invalid-session-id", "Informe um UUID de sessão em minúsculas.");
}
static bool finiteNumber(const Json::Value& value) {
  return value.isNumeric() && std::isfinite(value.asDouble());
}

static bool scoreInRange(const Json::Value& value) {
  return finiteNumber(value) && value.asDouble() >= 0 && value.asDouble() <= 100;
}

static Json::Value normalizedResultMetrics(const Json::Value& metrics, bool discrete) {
  if (!metrics.isObject() || metrics.size() != (discrete ? 5u : 4u) || !finiteNumber(metrics["start_seconds"]) ||
      !finiteNumber(metrics["end_seconds"]) || metrics["start_seconds"].asDouble() < 0 ||
      metrics["end_seconds"].asDouble() <= metrics["start_seconds"].asDouble() || !scoreInRange(metrics["pitch"]) ||
      !metrics.isMember("rhythm") || (!metrics["rhythm"].isNull() && !scoreInRange(metrics["rhythm"])))
    throw ApiError(422, "invalid-result", "Envie apenas os limites do trecho, afinação e ritmo válidos.");
  Json::Value normalized;
  for (const auto* key : {"start_seconds", "end_seconds", "pitch"}) normalized[key] = metrics[key].asDouble();
  normalized["rhythm"] = metrics["rhythm"].isNull() ? Json::Value() : Json::Value(metrics["rhythm"].asDouble());
  if (discrete) {
    const auto& entries = metrics["techniques"];
    if (!entries.isArray()) throw ApiError(422,"invalid-result","Indique as técnicas avaliadas.");
    for (const auto& e : entries) {
      if (!e.isArray() || e.size()!=3 || !e[0].isUInt() || !e[1].isString() ||
          !finiteNumber(e[2]) || e[2].asDouble()<0 || e[2].asDouble()>1)
        throw ApiError(422,"invalid-result","Técnica ou crédito inválido.");
    }
    normalized["techniques"]=entries;
  }
  return normalized;
}

static Json::Value normalizedResultSegments(const Json::Value& result) {
  Json::Value segments(Json::arrayValue);
  const bool discrete = result["scoring_version"] == "solo-v4" || result["scoring_version"] == "solo-v5" || result["scoring_version"] == "solo-v6" || result["scoring_version"] == "solo-v7";
  if (!result.isMember("segments")) {
    segments.append(normalizedResultMetrics(result["metrics"], discrete));
    return segments;
  }
  const auto& supplied = result["segments"];
  if (!supplied.isArray() || supplied.empty() || supplied.size() > 32)
    throw ApiError(422, "invalid-result", "Envie de 1 a 32 trechos de avaliação.");
  for (const auto& segment : supplied) segments.append(normalizedResultMetrics(segment, discrete));
  return segments;
}

static bool eligibleResultEvent(const Json::Value& event, double start, double end, double duration) {
  return event.isObject() && event["schema"] == "krk.melody/v1" && event["lead_status"] == "probable" &&
      event["eligibility"] == "eligible" && finiteNumber(event["start"]) && finiteNumber(event["end"]) &&
      event["start"].asDouble() >= 0 && event["end"].asDouble() > event["start"].asDouble() &&
      event["end"].asDouble() <= duration && event["start"].asDouble() < end && event["end"].asDouble() > start &&
      finiteNumber(event["pitch_hz_median"]) && event["pitch_hz_median"].asDouble() > 0 &&
      finiteNumber(event["pitch_midi_float"]);
}

static Json::Value resultSnapshot(Json::Value result) {
  result.removeMember("id");
  return result;
}
Catalog::Catalog(fs::path directory,Json::Value config,fs::path repo):root(fs::absolute(directory)),config_(std::move(config)),repo_(fs::absolute(repo)),lockRoot_(fromUtf8(config_.get("lock_root",utf8(repo_/"experiments/stage-1/runs")).asString())),store_(root/"catalog.sqlite"),lease_(lockRoot_/"worker.lock"),instance_(root/"service.lock") {
  if(!instance_.acquire())throw std::runtime_error("Another service owns this catalog");
  // New preparations must not reuse transcription and alignment from the previous algorithm.
  config_["lyrics_processing_version"] = config_.isMember("singing") ? "studio-ctc-2" : "selective-recovery-ctc-1";
  const auto lease = config_.get("solo_lease_ms", 30000);
  if (!lease.isInt() || lease.asInt() < 1000 || lease.asInt() > 30000)
    throw std::runtime_error("solo_lease_ms must be an integer between 1000 and 30000");
  soloLease_ = std::chrono::milliseconds(lease.asInt());
  for(const auto* name:{"originals","attempts","jobs","staging","lyrics","backups"})fs::create_directories(root/name);
  recoverSolo();
  for(auto job:store_.all("jobs")) if(job["state"]=="processing"||job["state"]=="importing") {
    if(!job["attempt_id"].isNull()){auto attempt=store_.get("attempts",job["attempt_id"].asString());if(!attempt.isNull()){attempt["status"]="interrupted";store_.put("attempts",attempt);}}
    job.removeMember("pause_requested");
    if (job.get("cancel_requested", false).asBool()) { fail(job, "Trabalho cancelado.", "cancelled"); continue; }
    job["state"]="queued";job["message"]="Retomado após reinício; verificando artefatos.";saveJob(job);
  }
  thread_=std::thread([this]{while(!stop_){try{tick();}catch(const std::exception& error){std::cerr<<"Scheduler: "<<error.what()<<'\n';}std::this_thread::sleep_for(std::chrono::milliseconds(100));}});
}
Catalog::~Catalog(){stop_=true;if(thread_.joinable())thread_.join();child_.reset();lease_.release();}
void Catalog::saveJob(Json::Value job){job["updated_at"]=now();store_.put("jobs",job);store_.event("job.updated",job);}
Json::Value Catalog::tracks(const std::string& query,const std::string& lang,const std::string& state){
  std::lock_guard lock(mutex_);Json::Value result(Json::arrayValue);const auto needle=lower(query);
  for(const auto& track:store_.all("tracks"))if((lang.empty()||track["language"]==lang)&&(state.empty()||track["state"]==state)&&lower(track["title"].asString()+" "+track["artist"].asString()).find(needle)!=std::string::npos)result.append(track);
  Json::Value body;body["tracks"]=result;body["sequence"]=store_.sequence();return body;
}
Json::Value Catalog::detail(const std::string& id){std::lock_guard lock(mutex_);auto result=store_.get("tracks",id);if(result.isNull())throw ApiError(404,"not-found","Música não encontrada.");result["jobs"]=Json::Value(Json::arrayValue);for(const auto& job:store_.all("jobs"))if(job["track_id"]==id)result["jobs"].append(job);return result;}
Json::Value Catalog::officialLyrics(const std::string& id) {
  Json::Value track;
  {
    std::lock_guard lock(mutex_);
    track = store_.get("tracks", id);
  }
  if (track.isNull()) throw ApiError(404, "not-found", "Música não encontrada.");
  Json::Value body;
  body["lyrics"] = Json::Value();
  const auto hash = track["sha256"].asString();
  if (hash.size() != 64 || hash.find_first_not_of("0123456789abcdef") != std::string::npos) return body;
  auto invalid = [] { return ApiError(409, "invalid-official-lyrics", "A legenda oficial está inválida ou pertence a outra gravação."); };
  try {
    const auto path = contained(root / "lyrics", hash + ".official.json");
    if (!fs::exists(path)) return body;
    if (!fs::is_regular_file(path) || fs::file_size(path) > 2 * 1024 * 1024) throw invalid();
    auto lyrics = readJson(path);
    const auto duration = track["duration"].asDouble();
    const auto& cues = lyrics["cues"];
    if (lyrics["schema"] != "krk.official-lyrics/v1" || lyrics["source_sha256"] != hash ||
        !lyrics["duration"].isNumeric() || std::abs(lyrics["duration"].asDouble() - duration) > .05 ||
        !lyrics["authorization"].isString() || lyrics["authorization"].asString().empty() ||
        !lyrics["source"].isString() || !lyrics["source"].asString().starts_with("https://") ||
        !lyrics["text"].isString() || lyrics["text"].asString().empty() || !cues.isArray() || cues.size() > 3000)
      throw invalid();
    double previous = -1;
    for (const auto& cue : cues) {
      if (!cue.isObject() || !cue["start"].isNumeric() || !cue["end"].isNumeric() || !cue["text"].isString() ||
          cue["text"].asString().empty()) throw invalid();
      const auto start = cue["start"].asDouble(), end = cue["end"].asDouble();
      if (!(0 <= start && previous < start && start < end && end <= duration + .05)) throw invalid();
      previous = start;
    }
    lyrics.removeMember("authorization");
    body["lyrics"] = std::move(lyrics);
    return body;
  } catch (const std::exception&) {
    throw invalid();
  }
}
Json::Value Catalog::jobs(){std::lock_guard lock(mutex_);Json::Value body;body["jobs"]=store_.all("jobs");return body;}
Json::Value Catalog::profiles() {
  std::lock_guard lock(mutex_);
  Json::Value body;
  body["profiles"] = store_.all("profiles");
  return body;
}

Json::Value Catalog::createProfile(const Json::Value& input) {
  const auto name = text(input, "name");
  if (!validProfileName(name))
    throw ApiError(422, "invalid-input", "Informe um nome em UTF-8, em uma linha e com até 300 bytes.");

  std::lock_guard lock(mutex_);
  Json::Value profile;
  profile["id"] = uuid();
  profile["name"] = name;
  store_.put("profiles", profile);
  return profile;
}

Json::Value Catalog::profileResults(const std::string& profileId) {
  if (!isCanonicalUuid(profileId)) throw ApiError(422, "invalid-profile-id", "Informe um identificador de perfil local válido.");
  std::lock_guard lock(mutex_);
  if (store_.get("profiles", profileId).isNull())
    throw ApiError(404, "profile-not-found", "Perfil local não encontrado.");
  Json::Value results(Json::arrayValue);
  for (auto result : store_.all("results")) {
    if (result["profile_id"] == profileId) results.append(resultSnapshot(std::move(result)));
  }
  Json::Value body;
  body["results"] = std::move(results);
  return body;
}
Json::Value Catalog::events(Json::Int64 after){std::lock_guard lock(mutex_);Json::Value body;body["events"]=store_.events(after);body["sequence"]=body["events"].empty()?store_.sequence():body["events"][body["events"].size()-1]["sequence"];return body;}
Json::Int64 Catalog::sequence(){std::lock_guard lock(mutex_);return store_.sequence();}
Json::Value Catalog::references(const std::string& id) {
  std::lock_guard lock(mutex_);
  const auto track=store_.get("tracks",id);
  if(track.isNull()) throw ApiError(404,"not-found","Música não encontrada.");
  Json::Value result;
  result["references"]=track.get("references",Json::Value(Json::arrayValue));
  return result;
}
Json::Value Catalog::updateReference(const std::string& id,Json::Value ref,const std::string& removeId) {
  std::lock_guard lock(mutex_);
  auto track=store_.get("tracks",id);
  if(track.isNull()) throw ApiError(404,"not-found","Música não encontrada.");
  for(const auto& other:store_.all("jobs"))
    if(other["track_id"]==id && active(other["state"].asString()))
      throw ApiError(409,"already-processing","Aguarde a preparação ou cancele o trabalho.");
  if(!removeId.empty()) {
    bool found=false;
    for(auto& item:track["references"]) if(item["id"]==removeId && !item.get("removed",false).asBool()){
      found=true;item["removed"]=true;ref=item;
    }
    if(!found)throw ApiError(404,"not-found","Referência não encontrada.");
  } else {
    if(text(ref,"source",1024).empty() || text(ref,"conditions",1024).empty())
      throw ApiError(422,"permission","Informe origem e condições de uso.");
    ref["source_sha256"]=track["sha256"];
    track["references"].append(ref);
  }
  if(ref["kind"]!="comparison-video"){
    if(ref["kind"]=="lyrics")
      for(auto stage:{"transcribe","align"})track["cache_steps"].removeMember(stage);
    for(auto stage:{"melody","reading","publish"})track["cache_steps"].removeMember(stage);
    track["references_changed"]=true;
  }
  store_.transaction([&]{store_.put("tracks",track);store_.event("track.updated",track);});
  return ref;
}

Json::Value Catalog::health() {
    std::lock_guard lock(mutex_);
    Json::Value body;
    body["version"] = "3.0.0-alpha.1";
    body["engine"] = "legacy";
    if (config_.isMember("singing")) {
        body["engine"] = config_["singing"].isMember("rmvpe")
            ? "GAME + SwiftF0 + RMVPE" : "GAME + SwiftF0";
    }
    body["active_job"] = active_;
    body["processing_enabled"] = config_.get("processing_enabled", true);
    body["paused"] = fs::exists(lockRoot_ / "CANCEL");
    body["homologation"] = "pending";
    return body;
}
static std::string lyricsProvider(const Json::Value& input){
  auto name = text(input,"lyrics_provider",32);
  if(name.empty()) return "auto";
  if(name!="auto" && name!="lrclib" && name!="lyrics.ovh" && name!="local")
    throw ApiError(422,"invalid-provider","Fonte de letra inválida.");
  return name;
}
Json::Value Catalog::upload(const fs::path& path,const Json::Value& metadata){
  std::lock_guard lock(mutex_);Json::Value job=metadata;job["lyrics_provider"]=lyricsProvider(metadata);job["title"]=text(metadata,"title");job["artist"]=text(metadata,"artist");language(job);
  job["id"]=uuid();job["kind"]="file";job["state"]="queued";job["next"]="inspect";job["audio"]=utf8(path);job["created_at"]=now();job["config"]=config_;job["steps"]=Json::Value(Json::objectValue);saveJob(job);return job;
}
Json::Value Catalog::link(const Json::Value& input){
  std::lock_guard lock(mutex_);Json::Value job;job["id"]=uuid();job["url"]=text(input,"url",2048);job["youtube_url"]=text(input,"youtube_url",2048);job["title"]=text(input,"title");job["artist"]=text(input,"artist");job["language"]=input.get("language","auto");language(job);
  if(job["url"].asString().empty()&&job["title"].asString().empty())throw ApiError(422,"missing-input","Informe um link ou título.");
  job["kind"]="link";job["state"]="queued";job["next"]="identify";job["created_at"]=now();job["config"]=config_;job["steps"]=Json::Value(Json::objectValue);saveJob(job);return job;
}
Json::Value Catalog::confirm(const std::string& id,const Json::Value& input){
  std::lock_guard lock(mutex_);auto job=store_.get("jobs",id);if(job.isNull())throw ApiError(404,"not-found","Importação não encontrada.");if(job["state"]!="awaiting-confirmation")throw ApiError(409,"not-awaiting","A importação não aguarda confirmação.");
  const auto url=text(input,"url",2048);bool found=false;for(const auto& candidate:job["candidates"])if(candidate["url"]==url){job["confirmed"]=candidate;found=true;break;}
  if(!found)throw ApiError(422,"unknown-candidate","Escolha uma gravação apresentada na busca.");
  if(input.isMember("video")&&!input["video"].isBool())throw ApiError(422,"invalid-video","Opção de vídeo inválida.");
  if(config_["version"]=="studio-3.0" && !config_.get("authorized_download",false).asBool())
    throw ApiError(403,"source-restricted","Download indisponível até a autorização da fonte. Importe um arquivo autorizado.");
  job["lyrics_provider"]=lyricsProvider(input);
  job["video"]=input.get("video",false);job["state"]="queued";job["next"]="download";saveJob(job);return job;
}
Json::Value Catalog::refine(const std::string& id,const Json::Value& input){
  std::lock_guard lock(mutex_);auto job=store_.get("jobs",id);
  if(job.isNull())throw ApiError(404,"not-found","Importação não encontrada.");
  if(job["kind"]!="link"||(active(job["state"].asString())&&job["state"]!="awaiting-confirmation"))throw ApiError(409,"already-processing","Cancele o trabalho antes de alterar a busca.");
  for(const auto* field:{"title","artist","youtube_url"})if(input.isMember(field))job[field]=text(input,field,std::string(field)=="youtube_url"?2048:300);
  job["state"]="queued";job["next"]="identify";job["steps"]=Json::Value(Json::objectValue);job["config"]=config_;
  for(const auto* field:{"cancel_requested","error_code","message","candidates","confirmed","track_id"})job.removeMember(field);
  saveJob(job);return job;
}
Json::Value Catalog::retryJob(const std::string& id){
  std::lock_guard lock(mutex_);auto job=store_.get("jobs",id);
  if(job.isNull())throw ApiError(404,"not-found","Trabalho não encontrado.");
  if(active(job["state"].asString())||!job["track_id"].isNull())throw ApiError(409,"invalid-retry","Use o reprocessamento da música ou cancele o trabalho ativo.");
  job["state"]="queued";job["next"]=job["kind"]=="link"?"identify":"inspect";job["config"]=config_;
  for(const auto* field:{"cancel_requested","error_code","message"})job.removeMember(field);
  saveJob(job);return job;
}
Json::Value Catalog::cancel(const std::string& id){std::lock_guard lock(mutex_);auto job=store_.get("jobs",id);if(job.isNull())throw ApiError(404,"not-found","Trabalho não encontrado.");if(!active(job["state"].asString()))return job;job["cancel_requested"]=true;if(active_==id&&child_){child_->cancel();saveJob(job);}else{job["state"]="cancelled";fail(job,"Trabalho cancelado.","cancelled");}return job;}
Json::Value Catalog::retry(const std::string& id){
  std::lock_guard lock(mutex_);auto track=store_.get("tracks",id);if(track.isNull())throw ApiError(404,"not-found","Música não encontrada.");for(const auto& other:store_.all("jobs"))if(other["track_id"]==id&&active(other["state"].asString()))throw ApiError(409,"already-processing","Já existe um trabalho para esta música.");
  Json::Value job;job["id"]=uuid();job["track_id"]=id;job["lyrics_provider"]=track.get("lyrics_provider","auto");job["title"]=track["title"];job["artist"]=track["artist"];job["language"]=track["language"];job["source_sha256"]=track["sha256"];job["duration"]=track["duration"];job["audio"]=track["original_path"];job["state"]="queued";job["next"]="normalize";job["kind"]="retry";job["created_at"]=now();job["config"]=config_;
  job["steps"]=track["cache_config"]==config_?track["cache_steps"]:Json::Value(Json::objectValue);
  if(config_.isMember("singing")){
    // Upgrade the chart without re-separating a recording with identical inputs.
    auto previous=track["cache_config"];
    for(auto field:{"version","online_lyrics","lyrics_processing_version"})if(config_.isMember(field)) previous[field]=config_[field];
    if((config_["version"]=="studio-2.15" || config_["version"]=="studio-2.16" || config_["version"]=="studio-2.17" || config_["version"]=="studio-3.0") && previous==config_ && track["cache_config"]!=config_)
      for(auto stage:{"normalize","separate"})job["steps"][stage]=track["cache_steps"][stage];
    // Re-read independently supplied files even when the recording is unchanged.
    auto stem = track["sha256"].asString();
    for(auto suffix:{".json",".official.json"}){
      const auto path=contained(root/"lyrics",stem+suffix);
      if(fs::is_regular_file(path))job["text_sources"][suffix]=sha256(path);
    }
    if(job["text_sources"]!=track["text_sources"] || job["language"]=="auto")
      for(auto stage:{"transcribe","align","melody","reading","publish"})job["steps"].removeMember(stage);
  }
  saveJob(job);return job;
}
void Catalog::fail(Json::Value job,const std::string& message,const std::string& code){job["state"]=job.get("cancel_requested",false).asBool()?"cancelled":"failed";job["message"]=message;job["error_code"]=code;saveJob(job);if(!job["track_id"].isNull()){auto track=store_.get("tracks",job["track_id"].asString());if(track["publication"].isNull())track["state"]=job["state"];track["last_error"]=message;store_.put("tracks",track);store_.event("track.updated",track);}}
bool Catalog::validStep(const Json::Value& step){
  if(step.isNull()) return false;
  try {
    for(const auto& artifact : step["artifacts"]){
      const auto path=contained(root,artifact["path"].asString());
      if(!fs::is_regular_file(path) || fs::file_size(path)!=artifact["bytes"].asUInt64() ||
          sha256(path)!=artifact["sha256"].asString()) return false;
    }
    return !step["artifacts"].empty();
  } catch(...) {return false;}
}
std::string Catalog::addArtifact(const fs::path& path,const std::string& kind,const std::string& track,const std::string& hash){Json::Value artifact;artifact["id"]=uuid();artifact["track_id"]=track;artifact["kind"]=kind;artifact["path"]=utf8(fs::relative(path,root));artifact["sha256"]=hash.empty()?sha256(path):hash;artifact["bytes"]=Json::UInt64(fs::file_size(path));store_.put("artifacts",artifact);return artifact["id"].asString();}
fs::path Catalog::checkedArtifact(const Json::Value& record) {
  if (record.isNull()) throw ApiError(404, "not-found", "Artefato não encontrado.");
  const auto path = contained(root, record["path"].asString());
  if (!fs::is_regular_file(path) || fs::file_size(path) != record["bytes"].asUInt64() ||
      sha256(path) != record["sha256"].asString())
    throw ApiError(404, "artifact-changed", "Artefato indisponível ou alterado; reprocesse a faixa.");
  return path;
}
fs::path Catalog::artifact(const std::string& id) {
  std::lock_guard lock(mutex_);
  return checkedArtifact(store_.get("artifacts", id));
}

fs::path Catalog::checkedTrackArtifact(const std::string& id, const std::string& trackId, const char* kind,
                                       std::string* digest) {
  const auto record = store_.get("artifacts", id);
  if (record["id"] != id || record["track_id"] != trackId || record["kind"] != kind)
    throw std::runtime_error("Artifact does not match track or kind");
  const auto path = checkedArtifact(record);
  if (digest) *digest = record["sha256"].asString();
  return path;
}

void Catalog::recoverSolo() {
  for (auto session : store_.all("sessions")) {
    if (session["kind"] != "solo") continue;
    if (soloActive(session)) {
      // Persist the restart guard so another crash during the grace period cannot bypass it.
      session["restart_guard"] = session["state"] == "ready";
      session["state"] = "aborted";
      session["reason"] = "service-restarted";
      store_.put("sessions", session);
    }
    if (session.get("restart_guard", false).asBool()) {
      soloRestartId_ = session["id"].asString();
      soloRestartDeadline_ = SoloClock::now() + std::chrono::milliseconds(session["lease_duration_ms"].asInt64());
    }
  }
}

Json::Value Catalog::soloSnapshot(Json::Value session) const {
  session.removeMember("kind");
  session.removeMember("restart_guard");
  session.removeMember("lease_duration_ms");
  if (soloActive(session)) {
    const auto remaining = std::chrono::duration_cast<std::chrono::milliseconds>(soloExpiry_ - SoloClock::now());
    session["lease_remaining_ms"] = std::max(Json::Int64(remaining.count()), Json::Int64(0));
    if (session["state"] == "draining") session["reason"] = child_ ? "worker-exiting" : "worker-lock-busy";
  }
  return session;
}

Json::Value Catalog::getSolo(const std::string& id) {
  checkSoloId(id);
  auto session = store_.get("sessions", id);
  if (session["kind"] != "solo") throw ApiError(404, "not-found", "Sessão solo não encontrada.");
  return session;
}

Json::Value Catalog::finishSolo(const char* state, const char* reason, const Json::Value* result) {
  auto finished = solo_;
  finished["state"] = state;
  finished["reason"] = reason;
  if (result) {
    store_.transaction([&] {
      store_.put("results", *result);
      store_.put("sessions", finished);
    });
  } else {
    store_.put("sessions", finished);
  }
  if (solo_["state"] == "ready") lease_.release();
  solo_ = Json::Value();
  return soloSnapshot(std::move(finished));
}

void Catalog::expireSolo() {
  const auto current = SoloClock::now();
  if (!solo_.isNull()) {
    if (current >= soloExpiry_) finishSolo("aborted", "client-timeout");
    else if (solo_["state"] == "draining" && current >= soloDrainDeadline_) finishSolo("aborted", "drain-timeout");
  }
  if (!soloRestartId_.empty() && current >= soloRestartDeadline_) {
    auto recovered = store_.get("sessions", soloRestartId_);
    recovered.removeMember("restart_guard");
    store_.put("sessions", recovered);
    soloRestartId_.clear();
  }
}

void Catalog::advanceSolo() {
  if (solo_["state"] != "draining" || !lease_.acquire()) return;
  auto ready = solo_;
  ready["state"] = "ready";
  ready.removeMember("reason");
  try {
    store_.put("sessions", ready);
  } catch (...) {
    lease_.release();
    throw;
  }
  solo_ = std::move(ready);
}

std::pair<Json::Value, bool> Catalog::beginSolo(const std::string& id, const Json::Value& input) {
  checkSoloId(id);
  const auto trackId = text(input, "track_id");
  if (trackId.empty()) throw ApiError(422, "invalid-input", "Informe a faixa da sessão solo.");
  const auto& profileId = input["profile_id"];
  if (input.isMember("profile_id") && (!profileId.isString() || !isCanonicalUuid(profileId.asString())))
    throw ApiError(422, "invalid-profile-id", "Informe um identificador de perfil local válido.");
  std::lock_guard lock(mutex_);
  expireSolo();
  const auto previous = store_.get("sessions", id);
  if (!previous.isNull()) {
    if (previous["kind"] != "solo" || previous["track_id"] != trackId || previous["profile_id"] != profileId)
      throw ApiError(409, "request-conflict", "O identificador já está associado a uma faixa ou perfil diferente.");
    return {soloSnapshot(previous), false};
  }
  if (!profileId.isNull() && store_.get("profiles", profileId.asString()).isNull())
    throw ApiError(404, "profile-not-found", "Perfil local não encontrado.");
  if (!solo_.isNull() || !soloRestartId_.empty())
    throw ApiError(409, "solo-busy", "Já há uma sessão solo ativa ou em recuperação.");
  const auto track = store_.get("tracks", trackId);
  if (track.isNull()) throw ApiError(404, "not-found", "Música não encontrada.");
  const auto& publication = track["publication"];
  const bool practice = track["state"]=="blocked" && publication.get("practice",false).asBool();
  if ((!practice && (track["state"] != "ready" || publication["decision"] != "approved")) ||
      !publication["id"].isString() || publication["id"].asString().empty() ||
      !publication["config_version"].isString())
    throw ApiError(409, "track-not-ready", "A faixa precisa de uma publicação aprovada.");

  Json::Value artifacts;
  std::string referenceVersion;
  try {
    for (const auto* kind : {"instrumental", "prediction"}) {
      const auto& artifactId = publication["artifacts"][kind];
      const bool isPrediction = std::string_view(kind) == "prediction";
      const auto path = checkedTrackArtifact(artifactId.asString(), trackId, kind,
                                             isPrediction ? &referenceVersion : nullptr);
      if (isPrediction) {
        const auto prediction = readJson(path);
        if (prediction["schema"] != "krk.prediction/v2" || prediction["track_id"] != trackId ||
            prediction["time_base"] != "recording-start-seconds")
          throw std::runtime_error("Incompatible prediction");
      }
      artifacts[kind] = artifactId;
    }
  } catch (const std::exception&) {
    throw ApiError(409, "track-not-ready", "A publicação está incompleta ou foi alterada. Reprocesse a faixa.");
  }

  const auto& videoId = track["video_artifact_id"];
  if (videoId.isString() && !videoId.asString().empty()) {
    try {
      checkedTrackArtifact(videoId.asString(), trackId, "video");
      artifacts["video"] = videoId;
    } catch (const std::exception&) {
      // A missing or invalid video must not prevent solo playback.
    }
  }

  Json::Value session;
  session["id"] = id;
  session["kind"] = "solo";
  session["practice"] = practice;
  session["track_id"] = trackId;
  if (!profileId.isNull()) session["profile_id"] = profileId;
  session["publication_id"] = publication["id"];
  session["config_version"] = publication["config_version"];
  session["reference_version"] = referenceVersion;
  session["artifacts"] = std::move(artifacts);
  session["state"] = "draining";
  session["lease_duration_ms"] = Json::Int64(soloLease_.count());
  store_.put("sessions", session);
  solo_ = std::move(session);
  const auto started = SoloClock::now();
  soloExpiry_ = started + soloLease_;
  soloDrainDeadline_ = started + std::chrono::seconds(30);
  if (!child_) advanceSolo();
  return {soloSnapshot(solo_), true};
}

Json::Value Catalog::soloSession(const std::string& id) {
  std::lock_guard lock(mutex_);
  expireSolo();
  return soloSnapshot(getSolo(id));
}

Json::Value Catalog::renewSolo(const std::string& id) {
  std::lock_guard lock(mutex_);
  expireSolo();
  auto session = getSolo(id);
  if (!soloActive(session)) throw ApiError(410, "session-ended", "A sessão solo já terminou.");
  soloExpiry_ = SoloClock::now() + soloLease_;
  return soloSnapshot(std::move(session));
}

Json::Value Catalog::endSolo(const std::string& id) {
  std::lock_guard lock(mutex_);
  expireSolo();
  auto session = getSolo(id);
  if (!soloActive(session)) return soloSnapshot(std::move(session));
  return session["state"] == "ready" ? finishSolo("ended", "completed") : finishSolo("aborted", "cancelled");
}

std::pair<Json::Value, bool> Catalog::saveSoloResult(const std::string& id, const Json::Value& input) {
  checkSoloId(id);
  if (!input.isObject() || input.size() != 3 || !input["prediction_artifact_id"].isString() ||
      !input["scoring_version"].isString() || input["scoring_version"].asString().empty() ||
      !isCanonicalUuid(input["prediction_artifact_id"].asString()) ||
      input.isMember("metrics") == input.isMember("segments"))
    throw ApiError(422, "invalid-result", "Envie o ID da predição, a versão de pontuação e as medidas do trecho.");
  const auto segments = normalizedResultSegments(input);
  std::lock_guard lock(mutex_);
  const auto previous = store_.get("results", id);
  if (!previous.isNull()) {
    if (previous["prediction_artifact_id"] != input["prediction_artifact_id"] ||
        previous["scoring_version"] != input["scoring_version"] || normalizedResultSegments(previous) != segments)
      throw ApiError(409, "result-conflict", "A sessão já tem um resultado diferente.");
    return {resultSnapshot(previous), false};
  }

  expireSolo();
  const auto session = getSolo(id);
  if (session["profile_id"].isNull()) throw ApiError(409, "profile-required", "A sessão precisa de um perfil local.");
  if (session["state"] != "ready") throw ApiError(409, "session-not-completable", "A sessão não pode ser concluída com resultado.");
  if (input["scoring_version"] != "solo-experimental-1" && input["scoring_version"] != "solo-v2" && input["scoring_version"] != "solo-v3" && input["scoring_version"] != "solo-v4" && input["scoring_version"] != "solo-v5" && input["scoring_version"] != "solo-v6" && input["scoring_version"] != "solo-v7")
    throw ApiError(422, "unsupported-scoring-version", "A versão de pontuação informada não é aceita.");
  const auto& predictionId = session["artifacts"]["prediction"];
  if (predictionId != input["prediction_artifact_id"])
    throw ApiError(409, "reference-mismatch", "A predição informada difere da referência da sessão.");

  Json::Value prediction;
  try {
    std::string digest;
    const auto path = checkedTrackArtifact(predictionId.asString(), session["track_id"].asString(), "prediction", &digest);
    if (session["reference_version"] != digest) throw std::runtime_error("Reference hash mismatch");
    prediction = readJson(path);
    const auto& quality = prediction["quality"];
    if (quality["schema"] != "krk.quality/v1" || (quality["melody"]["status"] != "passed" && !(session.get("practice",false).asBool() && prediction.get("practice",false).asBool())) ||
        !finiteNumber(prediction["duration"]) || !prediction["melody_events"].isArray())
      throw std::runtime_error("Reference is not eligible for scoring");
  } catch (const std::exception&) {
    throw ApiError(409, "reference-unavailable", "A referência da sessão está indisponível para avaliação.");
  }

  const double duration = prediction["duration"].asDouble();
  const auto& events = prediction["melody_events"];
  const bool phrase = input["scoring_version"]=="solo-v5";
  const bool hybrid = input["scoring_version"]=="solo-v6";
  const bool beta = input["scoring_version"]=="solo-v7";
  const bool discrete = beta || hybrid || phrase || input["scoring_version"]=="solo-v4";
  if (beta != (prediction["version"]=="studio-3.0") || hybrid != (prediction["version"]=="studio-2.17") ||
      phrase != (prediction["version"]=="studio-2.16") ||
      (input["scoring_version"]=="solo-v4") != (prediction["version"]=="studio-2.15"))
    throw ApiError(422,"unsupported-scoring-version","Mapa incompatível com a fórmula.");
  for (const auto& metrics : segments) {
    const double start = metrics["start_seconds"].asDouble(), end = metrics["end_seconds"].asDouble();
    if (discrete) {
      std::set<std::pair<unsigned,std::string>> expected;
      for (const auto& event: events) {
        if (!eligibleResultEvent(event,start,end,duration)) continue;
        for (const auto& cue: event["techniques"])
          if (cue["id"].isUInt() && cue["start"].asDouble()>=start-.025 && cue["end"].asDouble()<=end)
            expected.emplace(cue["id"].asUInt(),cue["kind"].asString());
      }
      for (const auto& entry : metrics["techniques"])
        if (!expected.erase({entry[0].asUInt(),entry[1].asString()}))
          throw ApiError(422,"invalid-result","Técnica repetida ou fora do mapa.");
      if(!expected.empty()) throw ApiError(422,"invalid-result","Faltam técnicas do trecho.");
    }
    if (end > duration) throw ApiError(422, "invalid-result", "O trecho excede a duração da referência.");
    if (std::none_of(events.begin(), events.end(), [&](const auto& event) {
          return eligibleResultEvent(event, start, end, duration);
        })) throw ApiError(422, "invalid-result", "O trecho não contém eventos melódicos elegíveis.");
  }
  if (SoloClock::now() >= soloExpiry_) {
    expireSolo();
    throw ApiError(409, "session-not-completable", "A concessão da sessão expirou.");
  }

  Json::Value result;
  result["id"] = id;
  result["session_id"] = id;
  for (const auto* key : {"profile_id", "track_id", "publication_id", "reference_version"}) result[key] = session[key];
  result["prediction_artifact_id"] = predictionId;
  result["scoring_version"] = input["scoring_version"];
  result["practice"] = solo_.get("practice",false);
  result["metrics"] = segments[segments.size() - 1];
  if (input.isMember("segments")) result["segments"] = segments;
  result["created_at"] = now();
  finishSolo("ended", "media-ended", &result);
  return {resultSnapshot(std::move(result)), true};
}

void Catalog::tick(){
  std::lock_guard lock(mutex_);
  expireSolo();
  if (child_) {
    if (auto code = child_->poll()) {
      auto job = store_.get("jobs", active_);
      child_.reset();
      lease_.release();
      active_.clear();
      complete(job, *code);
    } else if (!solo_.isNull() || fs::exists(lockRoot_ / "CANCEL")) {
      auto job = store_.get("jobs", active_);
      if (!job.get("pause_requested", false).asBool() && !job.get("cancel_requested", false).asBool()) {
        job["pause_requested"] = true;
        saveJob(job);
        child_->cancel();
      }
    }
    return;
  }
  if (!soloRestartId_.empty()) return;
  if (!solo_.isNull()) { advanceSolo(); return; }
  if(fs::exists(lockRoot_/"CANCEL"))return;
  auto jobs=store_.all("jobs");for(int i=static_cast<int>(jobs.size())-1;i>=0;--i){auto job=jobs[i];if(job["state"]!="queued")continue;const auto stage=job["next"].asString();if(!config_.get("processing_enabled",true).asBool()&&std::find(stages.begin(),stages.end(),stage)!=stages.end())continue;if(!lease_.acquire())return;try{start(job);}catch(const std::exception& error){lease_.release();fail(job,error.what(),"launch-failed");}return;}
}
void Catalog::start(Json::Value job){
  const auto stage=job["next"].asString();
  const auto current=std::find(stages.begin(),stages.end(),stage);
  if(current!=stages.end()){
    if(sha256(fromUtf8(job["audio"].asString()))!=job["source_sha256"].asString())throw std::runtime_error("O original gerenciado foi alterado; importe novamente o arquivo preservado.");
    for(auto previous=stages.begin();previous!=current;++previous)if(!validStep(job["steps"][*previous])){
      job["next"]=*previous;
      for(auto dependent=previous;dependent!=stages.end();++dependent)job["steps"].removeMember(*dependent);
      job["message"]="Uma etapa anterior foi alterada; preparação retomada a partir de "+*previous;
      saveJob(job);lease_.release();return;
    }
  }
  if(stage!="publish"&&validStep(job["steps"][stage])){
    const auto pos=std::find(stages.begin(),stages.end(),stage);if(pos!=stages.end()){job["next"]=*(pos+1);job["message"]="Etapa íntegra reaproveitada: "+stage;saveJob(job);lease_.release();return;}
  }else if(stage!="inspect"&&stage!="identify"&&stage!="download"){
    // Invalid upstream output invalidates every dependent stage in this attempt.
    auto pos=std::find(stages.begin(),stages.end(),stage);for(;pos!=stages.end();++pos)job["steps"].removeMember(*pos);
  }
  Json::Value worker=job;worker["schema"]="krk.worker/v1";worker["job_id"]=job["id"];worker["attempt_id"]=uuid();worker["stage"]=stage;worker["output"]=utf8(root/"attempts"/(worker["attempt_id"].asString()+".partial"));worker["lyrics_root"]=utf8(root/"lyrics");
#ifdef _WIN32
  worker["owner_pid"]=static_cast<Json::Int64>(_getpid());
#else
  worker["owner_pid"]=static_cast<Json::Int64>(getpid());
#endif
  if(worker["language"]=="auto")worker["language"]=Json::Value();
  auto resultPath=[&](const std::string& name){return utf8(contained(root,job["steps"][name]["result"].asString()));};
  if(stage=="separate")worker["audio"]=utf8(contained(root,job["steps"]["normalize"]["directory"].asString())/"normalized.wav");
  const auto transcription = job["config"].get("transcription",Json::Value(Json::objectValue));
  if(stage=="transcribe"||stage=="align"||stage=="melody") {
    const auto commonSource=job["config"].get("audio_source","vocals");
    const auto source=stage=="transcribe"?transcription.get("audio_source",commonSource):commonSource;
    if(source!="original" && source!="vocals")throw std::runtime_error("Fonte de áudio inválida.");
    const bool original=source=="original";
    worker["audio_source"]=source;
    worker["audio"]=utf8(contained(root,job["steps"][original?"normalize":"separate"]["directory"].asString())/(original?"normalized.wav":"vocals.wav"));
  }
  if(stage=="transcribe" && transcription.get("segmentation","native")=="vocal-rms")
    worker["vocal_audio"]=utf8(contained(root,job["steps"]["separate"]["directory"].asString())/"vocals.wav");
  if(stage=="align")worker["transcription"]=resultPath("transcribe");
  if(stage=="align"||stage=="melody"||stage=="transcribe"){
    const auto track=store_.get("tracks",job["track_id"].asString());
    worker["references"]=track.get("references",Json::Value(Json::arrayValue));
    worker["reference_root"]=utf8(root/"references");
    worker["separation"]=resultPath("separate");
    if(stage=="melody")worker["alignment"]=resultPath("align");
  }
  if(stage=="reading")worker["alignment"]=resultPath("align");
  if(stage=="publish")for(const auto& name:stages)if(name!="publish"){worker["stage_results"][name]["path"]=resultPath(name);worker["stage_results"][name]["sha256"]=sha256(fromUtf8(resultPath(name)));}
  const auto jobPath=root/"jobs"/(worker["attempt_id"].asString()+".json");writeJson(jobPath,worker);
  const auto core=job["config"]["python"]["normalize"].asString();auto python=job["config"]["python"].get(stage,core).asString();if(stage=="identify"||stage=="download")python=job["config"]["python"].get("acquisition",core).asString();
  Json::Value attempt;attempt["id"]=worker["attempt_id"];attempt["job_id"]=job["id"];attempt["stage"]=stage;attempt["status"]="running";attempt["output"]=worker["output"];store_.put("attempts",attempt);
  job["attempt_id"]=worker["attempt_id"];job["state"]="processing";job["message"]="";saveJob(job);
  child_=std::make_unique<Child>(std::vector<std::string>{core,utf8(repo_/"workers/supervise.py"),utf8(jobPath),python});active_=job["id"].asString();
}
void Catalog::ingested(Json::Value& job,const Json::Value& data){
  const auto hash=data["sha256"].asString();Json::Value track;
  for(const auto& item:store_.all("tracks"))if(item["sha256"]==hash){track=item;break;}
  Json::Value source;source["kind"]=job["kind"];source["requested_url"]=job["url"];source["confirmed"]=job["confirmed"];source["filename"]=job["filename"];source["declared_title"]=job["title"];source["declared_artist"]=job["artist"];source["identification"]=job["identification"];source["acquisition"]=job["acquisition"];source["youtube_url"]=job["youtube_url"];source["imported_at"]=now();
  if(!track.isNull()){track["sources"].append(source);store_.put("tracks",track);store_.event("track.updated",track);job["track_id"]=track["id"];job["state"]="completed";job["duplicate"]=true;job["next"]="";job["message"]="Conteúdo já existente; origem adicional registrada.";return;}
  const auto incoming=fromUtf8(job["audio"].asString());auto extension=lower(incoming.extension().string());if(extension.size()>8)extension=".audio";
  const auto original=root/"originals"/(hash+extension);
  if(!fs::exists(original)){if(fs::space(root).available<data["bytes"].asUInt64()+1048576)throw std::runtime_error("Espaço insuficiente para preservar o original.");fs::copy_file(incoming,original,fs::copy_options::none);}
  if(sha256(original)!=hash)throw std::runtime_error("Original gerenciado não corresponde ao hash.");
  track["id"]=uuid();track["sha256"]=hash;track["title"]=job["title"].asString().empty()?data["media"]["tags"].get("title",job.get("filename","Sem título")):job["title"];track["artist"]=job["artist"].asString().empty()?data["media"]["tags"].get("artist",""):job["artist"];
  track["lyrics_provider"]=job.get("lyrics_provider","auto");job["title"]=track["title"];job["artist"]=track["artist"];track["language"]=job["language"];track["duration"]=data["media"]["duration"];track["media"]=data["media"];track["original_path"]=utf8(original);track["original_artifact_id"]=addArtifact(original,"original",track["id"].asString(),hash);track["state"]="queued";track["created_at"]=now();track["sources"]=Json::Value(Json::arrayValue);track["sources"].append(source);
  if(!job["download_video"].isNull()){const auto video=fromUtf8(job["download_video"].asString());const auto target=root/"originals"/(hash+".mp4");if(!fs::exists(target))fs::copy_file(video,target);track["video_artifact_id"]=addArtifact(target,"video",track["id"].asString());}
  store_.put("tracks",track);store_.event("track.updated",track);job["track_id"]=track["id"];job["source_sha256"]=hash;job["duration"]=track["duration"];job["audio"]=utf8(original);job["next"]="normalize";job["state"]="queued";
}
void Catalog::published(Json::Value& job,const Json::Value& manifest,const fs::path& directory){
  auto track=store_.get("tracks",job["track_id"].asString());Json::Value publication;publication["id"]=uuid();publication["created_at"]=now();track["references_changed"]=false;track["text_sources"]=job["text_sources"];publication["practice"]=manifest["data"].get("practice",false);publication["decision"]=manifest["data"]["decision"];publication["reasons"]=manifest["data"]["reasons"];publication["metrics"]=manifest["data"]["metrics"];publication["quality"]=manifest["data"].get("quality",Json::Value(Json::objectValue));
  for(const auto& kind:{"vocals","instrumental"}){const auto path=contained(root,job["steps"]["separate"]["directory"].asString())/(std::string(kind)+".wav");publication["artifacts"][kind]=addArtifact(path,kind,track["id"].asString());}
  publication["artifacts"]["prediction"]=addArtifact(directory/"prediction.json","prediction",track["id"].asString());publication["config_version"]=job["config"]["version"];
  for(const auto* stem:{"backing","all_vocals"}){
    auto path=contained(root,job["steps"]["separate"]["directory"].asString())/(std::string(stem)+".wav");
    if(fs::is_regular_file(path))publication["artifacts"][stem]=addArtifact(path,stem,track["id"].asString());
  }
  // A new experimental attempt must not evict an earlier approved publication.
  if(!track["publication"].isNull()&&track["publication"]["decision"]=="approved"&&publication["decision"]!="approved")track["experimental_publication"]=publication;
  else track["publication"]=publication;
  track["state"]=track["publication"]["decision"]=="approved"?"ready":"blocked";track["language"]=job["language"];track["cache_steps"]=job["steps"];track["cache_config"]=job["config"];track["last_error"]=Json::Value();store_.put("tracks",track);store_.event("track.updated",track);job["state"]=publication["decision"]=="approved"?"ready":"blocked";job["reasons"]=publication["reasons"];job["practice"]=publication["practice"];job["next"]="";
}
void Catalog::complete(Json::Value job,int code){
  auto attempt=store_.get("attempts",job["attempt_id"].asString());const auto temporary=fromUtf8(attempt["output"].asString());const auto stage=attempt["stage"].asString();
  attempt["status"]=code==0?"completed":"failed";if(fs::exists(temporary/"supervision.json"))attempt["resources"]=readJson(temporary/"supervision.json");store_.put("attempts",attempt);
  const bool paused = job.get("pause_requested", false).asBool();
  job.removeMember("pause_requested");
  if(job.get("cancel_requested",false).asBool()){fail(job,"Trabalho cancelado.",stage=="download"?"download-interrupted":"cancelled");return;}
  if(paused){job["state"]="queued";job["message"]="Preparação pausada para liberar recursos.";saveJob(job);return;}
  if(code){
    Json::Value diagnostic;if(fs::exists(temporary/"error.json"))try{diagnostic=readJson(temporary/"error.json");}catch(...){}
    job["diagnostic"]=diagnostic;fail(job,diagnostic.get("message","A etapa "+stage+" falhou. Tente novamente.").asString(),diagnostic.get("code","worker-failed").asString());return;
  }
  try{
    auto manifest=readJson(temporary/"manifest.json");if(manifest["schema"]!="krk.worker/v1"||manifest["job_id"]!=job["id"]||manifest["attempt_id"]!=job["attempt_id"]||manifest["stage"]!=stage||manifest["artifacts"].empty())throw std::runtime_error("Manifesto incompatível.");
    for(const auto& file:manifest["artifacts"]){const auto path=contained(temporary,file["path"].asString());if(fs::file_size(path)!=file["bytes"].asUInt64()||sha256(path)!=file["sha256"].asString())throw std::runtime_error("Integridade do artefato não confere.");}
    const auto directory=temporary.parent_path()/job["attempt_id"].asString();fs::rename(temporary,directory);attempt["output"]=utf8(directory);store_.put("attempts",attempt);
    Json::Value step;step["directory"]=utf8(fs::relative(directory,root));step["result"]=utf8(fs::relative(directory/"result.json",root));step["artifacts"]=manifest["artifacts"];for(auto& file:step["artifacts"])file["path"]=utf8(fs::relative(directory/fromUtf8(file["path"].asString()),root));job["steps"][stage]=step;
    const auto& data=manifest["data"];
    store_.transaction([&]{
      if(stage=="identify"){job["candidates"]=data["candidates"];job["identification"]=data;job["state"]="awaiting-confirmation";job["message"]=data.get("message","");}
      else if(stage=="download"){job["audio"]=utf8(contained(directory,data["audio"].asString()));if(!data["video"].isNull())job["download_video"]=utf8(contained(directory,data["video"].asString()));job["acquisition"]=data;if(job["title"].asString().empty())job["title"]=job["confirmed"]["title"];if(job["artist"].asString().empty())job["artist"]=job["confirmed"].get("artist","");job["next"]="inspect";job["state"]="queued";}
      else if(stage=="inspect")ingested(job,data);
      else if(stage=="publish")published(job,manifest,directory);
      else {if(stage=="transcribe"){const auto lang=data["detected_language"].asString();if(lang!="pt"&&lang!="en"&&lang!="ja")throw std::runtime_error("Idioma detectado fora dos idiomas suportados.");job["language"]=lang;}const auto pos=std::find(stages.begin(),stages.end(),stage);job["next"]=*(pos+1);job["state"]="queued";if(!job["track_id"].isNull()){auto track=store_.get("tracks",job["track_id"].asString());track["cache_steps"]=job["steps"];track["cache_config"]=job["config"];if(track["publication"].isNull())track["state"]="processing";store_.put("tracks",track);}}
      saveJob(job);
    });
  }catch(const std::exception& error){attempt["status"]="failed";store_.put("attempts",attempt);fail(job,error.what(),"invalid-artifact");}
}
}
