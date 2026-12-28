#include "catalog.hpp"
#include "mirror_demo.hpp"
#include <drogon/drogon.h>
#include <drogon/MultiPart.h>
#include <drogon/WebSocketController.h>
#include <algorithm>
#include <charconv>
#include <iostream>
#include <fstream>
#include <set>

using namespace krk;
using Request=drogon::HttpRequestPtr;
using Callback=std::function<void(const drogon::HttpResponsePtr&)>;
static std::shared_ptr<Catalog> catalog;

#ifndef KRK_SIGNAL
#define KRK_SIGNAL ""
#endif
static void headers(const drogon::HttpResponsePtr& response){
  response->addHeader("X-Content-Type-Options","nosniff");response->addHeader("X-Frame-Options","DENY");
  response->addHeader("Referrer-Policy","no-referrer");response->addHeader("Cache-Control","no-store");
  response->addHeader("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self' blob:; connect-src 'self'" KRK_SIGNAL "; frame-ancestors 'none'");
}
static void reply(Callback& cb,const Json::Value& body,int status=200){auto response=drogon::HttpResponse::newHttpJsonResponse(body);response->setStatusCode(static_cast<drogon::HttpStatusCode>(status));headers(response);cb(response);}
static void failure(Callback& cb,int status,const std::string& code,const std::string& message){Json::Value body;body["error"]["code"]=code;body["error"]["message"]=message;reply(cb,body,status);}
template<class Action>static void guardedReply(Callback& cb,Action action){try{action();}catch(const ApiError& error){failure(cb,error.status,error.code,error.what());}catch(const std::exception& error){std::cerr<<"Request: "<<error.what()<<'\n';failure(cb,500,"internal-error","Não foi possível concluir a operação. Tente novamente.");}}
template<class Action>static void guarded(Callback& cb,Action action,int status=200){guardedReply(cb,[&]{reply(cb,action(),status);});}
static Json::Value body(const Request& request){auto value=request->getJsonObject();if(!value||!value->isObject())throw ApiError(422,"invalid-json","Envie um objeto JSON válido.");return *value;}
static drogon::HttpResponsePtr mediaResponse(const fs::path& path,const Request& request){
  const auto size=fs::file_size(path);const auto range=request->getHeader("range");
  drogon::HttpResponsePtr response;
  if(range.empty()) response=drogon::HttpResponse::newFileResponse(utf8(path));
  if(!range.empty()){
    auto number=[](std::string_view value){size_t result=0;auto parsed=std::from_chars(value.data(),value.data()+value.size(),result);if(value.empty()||parsed.ec!=std::errc()||parsed.ptr!=value.data()+value.size())throw std::invalid_argument("range");return result;};
    try{
      if(!range.starts_with("bytes=")||range.find(',')!=std::string::npos||!size)throw std::invalid_argument("range");
      const std::string_view values(range.data()+6,range.size()-6);const auto dash=values.find('-');if(dash==values.npos)throw std::invalid_argument("range");
      size_t start=0,end=size-1;
      if(dash==0){const auto suffix=number(values.substr(1));if(!suffix)throw std::invalid_argument("range");start=size-std::min(size,suffix);}
      else{start=number(values.substr(0,dash));if(dash+1<values.size())end=std::min(size-1,number(values.substr(dash+1)));}
      if(start>=size||end<start)throw std::invalid_argument("range");
      // Bound open-ended browser probes. Seeking can cancel a sendfile in flight.
      if (dash+1==values.size()) end=start+std::min<size_t>(size-start,512*1024)-1;
      if(end-start<512*1024) {
        std::ifstream input(path,std::ios::binary);
        std::string data(end-start+1,'\0');
        if(!input.seekg(start).read(data.data(),data.size())) throw std::runtime_error("Media read failed");
        response=drogon::HttpResponse::newHttpResponse();
        response->setStatusCode(drogon::k206PartialContent);
        response->setContentTypeCode(drogon::HttpResponse::newFileResponse(utf8(path),start,1)->contentType());
        response->addHeader("Content-Range","bytes "+std::to_string(start)+"-"+std::to_string(end)+"/"+std::to_string(size));
        response->setBody(std::move(data));
      } else response=drogon::HttpResponse::newFileResponse(utf8(path),start,end-start+1);
    }catch(const std::invalid_argument&){response=drogon::HttpResponse::newHttpResponse();response->setStatusCode(drogon::k416RequestedRangeNotSatisfiable);response->addHeader("Content-Range","bytes */"+std::to_string(size));}
  }
  response->addHeader("Accept-Ranges","bytes");headers(response);return response;
}
static bool local(const Request& request, const std::string& portSuffix, bool allowDevelopmentProxy = true) {
  const auto peer = request->peerAddr().toIp();
  if ((peer != "127.0.0.1" && peer != "::1") || request->getHeader("sec-fetch-site") == "cross-site") return false;
  const auto host = request->getHeader("host");
  const bool defaultHttpPort = portSuffix == ":80";
  std::string sameOrigin;
  for (const auto* allowed : {"127.0.0.1", "localhost", "[::1]"}) {
    if (host != allowed + portSuffix && !(defaultHttpPort && host == allowed)) continue;
    sameOrigin = std::string("http://") + allowed;
    if (!defaultHttpPort) sameOrigin += portSuffix;
    break;
  }
  static const std::set<std::string> developmentOrigins = {
    "http://127.0.0.1:5174", "http://localhost:5174", "http://127.0.0.1:4174", "http://localhost:4174"
  };
  // The development proxy can forward its own Host header to the service.
  if (sameOrigin.empty() && !(allowDevelopmentProxy && developmentOrigins.contains("http://" + host))) return false;
  const auto origin = request->getHeader("origin");
  return origin.empty() || origin == sameOrigin || (allowDevelopmentProxy && developmentOrigins.contains(origin));
}

