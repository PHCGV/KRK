#include "process.hpp"
#include <chrono>
#include <stdexcept>
#include <thread>
#ifndef _WIN32
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <sys/file.h>
#include <sys/wait.h>
#include <unistd.h>
extern char** environ;
#endif

namespace krk {
Lease::Lease(const fs::path& path) {
  fs::create_directories(path.parent_path());
#ifdef _WIN32
  handle_=CreateFileW(path.c_str(),GENERIC_READ|GENERIC_WRITE,FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,OPEN_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
  if(handle_==INVALID_HANDLE_VALUE)throw std::runtime_error("Cannot open worker lock");
#else
  fd_=open(path.c_str(),O_CREAT|O_RDWR|O_CLOEXEC,0600);
  if(fd_<0)throw std::runtime_error("Cannot open worker lock");
#endif
}
Lease::~Lease(){release();
#ifdef _WIN32
  CloseHandle(handle_);
#else
  close(fd_);
#endif
}
bool Lease::acquire(){if(held_)return true;
#ifdef _WIN32
  OVERLAPPED overlap{};held_=LockFileEx(handle_,LOCKFILE_EXCLUSIVE_LOCK|LOCKFILE_FAIL_IMMEDIATELY,0,1,0,&overlap)!=0;
#else
  held_=flock(fd_,LOCK_EX|LOCK_NB)==0;
#endif
  return held_;
}
void Lease::release(){if(!held_)return;
#ifdef _WIN32
  OVERLAPPED overlap{};UnlockFileEx(handle_,0,1,0,&overlap);
#else
  flock(fd_,LOCK_UN);
#endif
  held_=false;
}
#ifdef _WIN32
static std::wstring quote(const std::string& arg) {
  std::wstring result=L"\"";size_t slashes=0;
  for(wchar_t c:fromUtf8(arg).wstring()) {
    if(c==L'\\'){slashes++;continue;}
    result.append(c==L'"'?slashes*2+1:slashes,L'\\');result+=c;slashes=0;
  }
  result.append(slashes*2,L'\\');return result+L"\"";
}
#endif
Child::Child(const std::vector<std::string>& args) {
#ifdef _WIN32
  SECURITY_ATTRIBUTES sa{sizeof(sa),nullptr,TRUE};HANDLE read=nullptr;
  if(!CreatePipe(&read,&input_,&sa,0))throw std::runtime_error("Cannot create worker pipe");
  SetHandleInformation(input_,HANDLE_FLAG_INHERIT,0);
  std::wstring command;for(const auto& arg:args){if(!command.empty())command+=L' ';command+=quote(arg);}
  STARTUPINFOW si{};si.cb=sizeof(si);si.dwFlags=STARTF_USESTDHANDLES;si.hStdInput=read;si.hStdOutput=GetStdHandle(STD_OUTPUT_HANDLE);si.hStdError=GetStdHandle(STD_ERROR_HANDLE);
  PROCESS_INFORMATION pi{};
  const bool ok=CreateProcessW(nullptr,command.data(),nullptr,nullptr,TRUE,CREATE_NO_WINDOW,nullptr,nullptr,&si,&pi);
  CloseHandle(read);if(!ok){CloseHandle(input_);throw std::runtime_error("Cannot launch worker");}
  process_=pi.hProcess;CloseHandle(pi.hThread);
#else
  int pipes[2];if(pipe2(pipes,O_CLOEXEC)!=0)throw std::runtime_error("Cannot create worker pipe");
  posix_spawn_file_actions_t actions;posix_spawn_file_actions_init(&actions);
  posix_spawn_file_actions_adddup2(&actions,pipes[0],STDIN_FILENO);
  posix_spawn_file_actions_addclose(&actions,pipes[0]);posix_spawn_file_actions_addclose(&actions,pipes[1]);
  std::vector<char*> argv;for(const auto& arg:args)argv.push_back(const_cast<char*>(arg.c_str()));argv.push_back(nullptr);
  const int status=posix_spawnp(&pid_,argv[0],&actions,nullptr,argv.data(),environ);
  posix_spawn_file_actions_destroy(&actions);close(pipes[0]);
  if(status){close(pipes[1]);throw std::runtime_error("Cannot launch worker");}input_=pipes[1];
#endif
}
std::optional<int> Child::poll(){if(exit_)return exit_;
#ifdef _WIN32
  if(WaitForSingleObject(process_,0)==WAIT_OBJECT_0){DWORD code;GetExitCodeProcess(process_,&code);exit_=static_cast<int>(code);}
#else
  int status=0;const auto result=waitpid(pid_,&status,WNOHANG);
  if(result==pid_)exit_=WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);
  else if(result<0)exit_=1;
#endif
  return exit_;
}
void Child::cancel(){
#ifdef _WIN32
  if(input_){CloseHandle(input_);input_=nullptr;}
#else
  if(input_>=0){close(input_);input_=-1;}
#endif
}
Child::~Child(){cancel();for(int i=0;i<60&&!poll();i++)std::this_thread::sleep_for(std::chrono::milliseconds(100));
  if(!poll()){
#ifdef _WIN32
    TerminateProcess(process_,1);WaitForSingleObject(process_,5000);
#else
    kill(pid_,SIGKILL);int status;waitpid(pid_,&status,0);
#endif
  }
#ifdef _WIN32
  if(process_)CloseHandle(process_);
#endif
}
}
