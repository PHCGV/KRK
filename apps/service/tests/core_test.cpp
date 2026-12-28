#include "storage.hpp"
#include <cassert>
#include <iostream>

int main() {
    const auto root = std::filesystem::temp_directory_path() / ("krk-test-" + krk::uuid());
    std::filesystem::create_directories(root);
    {
        krk::Store store(root / "catalog.sqlite");
        Json::Value track;
        track["id"] = "one";
        track["sha256"] = "abc";
        track["title"] = "日本語 ' ; teste";
        store.put("tracks", track);
        assert(store.get("tracks", "one")["title"] == track["title"]);
        assert(store.all("tracks").size() == 1);
        store.event("track.updated", track);
        assert(store.events(0).size() == 1);
    }
    {
        krk::Store store(root / "catalog.sqlite");
        assert(store.all("tracks").size() == 1);
        assert(store.events(1).empty());
    }
    krk::writeJson(root / "sample.json", Json::Value("value"));
    assert(krk::readJson(root / "sample.json").asString() == "value");
    bool rejected = false;
    try { krk::contained(root, "../outside"); } catch (...) { rejected = true; }
    assert(rejected);
    const auto digest = krk::sha256(root / "sample.json");
    assert(digest.size() == 64);
    std::filesystem::remove_all(root);
    std::cout << "PASS: persistence, SQL values, event sequence, confined paths and digest\n";
}
