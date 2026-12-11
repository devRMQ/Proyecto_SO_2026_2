# Arquitectura de SO-Sim

## 1. Visión general

SO-Sim separa **cálculo** (núcleo C++17) de **visualización** (GUI Python/PySide6). La GUI no implementa algoritmos: arma un escenario JSON, invoca el binario `sosim` y dibuja la respuesta.

```mermaid
flowchart LR
    subgraph GUI["GUI Python · PySide6"]
        T["10 pestañas<br/>SO integrado · Análisis 1–3 · Análisis 4–6<br/>Labs 1A/1B/2/3/4/5/6"]
        E["engine.py<br/>subprocess"]
        T --> E
    end

    subgraph SH["shared_data/"]
        IN["input.json"]
        OUT["output.json"]
    end

    subgraph CORE["Núcleo C++17 · sosim"]
        M["main.cpp<br/>-i / -o / -m"]
        J["json_io.cpp<br/>carga y despacho"]
        R["registry.cpp<br/>catálogo de módulos"]
        MOD["8 módulos<br/>processes · schedule · sync · memory<br/>io · security · distributed · os"]
        M --> J --> R --> MOD
    end

    E -- escribe --> IN
    IN -- lee --> M
    MOD -- escribe --> OUT
    OUT -- lee --> E
```

**Decisión clave:** un contrato JSON estable permite probar el núcleo sin GUI, cambiar la interfaz sin tocar los algoritmos y repartir el trabajo por módulos.

---

## 2. Núcleo C++ (`so-simulator/backend/src`)

| Archivo | Rol |
|---|---|
| `main.cpp` | Argumentos `-i`, `-o`, `-m`, `--stdout`; escritura del JSON. |
| `json_io.cpp` / `json_io.hpp` | Lectura de escenarios, parseo de secciones y despacho al módulo pedido (`all` ejecuta los seis + `os`). |
| `module.hpp` / `registry.cpp` | Interfaz `SimModule` (`id`, `number`, `title`, `implemented`, `run`) y registro central. |
| `types.hpp`, `pcb.hpp`, `scheduler.hpp`, `sync_sim.hpp`, `memory_sim.hpp`, `os_sim.hpp` | Tipos compartidos: procesos, PCB, estados, configuraciones. |
| `processes_sim.cpp` | **Módulo 1B**: `fork()` + `execl()` + `waitpid()` reales (o fallback Windows), hilos `std::thread` con `std::mutex` y árbol de procesos. |
| `scheduler.cpp` + `schedule_module.cpp` | **Módulo 1A**: FCFS, SJF, RR y Prioridad (apropiativos donde aplica), Gantt y métricas. |
| `sync_sim.cpp` + `sync_module.cpp` | **Módulo 2**: productor-consumidor discreto y con hilos reales; detecta overflow, underflow e interbloqueo. |
| `memory_sim.cpp` + `memory_module.cpp` | **Módulo 3**: asignación contigua First/Best/Worst Fit; paginación FIFO/LRU/Óptimo. |
| `io_sim.cpp` | **Módulo 4**: sondeo, interrupciones y DMA; buffering; FS contiguo/enlazado/indexado con permisos. |
| `security_sim.cpp` | **Módulo 5**: autenticación con hash salteado, ACL, cifrado XOR/AES-demo/RSA-demo y **cifrado de archivo temporal**. |
| `distributed_sim.cpp` | **Módulo 6**: RPC y mensajes, relojes de Lamport, elección Bully, nodos caídos y reintentos. |
| `os_sim.cpp` + `os_module.cpp` | **SO integrado**: bucle tick a tick con PCB, planificador, memoria, semáforos, E/S, ACL y RPC. |

Cada módulo se autorregistra (`register_*_module()`) y declara `implemented() == true`. `registry.cpp` los agrega a un catálogo consultable.

---

## 3. Módulos y algoritmos