static void runMirrorDemo(const fs::path& manifest, const fs::path& web, int port) {
  if (manifest.empty() || !fs::is_regular_file(web / "index.html"))
    throw std::runtime_error("Mirror demo requires a manifest and an explicit web build directory");
  const auto demo = std::make_shared<const MirrorDemo>(manifest, web);
  auto& app = drogon::app();
  app.setThreadNum(1).setClientMaxBodySize(4096).setClientMaxWebSocketMessageSize(4096)
      .setDocumentRoot(utf8(web)).addListener("127.0.0.1", port);
  app.registerPreRoutingAdvice([portSuffix = ":" + std::to_string(port)](
      const Request& request, drogon::AdviceCallback&& reject, drogon::AdviceChainCallback&& next) {
    Callback denied = [&](const drogon::HttpResponsePtr& response) { reject(response); };
    if (!local(request, portSuffix, false) || (request->method() != drogon::Get && request->method() != drogon::Head)) {
      failure(denied, 403, "forbidden", "A demonstração só pode ser consultada neste computador.");
      return;
    }
    const auto& path = request->path();
    if ((path == "/api" || path.starts_with("/api/")) && path != "/api/demo/mirror" &&
        !path.starts_with("/api/demo/mirror/artifacts/")) {
      failure(denied, 404, "not-found", "Rota indisponível na demonstração.");
      return;
    }
    next();
  });
  app.registerPostHandlingAdvice([](const Request&, const drogon::HttpResponsePtr& response) { headers(response); });
  app.registerHandler("/api/demo/mirror", [demo](const Request&, Callback&& cb) {
    reply(cb, demo->snapshot());
  }, {drogon::Get});
  app.registerHandler("/api/demo/mirror/artifacts/{1}", [demo](const Request& request, Callback&& cb, const std::string& kind) {
    guardedReply(cb, [&] {
      const auto path = demo->checkedAsset(kind);
      if (path.empty()) throw ApiError(404, "not-found", "Artefato indisponível na demonstração.");
      cb(mediaResponse(path, request));
    });
  }, {drogon::Get});
  std::cout << "KRK demonstração MIRROR http://127.0.0.1:" << port << '\n';
  app.run();
}

class Events:public drogon::WebSocketController<Events>{
 public:
  void handleNewMessage(const drogon::WebSocketConnectionPtr&,std::string&&,const drogon::WebSocketMessageType&)override{}
  void handleNewConnection(const Request&,const drogon::WebSocketConnectionPtr& connection)override{if(!catalog){connection->shutdown();return;}auto sequence=catalog->sequence();Json::Value value;value["schema"]="krk.events/v1";value["sequence"]=sequence;connection->send(json(value));connections.insert(connection);}
  void handleConnectionClosed(const drogon::WebSocketConnectionPtr& connection)override{connections.erase(connection);}
  WS_PATH_LIST_BEGIN
  WS_PATH_ADD("/api/events/ws");
  WS_PATH_LIST_END
  static inline std::set<drogon::WebSocketConnectionPtr> connections;
};

