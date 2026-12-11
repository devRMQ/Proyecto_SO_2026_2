#include "module.hpp"

#include <algorithm>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#ifdef _WIN32
#include <process.h>
#define SOSIM_POPEN _popen
#define SOSIM_PCLOSE _pclose
#define SOSIM_GETPID _getpid
#else
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#define SOSIM_POPEN popen
#define SOSIM_PCLOSE pclose
#define SOSIM_GETPID getpid
#endif

namespace {

using json = nlohmann::json;

template <typename T>
T jget(const json& j, const char* key, T def) {
    if (j.is_object() && j.contains(key) && !j[key].is_null()) return j[key].get<T>();
    return def;
}

std::string trim_newline(std::string s) {
    while (!s.empty() && (s.back() == '\n' || s.back() == '\r' || s.back() == ' ')) s.pop_back();
    return s;
}

// Demostración real de creación de procesos: fork + exec (POSIX) o cmd /C (Windows).
json run_fork_exec(const std::string& message) {
    json out;
    out["enabled"] = true;
    out["mechanism"] =
#ifdef _WIN32
        "CreateProcess-like: _popen(\"cmd /C echo ...\")";
#else
        "fork() + execl(/bin/echo) + waitpid()";
#endif
    out["parent_pid"] = static_cast<int>(SOSIM_GETPID());
    out["message"] = message;

#ifdef _WIN32
    // Fallback portable: no hay fork() en Windows. Se usa un proceso hijo vía cmd.
    std::string safe = message;
    for (char& c : safe) {
        if (c == '"' || c == '&' || c == '|' || c == '<' || c == '>') c = ' ';
    }
    std::string cmd = "cmd /C echo " + safe;
    FILE* pipe = SOSIM_POPEN(cmd.c_str(), "r");
    if (!pipe) {
        out["ok"] = false;
        out["error"] = "No se pudo crear el proceso hijo";
        return out;
    }
    std::string output;
    char buf[256];
    while (std::fgets(buf, sizeof(buf), pipe)) output += buf;
    int status = SOSIM_PCLOSE(pipe);
    out["child_pid"] = -1;
    out["exit_code"] = status;
    out["output"] = trim_newline(output);
    out["ok"] = (status == 0);
    out["note"] = "En Windows el PID del hijo no se expone con este fallback didáctico.";
#else
    int fds[2];
    if (pipe(fds) != 0) {
        out["ok"] = false;
        out["error"] = std::string("pipe() falló: ") + std::strerror(errno);
        return out;
    }

    const pid_t pid = fork();
    if (pid < 0) {
        close(fds[0]);
        close(fds[1]);
        out["ok"] = false;
        out["error"] = std::string("fork() falló: ") + std::strerror(errno);
        return out;
    }

    if (pid == 0) {
        // Hijo: redirige stdout al pipe y reemplaza la imagen con /bin/echo.
        close(fds[0]);
        dup2(fds[1], STDOUT_FILENO);
        close(fds[1]);
        execl("/bin/echo", "echo", message.c_str(), static_cast<char*>(nullptr));
        _exit(127);
    }

    close(fds[1]);
    std::string output;
    char buf[256];
    ssize_t n = 0;
    while ((n = read(fds[0], buf, sizeof(buf) - 1)) > 0) {
        buf[n] = '\0';
        output += buf;
    }
    close(fds[0]);

    int status = 0;
    waitpid(pid, &status, 0);
    out["child_pid"] = static_cast<int>(pid);
    out["exit_code"] = WIFEXITED(status) ? WEXITSTATUS(status) : -1;
    out["output"] = trim_newline(output);
    out["ok"] = (out["exit_code"].get<int>() == 0);
#endif
    return out;
}

// Demostración de hilos reales con std::thread y exclusión mutua.
json run_threads(int workers, int iterations) {
    std::mutex mu;
    long long counter = 0;
    std::vector<long long> per_thread(static_cast<size_t>(workers), 0);
    std::vector<std::thread> threads;
    threads.reserve(static_cast<size_t>(workers));

    const auto t0 = std::chrono::steady_clock::now();
    for (int i = 0; i < workers; ++i) {
        threads.emplace_back([&, i] {
            long long local = 0;
            for (int k = 0; k < iterations; ++k) {
                std::lock_guard<std::mutex> lk(mu);
                ++counter;
                ++local;
            }
            per_thread[static_cast<size_t>(i)] = local;
        });
    }
    for (auto& t : threads) t.join();
    const auto t1 = std::chrono::steady_clock::now();
    const auto elapsed_us =
        std::chrono::duration_cast<std::chrono::microseconds>(t1 - t0).count();

    const long long expected = static_cast<long long>(workers) * iterations;
    json per = json::array();
    for (long long v : per_thread) per.push_back(v);

    return {
        {"enabled", true},
        {"workers", workers},
        {"iterations", iterations},
        {"expected", expected},
        {"observed", counter},
        {"ok", counter == expected},
        {"mutex_protected", true},
        {"elapsed_us", elapsed_us},
        {"per_thread", per},
        {"explanation",
         "Cada hilo ejecuta un bucle y actualiza un contador compartido bajo std::mutex. "
         "El resultado observado debe coincidir con workers * iterations; si no, hubo una carrera."},
    };
}

json build_process_tree(const json& section) {
    struct Node {
        int pid;
        int parent;
        std::string name;
    };
    std::vector<Node> nodes;
    if (section.contains("processes") && section["processes"].is_array() &&
        !section["processes"].empty()) {
        int auto_pid = 1;
        for (const auto& p : section["processes"]) {
            Node n;
            n.pid = jget<int>(p, "pid", auto_pid);
            n.parent = jget<int>(p, "parent_pid", -1);
            n.name = jget<std::string>(p, "name", "P" + std::to_string(n.pid));
            nodes.push_back(n);
            auto_pid = std::max(auto_pid, n.pid) + 1;
        }
    } else {
        nodes = {{1, -1, "Init"}, {2, 1, "Shell"}, {3, 2, "Editor"}, {4, 2, "Compiler"}};
    }

    auto depth_of = [&](int pid) {
        int depth = 0;
        int cur = pid;
        for (int guard = 0; guard < 32; ++guard) {
            auto it = std::find_if(nodes.begin(), nodes.end(),
                                   [&](const Node& n) { return n.pid == cur; });
            if (it == nodes.end() || it->parent < 0 || it->parent == cur) break;
            cur = it->parent;
            ++depth;
        }
        return depth;
    };

    json tree = json::array();
    for (const auto& n : nodes) {
        json children = json::array();
        for (const auto& c : nodes) {
            if (c.parent == n.pid && c.pid != n.pid) children.push_back(c.pid);
        }
        tree.push_back({
            {"pid", n.pid},
            {"name", n.name},
            {"parent_pid", n.parent},
            {"children", children},
            {"depth", depth_of(n.pid)},
        });
    }
    return tree;
}

class ProcessesModule final : public SimModule {
public:
    std::string id() const override { return "processes"; }
    int number() const override { return 1; }
    std::string title() const override { return "Procesos e hilos: fork/exec y threading"; }
    bool implemented() const override { return true; }