| Módulo | Entrada principal | Salida principal |
|---|---|---|
| 1A Planificación | `schedule.processes[]`, `algorithm`, `quantum`, `preemptive` | `gantt[]`, `processes[]` (espera, retorno, respuesta), `avg_*`, `comparison` |
| 1B Procesos/hilos | `processes.workers`, `iterations`, `fork_exec`, `message` | `fork_exec`, `threads`, `process_tree[]`, `events[]` |
| 2 Sincronización | `sync.producers`, `consumers`, `buffer_size`, `items_per_*`, `realtime` | `events[]`, `invariants`, `final_buffer` |
| 3 Memoria | `memory.contiguous` / `memory.paging` | `results[]`, `page_faults`, fragmentación, comparación |
| 4 E/S | `io.mode`, `buffering`, `devices[]`, `fs{}` | `io_transfer`, `comparison[]`, `filesystem` |
| 5 Seguridad | `security.users[]`, `acl[]`, `cipher`, `plaintext`, `key` | `auth_log`, `access_log`, `encryption`, `file_demo`, `metrics` |
| 6 Distribuidos | `distributed.nodes[]`, `messages[]`, `protocol` | `timeline[]`, `nodes[]`, `leader_id`, `metrics` |
| SO integrado | `os.scheduler`, `memory`, `sync`, `io`, `security`, `distributed`, `processes[]` | `frames[]`, `gantt`, `metrics`, `processes[]`, `log[]`, `io`, `security`, `distributed` |

### 3.1 fork/exec e hilos (Módulo 1B)

```mermaid
sequenceDiagram
    participant Padre
    participant SO
    participant Hijo
    Padre->>SO: fork()
    SO-->>Padre: pid del hijo
    SO-->>Hijo: 0
    Hijo->>Hijo: dup2(pipe) + execl("/bin/echo")
    Padre->>Padre: read(pipe)
    Padre->>SO: waitpid(hijo)
    SO-->>Padre: exit code
```

En Windows no existe `fork()`: se usa un proceso hijo mediante `_popen("cmd /C echo ...")` y se informa en `mechanism`. Los hilos se crean con `std::thread`; cada uno incrementa un contador bajo `std::mutex` y el resultado se compara con `workers × iterations`.

### 3.2 Sincronización en modo realtime

El modo discreto usa un contador de pasos y detecta interbloqueo. El modo `realtime` usa `std::thread`, `std::mutex` y `condition_variable`:

- Productores esperan a que haya hueco (`empty > 0`); consumidores esperan a que haya ítems (`full > 0`).
- Si el consumidor termina y ya no quedan consumidores activos, los productores **abortan de forma controlada** (y viceversa).
- La salida reporta `balanced_workload`, `workload_completed`, `produced`, `consumed` y `final_buffer`. Un escenario desbalanceado **no bloquea el proceso**.

### 3.3 Estados del proceso en el SO integrado

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> READY: admisión (memoria/ACL OK)
    NEW --> JOB_WAIT: sin hueco contiguo
    NEW --> REJECTED: pide más que la memoria total
    NEW --> SEC_DENIED: ACL deniega
    JOB_WAIT --> READY: se libera memoria
    READY --> RUNNING: dispatch
    RUNNING --> READY: fin de quantum / expropiación
    RUNNING --> BLOCKED_PF: fallo de página
    RUNNING --> BLOCKED_SEM: wait(empty/full) = 0
    RUNNING --> BLOCKED_IO: solicitud de E/S
    BLOCKED_PF --> READY: página cargada
    BLOCKED_IO --> READY: E/S completada
    BLOCKED_SEM --> READY: signal del otro rol
    RUNNING --> TERMINATED: ráfaga = 0
    TERMINATED --> [*]
    REJECTED --> [*]
    SEC_DENIED --> [*]