#ifdef _WIN32
int wmain(int argc,wchar_t** argv){
#else
int main(int argc,char** argv){
#endif
  try{
    fs::path repo=fs::weakly_canonical(KRK_REPO_ROOT),root=repo/".local/data",configPath=repo/".local/config.json",web=repo/"apps/web/dist";
    fs::path demoManifest;
    bool demoRequested = false, explicitWeb = false;
    int port=8766;
    if ((argc - 1) % 2 != 0) throw std::runtime_error("Missing command option value");
    for (int i = 1; i + 1 < argc; i += 2) {
      const auto option = utf8(fs::path(argv[i]));
      if (option == "--root") root = fs::path(argv[i+1]);
      else if (option == "--config") configPath = fs::path(argv[i+1]);
      else if (option == "--web") {
        web = fs::path(argv[i+1]);
        explicitWeb = true;
      } else if (option == "--demo-manifest") {
        demoManifest = fs::path(argv[i+1]);
        demoRequested = true;
      }
      else if (option == "--port") {
        const auto value = utf8(fs::path(argv[i+1]));
        const auto parsed = std::from_chars(value.data(), value.data() + value.size(), port);
        if (parsed.ec != std::errc() || parsed.ptr != value.data() + value.size() || port < 1 || port > 65535)
          throw std::runtime_error("Invalid HTTP port; expected an integer from 1 to 65535");
      } else throw std::runtime_error("Unknown command option");
    }
    if (demoRequested) {
      if (!explicitWeb || port == 8766) throw std::runtime_error("Mirror demo requires --web and a separate --port");
      runMirrorDemo(demoManifest, web, port);
      return 0;
    }
    auto config=readJson(configPath);catalog=std::make_shared<Catalog>(root,config,repo);
    auto& app=drogon::app();app.setThreadNum(1).setClientMaxBodySize(1024ULL*1024*1024).setClientMaxMemoryBodySize(1024*1024).setClientMaxWebSocketMessageSize(4096).setUploadPath(utf8(root/"staging")).addListener("127.0.0.1",port);
    if(fs::is_directory(web))app.setDocumentRoot(utf8(web));
    app.registerPreRoutingAdvice([portSuffix = ":" + std::to_string(port)](const Request& request,drogon::AdviceCallback&& reject,drogon::AdviceChainCallback&& next){
      if(!local(request, portSuffix)||((request->method()!=drogon::Get&&request->method()!=drogon::Head)&&request->getHeader("x-krk-client")!="web")){
        Json::Value error;error["error"]["code"]="forbidden";error["error"]["message"]="Acesso administrativo permitido apenas neste computador.";auto response=drogon::HttpResponse::newHttpJsonResponse(error);response->setStatusCode(drogon::k403Forbidden);headers(response);reject(response);return;
      }next();
    });
    app.registerPostHandlingAdvice([](const Request&,const drogon::HttpResponsePtr& response){headers(response);});
    app.registerHandler("/api/health",[](const Request&,Callback&& cb){guarded(cb,[]{return catalog->health();});},{drogon::Get});
    app.registerHandler("/api/tracks",[](const Request& request,Callback&& cb){guarded(cb,[&]{return catalog->tracks(request->getParameter("q"),request->getParameter("language"),request->getParameter("state"));});},{drogon::Get});
    app.registerHandler("/api/tracks/{1}",[](const Request&,Callback&& cb,const std::string& id){guarded(cb,[&]{return catalog->detail(id);});},{drogon::Get});
    app.registerHandler("/api/tracks/{1}/official-lyrics",[](const Request&,Callback&& cb,const std::string& id){guarded(cb,[&]{return catalog->officialLyrics(id);});},{drogon::Get});
    app.registerHandler("/api/jobs",[](const Request&,Callback&& cb){guarded(cb,[]{return catalog->jobs();});},{drogon::Get});
    app.registerHandler("/api/profiles", [](const Request&, Callback&& cb) {
      guarded(cb, [] { return catalog->profiles(); });
    }, {drogon::Get});
    app.registerHandler("/api/profiles", [](const Request& request, Callback&& cb) {
      guarded(cb, [&] { return catalog->createProfile(body(request)); }, 201);
    }, {drogon::Post});
    app.registerHandler("/api/profiles/{1}/results", [](const Request&, Callback&& cb, const std::string& id) {
      guarded(cb, [&] { return catalog->profileResults(id); });
    }, {drogon::Get});
    app.registerHandler("/api/solo-sessions/{1}", [](const Request& request, Callback&& cb, const std::string& id) {
      guardedReply(cb, [&] {
        auto [session, created] = catalog->beginSolo(id, body(request));
        reply(cb, session, created ? 201 : 200);
      });
    }, {drogon::Put});
    app.registerHandler("/api/solo-sessions/{1}", [](const Request&, Callback&& cb, const std::string& id) {
      guarded(cb, [&] { return catalog->soloSession(id); });
    }, {drogon::Get});
    app.registerHandler("/api/solo-sessions/{1}/renew", [](const Request&, Callback&& cb, const std::string& id) {
      guarded(cb, [&] { return catalog->renewSolo(id); });
    }, {drogon::Post});
    app.registerHandler("/api/solo-sessions/{1}", [](const Request&, Callback&& cb, const std::string& id) {
      guarded(cb, [&] { return catalog->endSolo(id); });
    }, {drogon::Delete});
    app.registerHandler("/api/solo-sessions/{1}/result", [](const Request& request, Callback&& cb, const std::string& id) {
      guardedReply(cb, [&] {
        if (request->body().size() > 65536) throw ApiError(413, "result-too-large", "O resultado excede 64 KiB.");
        if (request->body().size() > 8192 && (!request->getJsonObject() || !request->getJsonObject()->isObject() || ((*request->getJsonObject())["scoring_version"] != "solo-v4" && (*request->getJsonObject())["scoring_version"] != "solo-v5" && (*request->getJsonObject())["scoring_version"] != "solo-v6" && (*request->getJsonObject())["scoring_version"] != "solo-v7"))) throw ApiError(413, "result-too-large", "O resultado deve ter até 8 KiB.");
        if (request->getContentType() != drogon::CT_APPLICATION_JSON)
          throw ApiError(415, "unsupported-media-type", "Envie o resultado como application/json.");
        auto [result, created] = catalog->saveSoloResult(id, body(request));
        reply(cb, result, created ? 201 : 200);
      });
    }, {drogon::Put});
    app.registerHandler("/api/events",[](const Request& request,Callback&& cb){guarded(cb,[&]{auto after=request->getParameter("after");return catalog->events(after.empty()?0:std::stoll(after));});},{drogon::Get});
    app.registerHandler("/api/imports/file",[](const Request& request,Callback&& cb){guarded(cb,[&]{
      drogon::MultiPartParser parser;if(parser.parse(request)!=0||parser.getFiles().size()!=1)throw ApiError(422,"invalid-file","Escolha um arquivo de áudio.");
      const auto& file=parser.getFiles()[0];const auto filename=file.getFileName();const auto extension=fromUtf8(filename).extension().string();
      static const std::set<std::string> extensions={".mp3",".wav",".flac",".ogg",".m4a",".mp4",".aac"};std::string lower=extension;std::transform(lower.begin(),lower.end(),lower.begin(),[](unsigned char c){return std::tolower(c);});
      if(!extensions.contains(lower))throw ApiError(422,"unsupported-format","Formato não suportado. Use MP3, WAV, FLAC, OGG, M4A, AAC ou MP4.");
      if(fs::space(catalog->root).available<file.fileLength()*2+1048576)throw ApiError(507,"no-space","Espaço insuficiente para importar esta música.");
      const auto destination=catalog->root/"staging"/(uuid()+lower);if(file.saveAs(utf8(destination))!=0)throw ApiError(500,"upload-failed","Não foi possível armazenar o arquivo.");
      Json::Value input;for(const auto* field:{"title","artist","language","lyrics_provider"}){auto it=parser.getParameters().find(field);if(it!=parser.getParameters().end())input[field]=it->second;}
      input["filename"]=filename;return catalog->upload(destination,input);
    },202);},{drogon::Post});
    app.registerHandler("/api/tracks/{1}/references",[](const Request&,Callback&& cb,const std::string& id){
      guarded(cb,[&]{return catalog->references(id);});
    },{drogon::Get});
    app.registerHandler("/api/tracks/{1}/references/{2}",[](const Request&,Callback&& cb,const std::string& id,const std::string& ref){
      guarded(cb,[&]{return catalog->updateReference(id,Json::Value(),ref);});
    },{drogon::Delete});
    app.registerHandler("/api/tracks/{1}/references",[](const Request& req,Callback&& cb,const std::string& id){
      guarded(cb,[&]{
        Json::Value ref; ref["id"]=uuid();
        if(req->getJsonObject()){
          auto data=body(req);
          if(data["kind"]!="comparison-video"||!data["source"].asString().starts_with("https://"))
            throw ApiError(422,"reference","Informe um vídeo HTTPS de comparação.");
          ref["kind"]="comparison-video";ref["source"]=data["source"];ref["conditions"]=data.get("conditions","Somente comparação");
          return catalog->updateReference(id,ref);
        }
        drogon::MultiPartParser form;
        if(form.parse(req)!=0||form.getFiles().size()!=1)
          throw ApiError(422,"reference","Selecione uma referência.");
        const auto& file=form.getFiles().front();
        const auto& fields=form.getParameters();
        if(!fields.contains("confirmed")||fields.at("confirmed")!="true"||!file.fileLength()||file.fileLength()>2097152)
          throw ApiError(422,"reference","Confirme a gravação e selecione um arquivo de até 2 MiB.");
        auto suffix=fromUtf8(file.getFileName()).extension().string();
        std::transform(suffix.begin(),suffix.end(),suffix.begin(),[](unsigned char c){return std::tolower(c);});
        const std::set<std::string> allowed={".lrc",".elrc",".srt",".ttml",".ass",".ssa",".mid",".midi",".txt",".vtt"};
        if(!allowed.contains(suffix))throw ApiError(422,"reference","Formato de referência inválido.");
        ref["kind"]=suffix==".mid"||suffix==".midi"||(suffix==".txt"&&fields.contains("chart"))?"melody":"lyrics";
        for(auto key:{"source","conditions","offset","midi_track","ultrastar_voice"})
          if(fields.contains(key))ref[key]=fields.at(key);
        if(fields.contains("provider") && (fields.at("provider")=="lrclib" || fields.at("provider")=="lyrics.ovh")) {
          ref["provider"]=fields.at("provider");
          ref["authorized"]=false;
        }
        fs::create_directories(catalog->root/"references");
        const auto filename=ref["id"].asString()+suffix;
        auto destination=catalog->root/"references"/filename;
        if(file.saveAs(utf8(destination))!=0)throw ApiError(500,"reference","Falha ao guardar o arquivo.");
        try{
          ref["file"]=filename;ref["sha256"]=sha256(destination);
          return catalog->updateReference(id,ref);
        }catch(...){std::error_code ec;fs::remove(destination,ec);throw;}
      },202);
    },{drogon::Post});
    app.registerHandler("/api/imports/link",[](const Request& request,Callback&& cb){guarded(cb,[&]{return catalog->link(body(request));},202);},{drogon::Post});
    app.registerHandler("/api/jobs/{1}/confirm",[](const Request& request,Callback&& cb,const std::string& id){guarded(cb,[&]{return catalog->confirm(id,body(request));},202);},{drogon::Post});
    app.registerHandler("/api/jobs/{1}/refine",[](const Request& request,Callback&& cb,const std::string& id){guarded(cb,[&]{return catalog->refine(id,body(request));},202);},{drogon::Post});
    app.registerHandler("/api/jobs/{1}/retry",[](const Request&,Callback&& cb,const std::string& id){guarded(cb,[&]{return catalog->retryJob(id);},202);},{drogon::Post});
    app.registerHandler("/api/jobs/{1}/cancel",[](const Request&,Callback&& cb,const std::string& id){guarded(cb,[&]{return catalog->cancel(id);});},{drogon::Post});
    app.registerHandler("/api/tracks/{1}/retry",[](const Request&,Callback&& cb,const std::string& id){guarded(cb,[&]{return catalog->retry(id);},202);},{drogon::Post});
    app.registerHandler("/api/artifacts/{1}",[](const Request& request,Callback&& cb,const std::string& id){try{cb(mediaResponse(catalog->artifact(id),request));}catch(const ApiError& error){failure(cb,error.status,error.code,error.what());}catch(...){failure(cb,404,"not-found","Artefato indisponível.");}},{drogon::Get});
    app.getLoop()->runEvery(.5,[]{static Json::Int64 previous=-1;const auto current=catalog->sequence();if(current!=previous){Json::Value event;event["schema"]="krk.events/v1";event["sequence"]=current;for(const auto& connection:Events::connections)connection->send(json(event));previous=current;}});
    std::cout<<"KRK http://127.0.0.1:"<<port<<'\n';app.run();catalog.reset();
  }catch(const std::exception& error){std::cerr<<error.what()<<'\n';return 1;}
}