    nlohmann::json run(const nlohmann::json& section) const override {
        const int workers = std::max(1, std::min(64, jget<int>(section, "workers", 4)));
        const int iterations =
            std::max(1, std::min(1000000, jget<int>(section, "iterations", 20000)));
        const bool fork_enabled = jget<bool>(section, "fork_exec", true);
        const std::string message =
            jget<std::string>(section, "message", "SO-Sim fork/exec OK");

        json fork_result;
        if (fork_enabled) {
            fork_result = run_fork_exec(message);
        } else {
            fork_result = {{"enabled", false}, {"ok", true},
                           {"note", "Demostración de fork/exec desactivada por el escenario"}};
        }

        json out;
        out["module"] = id();
        out["number"] = number();
        out["title"] = title();
        out["status"] = "ok";
        out["implemented"] = true;
        out["fork_exec"] = fork_result;
        out["threads"] = run_threads(workers, iterations);
        out["process_tree"] = build_process_tree(section);
        out["events"] = json::array({
            {{"event", "fork"}, {"detail", "Se crea un proceso hijo con fork()"},
             {"mechanism", fork_result.value("mechanism", "simulado")}},
            {{"event", "exec"},
             {"detail", "El hijo reemplaza su imagen con /bin/echo mediante execl()"}},
            {{"event", "threads"},
             {"detail", "Se crean " + std::to_string(workers) +
                            " hilos std::thread protegidos por std::mutex"}},
            {{"event", "wait"},
             {"detail", "El padre espera la terminación del hijo con waitpid()"}},
            {{"event", "exit"}, {"detail", "El proceso hijo termina y el padre continúa"}},
        });
        return out;
    }
};

}  // namespace

void register_processes_module() {
    ModuleRegistry::instance().add(std::make_unique<ProcessesModule>());
}