```

### 3.4 Bucle del SO integrado (`os_sim.cpp`)

En cada tick, en este orden:

1. **Llegadas**: admisión. Paginado → READY; contiguo → busca hueco, si no hay pasa a `JOB_WAIT` o se rechaza; antes se aplica la ACL (`owner`, `resource`, `access_op`).
2. **Cola de trabajos**: reintenta asignar memoria.
3. **Fallos de página**: descuenta el temporizador de los bloqueados.
4. **E/S**: descuenta el temporizador de los procesos en `BLOCKED_IO`.
5. **Expropiación** (SJF/Prioridad apropiativos).
6. **Despacho y ejecución**:
   - *Paginado*: referencia una página; si no está → fallo, se elige víctima y el proceso se bloquea `page_fault_penalty` ticks.
   - *Productor/consumidor*: `wait(empty|full)`; si vale 0 se bloquea sin gastar CPU y se despacha otro en el mismo tick. Si no, entra a la sección crítica, produce/consume y hace `signal`.
   - Avanza 1 tick; si la ráfaga llega a 0, **dispara el RPC remoto** (Módulo 6), libera memoria y termina.
   - Si corresponde `io_every`, el proceso pasa a `BLOCKED_IO` durante `io_duration` ticks; según el modo (`polling`, `interrupt`, `dma`) se acumulan IRQ y overhead de CPU.
7. **Fin de quantum** (RR).
8. **Detección de interbloqueo**: nadie corre, nadie está listo, no hay llegadas ni timers, pero hay bloqueados.

Cada tick se guarda como *frame* (colas, estados, memoria, semáforos, PCB, `blocked_io`, relojes de Lamport). La GUI solo reproduce esos frames.

### 3.5 Diagramas por módulo

**Memoria (M3): admisión y reemplazo**

```mermaid
flowchart TD
    A["Proceso llega"] --> B{"¿Memoria paginada?"}
    B -- Sí --> C["Asignar páginas virtuales"]
    C --> D["READY"]
    B -- No --> E{"¿mem_size ≤ total?"}
    E -- No --> F["REJECTED"]
    E -- Sí --> G{"¿Hueco contiguo?"}
    G -- Sí --> D
    G -- No --> H["JOB_WAIT<br/>fragmentación externa"]
    H --> I["Al liberar memoria<br/>reintentar"]
    I --> G
    D --> J["Al ejecutar: referencia de página"]
    J --> K{"¿Página en RAM?"}
    K -- Sí --> L["Hit"]
    K -- No --> M["Fallo: elegir víctima<br/>FIFO / LRU / Óptimo"]
    M --> N["BLOCKED_PF<br/>page_fault_penalty ticks"]
    N --> D
```

**E/S (M4): sondeo, interrupción y DMA**

```mermaid
sequenceDiagram
    participant P as Proceso
    participant K as Kernel
    participant D as Dispositivo
    P->>K: solicitud de E/S (io_every)
    K->>P: BLOCKED_IO (io_duration)
    alt polling
        loop cada tick
            K->>D: consultar estado (consume CPU)
        end
    else interrupt
        D-->>K: IRQ por avance
        K->>K: atender interrupción (overhead parcial)
    else DMA
        D->>D: transferir sin CPU
        D-->>K: 1 IRQ al finalizar
    end
    K->>P: READY
```

**Seguridad (M5): autenticación, ACL y archivo**

```mermaid
flowchart LR
    A["Login<br/>usuario + contraseña"] --> B["Hash con sal<br/>comparar"]
    B -->|falla| C["Registrar intento<br/>bloquear tras N"]
    B -->|OK| D["Sesión"]
    D --> E{"ACL:<br/>sujeto + recurso + permiso"}
    E -->|denegado| F["SEC_DENIED<br/>registrar evento"]
    E -->|permitido| G["Acceso"]
    G --> H["Cifrar texto<br/>XOR / AES-demo / RSA-demo"]
    H --> I["Escribir archivo temporal"]
    I --> J["Leer archivo"]
    J --> K["Descifrar y verificar integridad"]
    K --> L["Eliminar temporal"]
```

**Distribuidos (M6): RPC, Lamport y Bully**

```mermaid
sequenceDiagram
    participant C as Nodo cliente
    participant S as Nodo servidor
    participant L as Resto del clúster
    C->>C: Lamport++ y registrar envío
    C->>S: RPC / mensaje (latencia)
    alt nodo disponible
        S->>S: Lamport = max(local, recibido) + 1
        S-->>C: respuesta
        C->>C: Lamport++
    else nodo caído
        S--xC: descartar paquete
        Note over C,L: Bully elige al nodo disponible de mayor ID
    end
