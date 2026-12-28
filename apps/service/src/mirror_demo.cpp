#include "mirror_demo.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace krk {
namespace {
constexpr auto demoSchema = "krk.demo-mirror/v1";
constexpr auto trackId = "mirror-demo";
constexpr auto sourceHash = "9b642f2b542f3ecfbde077fb1348bf2259d9116b98049122ab2637ee928e5142";
constexpr auto instrumentalHash = "c070d77b39c4e2220b3af062fac57af9d54bbae876809abac6983a035c30a786";
constexpr double recordingDuration = 179.768912;

bool within(const fs::path& path, const fs::path& directory) {
  return std::mismatch(directory.begin(), directory.end(), path.begin(), path.end()).first == directory.end();
}

bool isSha256(const std::string& digest) {
  return digest.size() == 64 && digest.find_first_not_of("0123456789abcdef") == digest.npos;
}
}

MirrorDemo::MirrorDemo(const fs::path& manifestPath, const fs::path& webRoot) {
  const auto manifestFile = fs::canonical(manifestPath);
  const auto web = fs::canonical(webRoot);
  const auto package = manifestFile.parent_path();
  if (within(manifestFile, web)) throw std::runtime_error("Mirror demo manifest must be outside the web root");
  const auto manifest = readJson(manifestFile);
  if (!manifest.isObject() || manifest["schema"] != demoSchema || manifest["source_sha256"] != sourceHash)
    throw std::runtime_error("Mirror demo manifest does not match the pinned recording");
  const auto& artifacts = manifest["artifacts"];
  if (!artifacts.isObject()) throw std::runtime_error("Mirror demo manifest is missing its artifacts");

  for (const std::string kind : {"instrumental", "prediction", "guide"}) {
    const auto& entry = artifacts[kind];
    if (kind == "guide" && entry.isNull()) continue;
    if (!entry.isObject() || !entry["path"].isString() || !entry["sha256"].isString())
      throw std::runtime_error("Mirror demo artifact is missing its path or digest: " + kind);
    const auto digest = entry["sha256"].asString();
    if (!isSha256(digest) || (kind == "instrumental" && digest != instrumentalHash))
      throw std::runtime_error("Mirror demo must use the pinned instrumental 08 and valid digests");
    const auto path = contained(package, entry["path"].asString());
    if (within(path, web) || !fs::is_regular_file(path) || path.extension() != (kind == "prediction" ? ".json" : ".wav"))
      throw std::runtime_error("Mirror demo artifact path or extension is invalid: " + kind);
    const auto bytes = fs::file_size(path);
    if (!bytes || sha256(path) != digest)
      throw std::runtime_error("Mirror demo artifact digest did not match: " + kind);
    assets_.emplace(kind, Asset{path, digest, bytes});
    snapshot_["artifacts"][kind] = "/api/demo/mirror/artifacts/" + kind;
  }

  const auto prediction = readJson(assets_.at("prediction").path);
  if (!prediction.isObject() || prediction["schema"] != "krk.prediction/v2" || prediction["track_id"] != trackId ||
      prediction["time_base"] != "recording-start-seconds" || prediction["decision"] == "approved" ||
      !prediction["lyrics_lines"].isArray() || !prediction["melody_events"].isArray())
    throw std::runtime_error("Mirror demo requires the experimental prediction for the pinned recording");
  const auto& quality = prediction["quality"];
  if (!quality.isObject() || quality["schema"] != "krk.quality/v1" || quality["alignment"]["status"] == "passed" ||
      quality["melody"]["status"] == "passed")
    throw std::runtime_error("Mirror demo alignment and notes must remain experimental");
  const auto& lyrics = prediction["lyrics_provenance"]["manifest"];
  if (!lyrics.isObject() || !lyrics["authorized"].isBool() || lyrics["authorized"].asBool() ||
      (lyrics.isMember("source_sha256") && lyrics["source_sha256"] != sourceHash))
    throw std::runtime_error("Mirror demo requires local experimental lyrics for the pinned recording");
  const auto& duration = prediction["duration"];
  if (!duration.isNumeric() || !std::isfinite(duration.asDouble()) || std::abs(duration.asDouble() - recordingDuration) > 0.05)
    throw std::runtime_error("Mirror demo prediction duration does not match the whole recording");

  snapshot_["schema"] = demoSchema;
  snapshot_["track_id"] = trackId;
  snapshot_["title"] = "MIRROR";
  snapshot_["mode"] = "experimental";
  snapshot_["source_sha256"] = sourceHash;
  snapshot_["duration"] = recordingDuration;
}

fs::path MirrorDemo::checkedAsset(const std::string& kind) const {
  const auto found = assets_.find(kind);
  if (found == assets_.end()) return {};
  const auto& asset = found->second;
  std::error_code error;
  if (fs::canonical(asset.path, error) != asset.path || error || !fs::is_regular_file(asset.path) ||
      fs::file_size(asset.path) != asset.bytes || sha256(asset.path) != asset.digest)
    return {};
  return asset.path;
}
}
