#include "module.hpp"

#include <algorithm>
#include <cmath>
#include <map>
#include <string>
#include <vector>

namespace {

using json = nlohmann::json;

template <typename T>
T jget(const json& j, const char* key, T def) {
    if (j.is_object() && j.contains(key) && !j[key].is_null()) return j[key].get<T>();
    return def;
}

struct DeviceSpec {
    std::string name;
    std::string type;
    int bytes = 1024;
    int block_size = 256;
    int base_latency = 2;
};

struct TransferMetrics {
    std::string mode;
    int total_bytes = 0;
    int total_ticks = 0;
    int cpu_ticks_used = 0;
    int cpu_ticks_free = 0;
    int interrupts = 0;
    double cpu_overhead_pct = 0.0;
    double throughput_bps = 0.0;
    json per_device = json::array();
};

TransferMetrics simulate_transfer_mode(const std::string& mode, const std::vector<DeviceSpec>& devices) {
    TransferMetrics m;
    m.mode = mode;

    for (const auto& d : devices) {
        int blocks = std::max(1, (int)std::ceil((double)d.bytes / std::max(1, d.block_size)));
        int dev_ticks = 0;
        int cpu_ticks = 0;
        int irqs = 0;

        if (mode == "polling") {
            // Sondeo (busy-wait): CPU consulta estado en cada ciclo de latencia y mueve palabra por palabra
            dev_ticks = d.base_latency + blocks * 3;
            cpu_ticks = dev_ticks;  // 100% ocupado sondeando y copiando
            irqs = 0;
        } else if (mode == "interrupt") {
            // Interrupciones: CPU inicia (1 tick) y atiende 1 ISR (1 tick) por cada bloque transferido
            dev_ticks = d.base_latency + blocks * 3;
            cpu_ticks = std::min(dev_ticks, 1 + blocks);
            irqs = blocks;
        } else {
            // DMA: CPU programa descriptor DMA (1 tick), DMA mueve todos los bloques y lanza 1 IRQ final
            dev_ticks = d.base_latency + blocks * 2;
            cpu_ticks = std::min(dev_ticks, 2);  // setup + 1 IRQ al finalizar
            irqs = 1;
        }

        m.total_bytes += d.bytes;
        m.total_ticks += dev_ticks;
        m.cpu_ticks_used += cpu_ticks;
        m.interrupts += irqs;

        m.per_device.push_back({
            {"device", d.name},
            {"type", d.type},
            {"bytes", d.bytes},
            {"blocks", blocks},
            {"device_ticks", dev_ticks},
            {"cpu_ticks", cpu_ticks},
            {"interrupts", irqs}
        });
    }

    m.cpu_ticks_free = std::max(0, m.total_ticks - m.cpu_ticks_used);
    m.cpu_overhead_pct = m.total_ticks > 0 ? (100.0 * m.cpu_ticks_used / m.total_ticks) : 0.0;
    m.throughput_bps = m.total_ticks > 0 ? ((double)m.total_bytes / m.total_ticks) : 0.0;
    return m;
}

json simulate_buffering(const std::string& buf_mode, int buf_size, int total_blocks) {
    int stalls = 0;
    int effective_ticks = 0;
    double overlap_pct = 0.0;

    if (buf_mode == "none") {
        // Sin buffer: productor y consumidor esperan síncronamente cada bloque
        effective_ticks = total_blocks * 4;
        stalls = total_blocks;
        overlap_pct = 0.0;
    } else if (buf_mode == "single") {
        // Buffer simple: permite cierto desacoplo pero se detiene al llenarse/vaciarse
        int batches = std::max(1, (int)std::ceil((double)total_blocks / std::max(1, buf_size)));
        effective_ticks = total_blocks * 3 + batches;
        stalls = batches;
        overlap_pct = 45.0;
    } else {
        // Doble buffer / circular (ping-pong): mientras CPU procesa un buffer, E/S llena el otro
        effective_ticks = total_blocks * 2 + 1;
        stalls = std::max(0, total_blocks / std::max(2, buf_size * 2));
        overlap_pct = 85.0;
    }

    return {
        {"strategy", buf_mode},
        {"buffer_blocks", buf_size},
        {"total_blocks", total_blocks},
        {"effective_ticks", effective_ticks},
        {"buffer_stalls", stalls},
        {"cpu_io_overlap_pct", overlap_pct}
    };
}

struct FsFile {
    std::string name;
    std::string owner = "root";
    std::string perms = "rw-r--";  // [0..2]=owner rwx, [3..5]=others rwx
    int size_blocks = 1;
    int start_block = -1;
    int index_block = -1;
    std::vector<int> blocks;
};

bool check_perm(const FsFile& f, const std::string& user, char op) {
    if (user == "root") return true;
    int offset = (user == f.owner) ? 0 : 3;
    int idx = offset + (op == 'r' ? 0 : op == 'w' ? 1 : 2);
    if (idx >= (int)f.perms.size()) return false;
    return f.perms[idx] == op;
}

json simulate_filesystem(const json& fs_cfg) {
    int total_blocks = std::max(8, jget<int>(fs_cfg, "total_blocks", 32));
    std::string alloc_mode = jget<std::string>(fs_cfg, "allocation", "indexed");

    std::vector<int> disk(total_blocks, -1);          // -1 = libre, >=0 = file_id
    std::vector<int> next_ptr(total_blocks, -1);      // para asignación enlazada
    std::vector<std::string> block_role(total_blocks, "FREE");
    std::vector<FsFile> files;
    json ops_log = json::array();
    int external_frag_events = 0;

    auto free_count = [&]() {
        int c = 0;
        for (int b : disk) if (b == -1) ++c;
        return c;
    };

    auto allocate_file = [&](const std::string& name, const std::string& owner,
                             const std::string& perms, int size_blocks) -> bool {
        size_blocks = std::max(1, size_blocks);
        int file_id = (int)files.size() + 1;

        if (alloc_mode == "contiguous") {
            int run = 0, start = -1;
            for (int i = 0; i < total_blocks; ++i) {
                if (disk[i] == -1) {
                    if (run == 0) start = i;
                    run++;
                    if (run == size_blocks) break;
                } else {
                    run = 0;
                    start = -1;
                }
            }
            if (run < size_blocks) {
                if (free_count() >= size_blocks) external_frag_events++;
                return false;
            }
            FsFile f{name, owner, perms, size_blocks, start, -1, {}};
            for (int k = 0; k < size_blocks; ++k) {
                disk[start + k] = file_id;
                block_role[start + k] = name + "[" + std::to_string(k) + "]";
                f.blocks.push_back(start + k);
            }
            files.push_back(std::move(f));
            return true;
        }

        if (alloc_mode == "linked") {
            if (free_count() < size_blocks) return false;
            FsFile f{name, owner, perms, size_blocks, -1, -1, {}};
            for (int i = 0; i < total_blocks && (int)f.blocks.size() < size_blocks; ++i) {
                if (disk[i] == -1) {
                    disk[i] = file_id;
                    block_role[i] = name + "[" + std::to_string(f.blocks.size()) + "]";
                    if (!f.blocks.empty()) next_ptr[f.blocks.back()] = i;
                    f.blocks.push_back(i);
                }
            }
            f.start_block = f.blocks.front();
            files.push_back(std::move(f));
            return true;
        }

        // indexed: 1 bloque índice + size_blocks bloques de datos
        int needed = size_blocks + 1;
        if (free_count() < needed) return false;
        FsFile f{name, owner, perms, size_blocks, -1, -1, {}};
        for (int i = 0; i < total_blocks; ++i) {
            if (disk[i] != -1) continue;
            if (f.index_block == -1) {
                f.index_block = i;
                disk[i] = file_id;
                block_role[i] = name + ":IDX";
            } else if ((int)f.blocks.size() < size_blocks) {
                disk[i] = file_id;
                block_role[i] = name + "[" + std::to_string(f.blocks.size()) + "]";
                f.blocks.push_back(i);
            }
            if (f.index_block != -1 && (int)f.blocks.size() == size_blocks) break;
        }
        files.push_back(std::move(f));
        return true;
    };

    // Archivos iniciales por defecto si no se proveen
    if (fs_cfg.contains("files") && fs_cfg["files"].is_array()) {
        for (const auto& fj : fs_cfg["files"]) {
            std::string fname = jget<std::string>(fj, "name", "file.dat");
            std::string owner = jget<std::string>(fj, "owner", "root");
            std::string perms = jget<std::string>(fj, "permissions", "rw-r--");
            int sz = jget<int>(fj, "blocks", 3);
            bool ok = allocate_file(fname, owner, perms, sz);
            ops_log.push_back({
                {"op", "CREATE"}, {"file", fname}, {"user", owner},
                {"allowed", ok}, {"reason", ok ? "Asignado en disco" : "Sin espacio/fragmentación"}
            });
        }
    } else {
        allocate_file("kernel.sys", "root", "rwxr-x", 4);
        allocate_file("datos.csv", "alumno", "rw-r--", 5);
        allocate_file("notas.txt", "alumno", "rw----", 3);
    }

    // Operaciones explícitas (read, write, delete, create, chmod)
    if (fs_cfg.contains("operations") && fs_cfg["operations"].is_array()) {
        for (const auto& opj : fs_cfg["operations"]) {
            std::string op = jget<std::string>(opj, "op", "read");
            std::string fname = jget<std::string>(opj, "file", "");
            std::string user = jget<std::string>(opj, "user", "guest");

            if (op == "create") {
                std::string perms = jget<std::string>(opj, "permissions", "rw-r--");
                int sz = jget<int>(opj, "blocks", 2);
                bool ok = allocate_file(fname, user, perms, sz);
                ops_log.push_back({
                    {"op", "CREATE"}, {"file", fname}, {"user", user},
                    {"allowed", ok}, {"reason", ok ? "Archivo creado" : "Espacio contiguo insuficiente"}
                });
                continue;
            }

            auto it = std::find_if(files.begin(), files.end(), [&](const FsFile& f) { return f.name == fname; });
            if (it == files.end()) {
                ops_log.push_back({
                    {"op", op}, {"file", fname}, {"user", user},
                    {"allowed", false}, {"reason", "Archivo no encontrado"}
                });
                continue;
            }

            if (op == "read") {
                bool ok = check_perm(*it, user, 'r');
                int hops = (alloc_mode == "linked") ? (int)it->blocks.size() : 1;
                ops_log.push_back({
                    {"op", "READ"}, {"file", fname}, {"user", user},
                    {"allowed", ok}, {"block_hops", hops},
                    {"reason", ok ? "Lectura autorizada (" + it->perms + ")" : "Permiso de lectura denegado (" + it->perms + ")"}
                });
            } else if (op == "write") {
                bool ok = check_perm(*it, user, 'w');
                ops_log.push_back({
                    {"op", "WRITE"}, {"file", fname}, {"user", user},
                    {"allowed", ok},
                    {"reason", ok ? "Escritura autorizada (" + it->perms + ")" : "Permiso de escritura denegado (" + it->perms + ")"}
                });
            } else if (op == "delete") {
                bool ok = check_perm(*it, user, 'w');
                if (ok) {
                    if (it->index_block >= 0) {
                        disk[it->index_block] = -1;
                        block_role[it->index_block] = "FREE";
                    }
                    for (int b : it->blocks) {
                        disk[b] = -1;
                        next_ptr[b] = -1;
                        block_role[b] = "FREE";
                    }
                    files.erase(it);
                }
                ops_log.push_back({
                    {"op", "DELETE"}, {"file", fname}, {"user", user},
                    {"allowed", ok},
                    {"reason", ok ? "Bloques liberados" : "Sin permiso de escritura para eliminar"}
                });
            }
        }
    } else {
        // Demostración por defecto de verificación de permisos
        for (const auto& demo : std::vector<std::tuple<std::string, std::string, char, std::string>>{
                 {"alumno", "datos.csv", 'w', "WRITE"},
                 {"invitado", "datos.csv", 'r', "READ"},
                 {"invitado", "notas.txt", 'r', "READ"},
                 {"alumno", "kernel.sys", 'w', "WRITE"}}) {
            std::string user = std::get<0>(demo);
            std::string fname = std::get<1>(demo);
            char mode_ch = std::get<2>(demo);
            std::string label = std::get<3>(demo);
            auto it = std::find_if(files.begin(), files.end(), [&](const FsFile& f) { return f.name == fname; });
            if (it != files.end()) {
                bool ok = check_perm(*it, user, mode_ch);
                ops_log.push_back({
                    {"op", label}, {"file", fname}, {"user", user},
                    {"allowed", ok},
                    {"reason", ok ? "Permitido por permisos (" + it->perms + ")" : "Denegado por permisos (" + it->perms + ")"}
                });
            }
        }
    }

    json file_table = json::array();
    for (const auto& f : files) {
        file_table.push_back({
            {"name", f.name},
            {"owner", f.owner},
            {"permissions", f.perms},
            {"size_blocks", f.size_blocks},
            {"start_block", f.start_block},
            {"index_block", f.index_block},
            {"blocks", f.blocks}
        });
    }

    json disk_map = json::array();
    for (int i = 0; i < total_blocks; ++i) {
        disk_map.push_back({
            {"block", i},
            {"free", disk[i] == -1},
            {"label", block_role[i]},
            {"next", next_ptr[i]}
        });
    }

    return {
        {"allocation", alloc_mode},
        {"total_blocks", total_blocks},
        {"used_blocks", total_blocks - free_count()},
        {"free_blocks", free_count()},
        {"external_fragmentation_events", external_frag_events},
        {"files", file_table},
        {"disk_map", disk_map},
        {"operations_log", ops_log}
    };
}

class IoModule final : public SimModule {
public:
    std::string id() const override { return "io"; }
    int number() const override { return 4; }
    std::string title() const override { return "E/S y sistemas de archivos"; }
    bool implemented() const override { return true; }