```

---

## 4. Contrato JSON

### 4.1 Módulo `os` (entrada)

```json
{"module": "os", "os": {
  "scheduler": {"algorithm": "RR", "quantum": 3, "preemptive": false},
  "memory": {"mode": "paged", "frames": 6, "replacement": "LRU", "page_fault_penalty": 3,
             "total_memory": 48, "strategy": "FIRST_FIT"},
  "sync": {"buffer_size": 2},
  "io": {"mode": "dma"},
  "security": {"enforce": true,
               "acl": [{"resource": "/datos/proyecto", "subject": "alumno", "permissions": "rw-"}]},
  "distributed": {"nodes": 3},
  "compare": true,
  "processes": [{
    "pid": 1, "name": "Editor", "arrival": 0, "burst": 8, "priority": 3,
    "threads": 2, "parent_pid": -1, "role": "normal", "mem_size": 16, "pages": 4,
    "owner": "alumno", "resource": "/datos/proyecto", "access_op": "write",
    "io_every": 3, "io_duration": 2, "io_device": "disk",
    "remote_node": 1, "remote_op": "rpc"
  }]
}}
```

### 4.2 Salida

- `metrics`: ticks, utilización, espera/retorno/respuesta medias, cambios de contexto, fallos, E/S y mensajes.
- `processes[]`: estado final, espera, retorno, respuesta, fallos, `io_ticks`, `io_ops`, `rpc_ops`, `owner`, `resource`.
- `frames[]`: `tick`, `cpu`, `ready`, `blocked_pf`, `blocked_sem`, `blocked_io`, `job_queue`, `procs[]`, `memory`, `sync` (si aplica).
- `io`, `security`, `distributed`: resumen de los módulos 4–6 dentro de la simulación integrada.
- `gantt[]`, `log[]`, `deadlock`, `timeout` y, con `compare`, `comparison{schedulers, replacement|allocation}`.

---

## 5. GUI (`so-simulator/frontend`)

| Archivo | Rol |
|---|---|
| `engine.py` | Compila si hace falta y ejecuta `sosim`; lee/escribe `shared_data/*.json`. |
| `ui/main_window.py` | Ventana principal y las 10 pestañas. |
| `ui/os_tab.py` | SO integrado: configuración, tabla editable de procesos (18 columnas), reproducción tick a tick, PCB, colas, memoria, semáforos, E/S y clúster. |
| `ui/analysis_tab.py` | Análisis comparativo M1/M3 (planificación y memoria) con exportación `.md`. |
| `ui/analysis_extra_tab.py` | Análisis comparativo M4/M5/M6 + verificación de M2, gráficos y reporte `.md`. |
| `ui/processes_tab.py` | Lab 1B: fork/exec real e hilos. |
| `ui/schedule_tab.py`, `sync_tab.py`, `memory_tab.py`, `io_tab.py`, `security_tab.py`, `distributed_tab.py` | Laboratorios independientes. |
| `ui/os_widgets.py`, `gantt.py`, `charts.py`, `styles.py` | Widgets de CPU/colas/memoria/semáforos, Gantt, gráficos y tema. |

La pestaña «SO integrado» conserva **todos** los campos de los módulos 4–6 al cargar un escenario y al construir el payload (verificado por `test_gui_integracion.py`).

---

## 6. Decisiones y limitaciones

- **Una sola CPU.** Los hilos se muestran en el PCB y se demuestran con `std::thread`, pero el planificador integrado no planifica hilos por separado.
- **Óptimo aproximado en el SO integrado.** El futuro global depende del planificador; con un solo proceso coincide con el óptimo clásico.
- **Cifrado didáctico.** `aes-demo` es una transformación por rondas XOR (no AES real) y `rsa-demo` usa primos pequeños. Se etiqueta como tal en la salida y en la GUI.
- **Referencias de memoria.** Si el escenario no trae `refs`, se generan de forma determinista con localidad (misma semilla ⇒ mismos resultados).
- **Espera** = ticks en la cola de listos; los bloqueos por fallo de página, semáforo, E/S y memoria se reportan aparte.
- **CMake** está incluido, pero la ruta probada y recomendada es `make`.
