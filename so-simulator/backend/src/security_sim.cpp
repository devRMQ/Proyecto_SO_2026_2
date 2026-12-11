#include "module.hpp"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <exception>
#include <filesystem>
#include <fstream>
#include <iterator>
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

// Hash salteado determinista (FNV-1a 64-bit extendido) para no almacenar contraseñas en claro
std::string salted_hash(const std::string& salt, const std::string& password) {
    uint64_t h1 = 14695981039346656037ULL;
    uint64_t h2 = 1099511628211ULL;
    std::string combined = salt + ":" + password;
    for (unsigned char c : combined) {
        h1 ^= c;
        h1 *= 1099511628211ULL;
        h2 = (h2 * 1315423911ULL) ^ (c + 0x9e3779b9ULL);
    }
    char buf[40];
    std::snprintf(buf, sizeof(buf), "%016llx%016llx",
                  static_cast<unsigned long long>(h1),
                  static_cast<unsigned long long>(h2));
    return std::string(buf);
}

std::string to_hex(const std::vector<uint8_t>& bytes) {
    std::string out;
    out.reserve(bytes.size() * 2);
    char buf[4];
    for (uint8_t b : bytes) {
        std::snprintf(buf, sizeof(buf), "%02x", b);
        out += buf;
    }
    return out;
}

std::vector<uint8_t> symmetric_transform(const std::string& input, const std::string& key, bool aes_demo) {
    std::vector<uint8_t> data(input.begin(), input.end());
    std::string k = key.empty() ? "PatatOSKey2026" : key;
    int rounds = aes_demo ? 4 : 1;
    for (int r = 0; r < rounds; ++r) {
        for (size_t i = 0; i < data.size(); ++i) {
            uint8_t kbyte = static_cast<uint8_t>(k[(i + r) % k.size()]) ^ static_cast<uint8_t>(r * 31 + i);
            data[i] ^= kbyte;
        }
    }
    return data;
}

uint64_t mod_pow(uint64_t base, uint64_t exp, uint64_t mod) {
    uint64_t res = 1;
    base %= mod;
    while (exp > 0) {
        if (exp & 1ULL) res = (res * base) % mod;
        base = (base * base) % mod;
        exp >>= 1ULL;
    }
    return res;
}

std::string fnv1a_hex(const std::vector<uint8_t>& data) {
    uint64_t h = 14695981039346656037ULL;
    for (uint8_t b : data) {
        h ^= b;
        h *= 1099511628211ULL;
    }
    char buf[20];
    std::snprintf(buf, sizeof(buf), "%016llx", static_cast<unsigned long long>(h));
    return std::string(buf);
}