    nlohmann::json run(const nlohmann::json& section) const override {
        std::string mode = jget<std::string>(section, "mode", "dma");
        std::string buf_mode = jget<std::string>(section, "buffering", "double");
        int buf_size = std::max(1, jget<int>(section, "buffer_size", 4));
        bool compare = jget<bool>(section, "compare", true);

        std::vector<DeviceSpec> devices;
        if (section.contains("devices") && section["devices"].is_array() && !section["devices"].empty()) {
            for (const auto& dj : section["devices"]) {
                DeviceSpec d;
                d.name = jget<std::string>(dj, "name", "Disk0");
                d.type = jget<std::string>(dj, "type", "disk");
                d.bytes = std::max(64, jget<int>(dj, "bytes", 2048));
                d.block_size = std::max(32, jget<int>(dj, "block_size", 512));
                d.base_latency = std::max(1, jget<int>(dj, "latency", 2));
                devices.push_back(d);
            }
        } else {
            devices = {
                {"NVMe-Disk0", "disk", 4096, 512, 2},
                {"NIC-Eth0", "network", 2048, 512, 3},
                {"Keyboard0", "keyboard", 128, 64, 1}
            };
        }

        TransferMetrics active = simulate_transfer_mode(mode, devices);

        int total_blocks = 0;
        for (const auto& d : devices) {
            total_blocks += std::max(1, (int)std::ceil((double)d.bytes / std::max(1, d.block_size)));
        }

        json out;
        out["module"] = id();
        out["number"] = number();
        out["title"] = title();
        out["status"] = "ok";
        out["implemented"] = true;
        out["io_transfer"] = {
            {"mode", active.mode},
            {"total_bytes", active.total_bytes},
            {"total_ticks", active.total_ticks},
            {"cpu_ticks_used", active.cpu_ticks_used},
            {"cpu_ticks_free", active.cpu_ticks_free},
            {"interrupts", active.interrupts},
            {"cpu_overhead_pct", active.cpu_overhead_pct},
            {"throughput_bps", active.throughput_bps},
            {"devices", active.per_device}
        };
        out["buffering"] = simulate_buffering(buf_mode, buf_size, total_blocks);

        if (compare) {
            json cmp = json::array();
            for (const char* m : {"polling", "interrupt", "dma"}) {
                auto tm = simulate_transfer_mode(m, devices);
                cmp.push_back({
                    {"mode", tm.mode},
                    {"total_ticks", tm.total_ticks},
                    {"cpu_ticks_used", tm.cpu_ticks_used},
                    {"interrupts", tm.interrupts},
                    {"cpu_overhead_pct", tm.cpu_overhead_pct},
                    {"throughput_bps", tm.throughput_bps}
                });
            }
            out["comparison"] = cmp;
        }

        json fs_sec = section.contains("fs") && section["fs"].is_object() ? section["fs"] : json::object();
        out["filesystem"] = simulate_filesystem(fs_sec);
        return out;
    }
};

}  // namespace

void register_io_module() {
    ModuleRegistry::instance().add(std::make_unique<IoModule>());
}
