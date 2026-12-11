#include "module.hpp"

#include <algorithm>
#include <string>
#include <vector>

namespace {

using json = nlohmann::json;

template <typename T>
T jget(const json& j, const char* key, T def) {
    if (j.is_object() && j.contains(key) && !j[key].is_null()) return j[key].get<T>();
    return def;
}

struct DistNode {
    int id = 0;
    std::string name;
    bool online = true;
    int latency = 2;
    int lamport = 0;
    int sent = 0;
    int received = 0;
};

class DistributedModule final : public SimModule {
public:
    std::string id() const override { return "distributed"; }
    int number() const override { return 6; }
    std::string title() const override { return "Sistemas distribuidos"; }
    bool implemented() const override { return true; }

    nlohmann::json run(const nlohmann::json& section) const override {
        std::string protocol = jget<std::string>(section, "protocol", "rpc");
        int max_retries = std::max(0, jget<int>(section, "retries", 1));

        std::vector<DistNode> nodes;
        if (section.contains("nodes") && section["nodes"].is_array() && !section["nodes"].empty()) {
            int auto_id = 0;
            for (const auto& nj : section["nodes"]) {
                DistNode n;
                n.id = jget<int>(nj, "id", auto_id);
                n.name = jget<std::string>(nj, "name", "Nodo-" + std::to_string(n.id));
                n.online = jget<std::string>(nj, "status", "online") == "online";
                n.latency = std::max(1, jget<int>(nj, "latency", 2));
                nodes.push_back(n);
                auto_id = std::max(auto_id, n.id) + 1;
            }
        } else {
            int count = std::max(2, jget<int>(section, "nodes", 3));
            for (int i = 0; i < count; ++i) {
                nodes.push_back(DistNode{i, "Nodo-" + std::to_string(i), true, 2 + i, 0, 0, 0});
            }
        }

        auto find_node = [&](int id) -> DistNode* {
            for (auto& n : nodes) if (n.id == id) return &n;
            return nullptr;
        };

        // Elección de coordinador (Algoritmo Bully: nodo activo de mayor ID)
        int leader_id = -1;
        for (const auto& n : nodes) {
            if (n.online && n.id > leader_id) leader_id = n.id;
        }

        json timeline = json::array();
        int step = 1;
        int delivered = 0, dropped = 0, rpcs_ok = 0;
        long long latency_sum = 0;

        auto send_point_to_point = [&](DistNode& src, DistNode& dst, const std::string& kind,
                                       const std::string& payload, bool is_rpc) {
            if (!src.online) {
                dropped++;
                timeline.push_back({
                    {"step", step++}, {"from", src.id}, {"to", dst.id},
                    {"type", kind}, {"payload", payload}, {"status", "SRC_OFFLINE"},
                    {"lamport_send", src.lamport}, {"lamport_recv", dst.lamport}, {"latency", 0}
                });
                return;
            }

            src.lamport++;
            src.sent++;
            int send_ts = src.lamport;

            if (!dst.online) {
                dropped++;
                timeline.push_back({
                    {"step", step++}, {"from", src.id}, {"to", dst.id},
                    {"type", is_rpc ? "RPC_TIMEOUT" : "MSG_DROPPED"},
                    {"payload", payload + " (reintentos=" + std::to_string(max_retries) + ")"},
                    {"status", "TIMEOUT"},
                    {"lamport_send", send_ts}, {"lamport_recv", dst.lamport},
                    {"latency", (src.latency + dst.latency) * (max_retries + 1)}
                });
                return;
            }

            int net_lat = src.latency + dst.latency;
            dst.lamport = std::max(dst.lamport, send_ts) + 1;
            dst.received++;
            delivered++;
            latency_sum += net_lat;

            if (!is_rpc) {
                timeline.push_back({
                    {"step", step++}, {"from", src.id}, {"to", dst.id},
                    {"type", "MESSAGE"}, {"payload", payload}, {"status", "DELIVERED"},
                    {"lamport_send", send_ts}, {"lamport_recv", dst.lamport}, {"latency", net_lat}
                });
                return;
            }

            // Ciclo RPC: Request (Marshalling -> Red -> Stub Servidor) + Reply (Unmarshalling)
            timeline.push_back({
                {"step", step++}, {"from", src.id}, {"to", dst.id},
                {"type", "RPC_CALL"}, {"payload", "STUB_MARSHAL: " + payload}, {"status", "DELIVERED"},
                {"lamport_send", send_ts}, {"lamport_recv", dst.lamport}, {"latency", net_lat}
            });

            dst.lamport++;
            dst.sent++;
            int reply_ts = dst.lamport;
            src.lamport = std::max(src.lamport, reply_ts) + 1;
            src.received++;
            delivered++;
            rpcs_ok++;
            latency_sum += net_lat;

            timeline.push_back({
                {"step", step++}, {"from", dst.id}, {"to", src.id},
                {"type", "RPC_REPLY"}, {"payload", "RESULT_OK(" + payload + ")"}, {"status", "DELIVERED"},
                {"lamport_send", reply_ts}, {"lamport_recv", src.lamport}, {"latency", net_lat}
            });
        };

        if (section.contains("messages") && section["messages"].is_array() && !section["messages"].empty()) {
            for (const auto& mj : section["messages"]) {
                int from_id = jget<int>(mj, "from", 0);
                int to_id = jget<int>(mj, "to", 1);
                std::string payload = jget<std::string>(mj, "payload", jget<std::string>(mj, "procedure", "sync_state()"));
                std::string msg_proto = jget<std::string>(mj, "protocol", protocol);
                bool is_rpc = (msg_proto == "rpc");

                DistNode* src = find_node(from_id);
                if (!src) continue;

                if (to_id == -1) {
                    // Broadcast a todos los demás nodos
                    for (auto& dst : nodes) {
                        if (dst.id != src->id) send_point_to_point(*src, dst, "BROADCAST", payload, is_rpc);
                    }
                } else if (DistNode* dst = find_node(to_id)) {
                    send_point_to_point(*src, *dst, is_rpc ? "RPC" : "MESSAGE", payload, is_rpc);
                }
            }
        } else if (nodes.size() >= 2) {
            bool is_rpc = (protocol == "rpc");
            send_point_to_point(nodes[0], nodes[1], is_rpc ? "RPC" : "MESSAGE", "get_block_table()", is_rpc);
            if (nodes.size() >= 3) {
                send_point_to_point(nodes[1], nodes[2], is_rpc ? "RPC" : "MESSAGE", "replicate_log(entry=1)", is_rpc);
                send_point_to_point(nodes[2], nodes[0], "MESSAGE", "ack_commit(entry=1)", false);
            }
        }

        json nodes_out = json::array();
        for (const auto& n : nodes) {
            nodes_out.push_back({
                {"id", n.id},
                {"name", n.name},
                {"status", n.online ? "online" : "failed"},
                {"is_leader", n.id == leader_id},
                {"lamport_clock", n.lamport},
                {"sent", n.sent},
                {"received", n.received}
            });
        }

        json out;
        out["module"] = id();
        out["number"] = number();
        out["title"] = title();
        out["status"] = "ok";
        out["implemented"] = true;
        out["protocol"] = protocol;
        out["leader_id"] = leader_id;
        out["nodes"] = nodes_out;
        out["timeline"] = timeline;
        out["metrics"] = {
            {"total_nodes", (int)nodes.size()},
            {"delivered_packets", delivered},
            {"dropped_packets", dropped},
            {"rpcs_completed", rpcs_ok},
            {"avg_latency", delivered > 0 ? (double)latency_sum / delivered : 0.0}
        };
        return out;
    }
};

}  // namespace

void register_distributed_module() {
    ModuleRegistry::instance().add(std::make_unique<DistributedModule>());
}