// Escribe el cifrado en un archivo temporal, lo vuelve a leer, lo descifra y
// comprueba que coincide con el texto original. Es una demostración real de E/S
// de archivos para el Módulo 5, no solo una transformación en memoria.
json run_file_cipher_demo(const std::string& cipher, const std::string& plaintext,
                          const std::string& key, const std::vector<uint8_t>& cipher_bytes,
                          bool is_aes) {
    json out;
    out["plain_bytes"] = static_cast<int>(plaintext.size());
    out["cipher_bytes"] = static_cast<int>(cipher_bytes.size());
    out["cipher_sha1_like"] = fnv1a_hex(cipher_bytes);

    std::filesystem::path path;
    try {
        const auto stamp =
            std::chrono::steady_clock::now().time_since_epoch().count();
        path = std::filesystem::temp_directory_path() /
               ("sosim_cipher_" + std::to_string(stamp) + ".bin");
    } catch (const std::exception& e) {
        out["ok"] = false;
        out["error"] = std::string("No se pudo preparar el archivo temporal: ") + e.what();
        return out;
    }

    {
        std::ofstream file(path, std::ios::binary | std::ios::trunc);
        if (!file) {
            out["ok"] = false;
            out["error"] = "No se pudo abrir el archivo de cifrado para escritura";
            return out;
        }
        file.write(reinterpret_cast<const char*>(cipher_bytes.data()),
                   static_cast<std::streamsize>(cipher_bytes.size()));
        out["written"] = file.good();
    }

    std::vector<uint8_t> read_bytes;
    {
        std::ifstream file(path, std::ios::binary);
        if (!file) {
            out["ok"] = false;
            out["error"] = "No se pudo abrir el archivo cifrado para lectura";
            return out;
        }
        read_bytes.assign(std::istreambuf_iterator<char>(file),
                          std::istreambuf_iterator<char>());
        out["read"] = file.good() || file.eof();
    }

    std::string decrypted;
    if (cipher == "rsa-demo") {
        const uint64_t n = 3233, d = 2753;
        for (size_t i = 0; i + 3 < read_bytes.size(); i += 4) {
            uint64_t c = static_cast<uint64_t>(read_bytes[i]) |
                         (static_cast<uint64_t>(read_bytes[i + 1]) << 8) |
                         (static_cast<uint64_t>(read_bytes[i + 2]) << 16) |
                         (static_cast<uint64_t>(read_bytes[i + 3]) << 24);
            decrypted.push_back(static_cast<char>(mod_pow(c, d, n)));
        }
    } else {
        std::string enc_str(read_bytes.begin(), read_bytes.end());
        auto dec = symmetric_transform(enc_str, key, is_aes);
        decrypted.assign(dec.begin(), dec.end());
    }

    out["decrypted"] = decrypted;
    out["decrypted_matches"] = (decrypted == plaintext);
    std::error_code ec;
    std::filesystem::remove(path, ec);
    out["removed"] = !ec;
    out["ok"] = out.value("written", false) && out.value("read", false) &&
                out.value("decrypted_matches", false);
    out["path_note"] = "Archivo temporal eliminado al terminar la demostración";
    return out;
}

json run_cipher_demo(const std::string& cipher, const std::string& plaintext, const std::string& key) {
    if (cipher == "rsa-demo") {
        // RSA didáctico con primos p=61, q=53 -> n=3233, phi=3120, e=17, d=2753
        const uint64_t n = 3233, e = 17, d = 2753;
        std::vector<uint64_t> encrypted;
        std::string decrypted;
        std::vector<uint8_t> file_bytes;
        for (unsigned char ch : plaintext) {
            uint64_t c = mod_pow(ch, e, n);
            encrypted.push_back(c);
            decrypted.push_back(static_cast<char>(mod_pow(c, d, n)));
            for (int k = 0; k < 4; ++k) {
                file_bytes.push_back(static_cast<uint8_t>((c >> (8 * k)) & 0xff));
            }
        }
        json file_demo = run_file_cipher_demo(cipher, plaintext, key, file_bytes, false);
        return {
            {"algorithm", "rsa-demo (asimétrico didáctico)"},
            {"public_key", {{"n", n}, {"e", e}}},
            {"private_key_hint", "d=2753 (protegida en enclave)"},
            {"plaintext", plaintext},
            {"ciphertext_blocks", encrypted},
            {"decrypted", decrypted},
            {"integrity_verified", decrypted == plaintext},
            {"cpu_cycles_estimate", (int)plaintext.size() * 18},
            {"file_demo", file_demo}
        };
    }

    bool is_aes = (cipher == "aes-demo");
    auto enc = symmetric_transform(plaintext, key, is_aes);
    std::string enc_str(enc.begin(), enc.end());
    auto dec = symmetric_transform(enc_str, key, is_aes);
    std::string dec_str(dec.begin(), dec.end());
    json file_demo = run_file_cipher_demo(cipher, plaintext, key, enc, is_aes);

    return {
        {"algorithm", is_aes ? "aes-demo (didáctico: XOR por rondas, no AES real)"
                             : "xor (simétrico de flujo didáctico)"},
        {"plaintext", plaintext},
        {"ciphertext_hex", to_hex(enc)},
        {"decrypted", dec_str},
        {"integrity_verified", dec_str == plaintext},
        {"cpu_cycles_estimate", (int)plaintext.size() * (is_aes ? 4 : 1)},
        {"file_demo", file_demo}
    };
}

struct UserAccount {
    std::string username;
    std::string role;
    std::string salt;
    std::string pass_hash;
    int failed_attempts = 0;
    bool locked = false;
};

class SecurityModule final : public SimModule {
public:
    std::string id() const override { return "security"; }
    int number() const override { return 5; }
    std::string title() const override { return "Seguridad y protección"; }
    bool implemented() const override { return true; }

    nlohmann::json run(const nlohmann::json& section) const override {
        int max_attempts = std::max(1, jget<int>(section, "max_attempts", 3));
        std::string cipher = jget<std::string>(section, "cipher", "aes-demo");
        std::string plaintext = jget<std::string>(section, "plaintext", "PCB_TOKEN_PID_42");
        std::string key = jget<std::string>(section, "key", "UNI-FIIS-SO");

        std::map<std::string, UserAccount> users;
        if (section.contains("users") && section["users"].is_array() && !section["users"].empty()) {
            for (const auto& uj : section["users"]) {
                std::string uname = jget<std::string>(uj, "username", "user");
                std::string role = jget<std::string>(uj, "role", "user");
                std::string pass = jget<std::string>(uj, "password", "1234");
                std::string salt = "salt_" + uname;
                users[uname] = UserAccount{uname, role, salt, salted_hash(salt, pass), 0, false};
            }
        } else {
            users["admin"] = {"admin", "admin", "salt_admin", salted_hash("salt_admin", "root2026"), 0, false};
            users["alumno"] = {"alumno", "user", "salt_alumno", salted_hash("salt_alumno", "so407"), 0, false};
            users["invitado"] = {"invitado", "guest", "salt_invitado", salted_hash("salt_invitado", "guest"), 0, false};
        }

        // Autenticación
        json auth_events = json::array();
        int auth_ok = 0, auth_fail = 0;
        auto process_login = [&](const std::string& uname, const std::string& pass) {
            auto it = users.find(uname);
            if (it == users.end()) {
                auth_fail++;
                auth_events.push_back({{"user", uname}, {"authenticated", false}, {"reason", "Usuario inexistente"}});
                return;
            }
            UserAccount& acc = it->second;
            if (acc.locked) {
                auth_fail++;
                auth_events.push_back({{"user", uname}, {"authenticated", false}, {"reason", "Cuenta bloqueada por fuerza bruta"}});
                return;
            }
            if (salted_hash(acc.salt, pass) == acc.pass_hash) {
                acc.failed_attempts = 0;
                auth_ok++;
                std::string token = salted_hash("tok", uname + std::to_string(auth_ok)).substr(0, 16);
                auth_events.push_back({
                    {"user", uname}, {"role", acc.role}, {"authenticated", true},
                    {"session_token", token}, {"reason", "Autenticación exitosa"}
                });
            } else {
                acc.failed_attempts++;
                auth_fail++;
                if (acc.failed_attempts >= max_attempts) acc.locked = true;
                auth_events.push_back({
                    {"user", uname}, {"authenticated", false},
                    {"failed_attempts", acc.failed_attempts}, {"locked", acc.locked},
                    {"reason", acc.locked ? "Contraseña inválida — CUENTA BLOQUEADA" : "Contraseña inválida"}
                });
            }
        };

        if (section.contains("auth_attempts") && section["auth_attempts"].is_array()) {
            for (const auto& aj : section["auth_attempts"]) {
                process_login(jget<std::string>(aj, "user", ""), jget<std::string>(aj, "password", ""));
            }
        } else {
            process_login("admin", "root2026");
            process_login("alumno", "mala1");
            process_login("alumno", "so407");
            process_login("invitado", "wrong");
            process_login("invitado", "wrong");
            process_login("invitado", "wrong");
        }

        // Control de acceso (ACL)
        struct AclRule {
            std::string resource;
            std::string subject;  // usuario o rol
            std::string perms;    // rwx
        };
        std::vector<AclRule> acl;
        if (section.contains("acl") && section["acl"].is_array() && !section["acl"].empty()) {
            for (const auto& rj : section["acl"]) {
                acl.push_back({
                    jget<std::string>(rj, "resource", "/etc/shadow"),
                    jget<std::string>(rj, "subject", "admin"),
                    jget<std::string>(rj, "permissions", "rwx")
                });
            }
        } else {
            acl = {
                {"/kernel/pcb_table", "admin", "rwx"},
                {"/kernel/pcb_table", "user", "r--"},
                {"/datos/proyecto", "admin", "rwx"},
                {"/datos/proyecto", "alumno", "rw-"},
                {"/datos/proyecto", "guest", "r--"}
            };
        }

        auto check_acl = [&](const std::string& uname, const std::string& resource, const std::string& action) -> std::pair<bool, std::string> {
            auto uit = users.find(uname);
            if (uit == users.end()) return {false, "Sujeto desconocido"};
            if (uit->second.locked) return {false, "Cuenta bloqueada"};
            std::string role = uit->second.role;
            char need = (action == "read") ? 'r' : (action == "write" || action == "delete") ? 'w' : 'x';

            for (const auto& rule : acl) {
                if (rule.resource == resource && (rule.subject == uname || rule.subject == role)) {
                    if (rule.perms.find(need) != std::string::npos) {
                        return {true, "Autorizado por ACL (" + rule.subject + ":" + rule.perms + ")"};
                    }
                }
            }
            return {false, "Denegado por política ACL (deny-by-default)"};
        };

        json access_log = json::array();
        int allowed_ops = 0, denied_ops = 0;
        if (section.contains("access_requests") && section["access_requests"].is_array()) {
            for (const auto& req : section["access_requests"]) {
                std::string u = jget<std::string>(req, "user", "guest");
                std::string res = jget<std::string>(req, "resource", "/kernel/pcb_table");
                std::string act = jget<std::string>(req, "action", "read");
                auto [ok, why] = check_acl(u, res, act);
                if (ok) allowed_ops++; else denied_ops++;
                access_log.push_back({{"user", u}, {"resource", res}, {"action", act}, {"allowed", ok}, {"reason", why}});
            }
        } else {
            for (const auto& [u, res, act] : std::vector<std::tuple<std::string, std::string, std::string>>{
                     {"admin", "/kernel/pcb_table", "write"},
                     {"alumno", "/kernel/pcb_table", "read"},
                     {"alumno", "/kernel/pcb_table", "write"},
                     {"alumno", "/datos/proyecto", "write"},
                     {"invitado", "/datos/proyecto", "read"}}) {
                auto [ok, why] = check_acl(u, res, act);
                if (ok) allowed_ops++; else denied_ops++;
                access_log.push_back({{"user", u}, {"resource", res}, {"action", act}, {"allowed", ok}, {"reason", why}});
            }
        }

        json user_table = json::array();
        for (const auto& [k, u] : users) {
            user_table.push_back({
                {"username", u.username},
                {"role", u.role},
                {"salt", u.salt},
                {"password_hash", u.pass_hash},
                {"locked", u.locked}
            });
        }

        json out;
        out["module"] = id();
        out["number"] = number();
        out["title"] = title();
        out["status"] = "ok";
        out["implemented"] = true;
        out["users"] = user_table;
        out["auth_log"] = auth_events;
        out["access_log"] = access_log;
        out["encryption"] = run_cipher_demo(cipher, plaintext, key);
        out["metrics"] = {
            {"auth_success", auth_ok},
            {"auth_failed", auth_fail},
            {"access_allowed", allowed_ops},
            {"access_denied", denied_ops}
        };
        out["virtualization_comparison"] = {
            {"summary", "Comparación arquitectónica entre Máquinas Virtuales (Hipervisor) y Contenedores (Namespaces/Cgroups)"},
            {"criteria", json::array({
                {{"aspect", "Aislamiento"}, {"vm", "Hardware completo (kernel independiente por VM)"}, {"container", "Procesos aislados compartiendo el kernel del host"}},
                {{"aspect", "Tiempo de arranque"}, {"vm", "Segundos a minutos (boot completo del SO invitado)"}, {"container", "Milisegundos (inicio directo de proceso aislado)"}},
                {{"aspect", "Overhead de memoria"}, {"vm", "Alto (SO completo + hipervisor)"}, {"container", "Bajo (solo binarios y librerías de la app)"}},
                {{"aspect", "Superficie de ataque"}, {"vm", "Menor exposición al kernel del host"}, {"container", "Mayor si hay vulnerabilidades en syscalls compartidas"}}
            })}
        };
        return out;
    }
};

}  // namespace

void register_security_module() {
    ModuleRegistry::instance().add(std::make_unique<SecurityModule>());
}
