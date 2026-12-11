# Informe final — SO-Sim: simulador educativo de Sistema Operativo

**Curso:** SW407 Sistemas Operativos — UNI-FIIS
**Proyecto:** Simulador de los módulos 1–6 con SO integrado
**Repositorio:** <https://github.com/devRMQ/Proyecto_SO_2026_2>
**Tecnologías:** C++17 (núcleo) · Python 3.10+ / PySide6 (GUI) · matplotlib · JSON
**Fecha:** diciembre de 2026

> Los nombres y roles del equipo se completan en [`FICHA_TECNICA.md`](FICHA_TECNICA.md).

---

## 1. Resumen ejecutivo

SO-Sim es un simulador educativo que cubre los seis módulos del curso y los integra en un único sistema operativo simulado. El núcleo en C++17 implementa los algoritmos y expone resultados por JSON; la GUI en PySide6 los anima tick a tick. La suite de pruebas incluye **20 pruebas de caja negra** sobre el binario y **1 prueba de integración de la GUI**.

Resultados verificables:

- Planificación: FCFS con espera media **17 ticks**, SJF con **3 ticks**.
- Memoria: FIFO/LRU/Óptimo = **15/12/9** fallos de página en el caso clásico.
- E/S: `polling` consume **48 ticks de CPU**, `interrupt` **17** y `dma` **6**; el throughput de DMA es **184.5 B/tick** frente a **130.7** de polling.
- Seguridad: autenticación y ACL funcionan; el cifrado escribe, lee y descifra un archivo temporal con integridad verificada.
- Distribuidos: RPC entregados con relojes de Lamport y líder Bully correcto ante un nodo caído.
- SO integrado (`demo_os_completo.json`): **20 ticks**, CPU al **100 %**, 6 fallos de página, 12 cambios de contexto, 1 operación de E/S, 3 accesos ACL permitidos, 1 denegado y 2 mensajes distribuidos.

---

## 2. Objetivos

### 2.1 Objetivo general

Construir un simulador funcional, verificable y didáctico de los seis módulos de Sistemas Operativos, con una interfaz que permita observar la interacción entre planificación, memoria, sincronización, E/S, seguridad y distribuidos.

### 2.2 Objetivos específicos

1. Implementar los algoritmos clásicos de planificación y memoria con métricas correctas.
2. Demostrar la sincronización con semáforos/mutex, tanto en modo discreto como con hilos reales.
3. Modelar la E/S (sondeo, interrupciones, DMA) y el sistema de archivos con permisos.
4. Implementar autenticación, ACL, cifrado y una demostración de cifrado de archivo.
5. Simular RPC/mensajes, relojes de Lamport y elección de líder.
6. Integrar los seis módulos en un SO que ejecuta procesos reales simulados tick a tick.
7. Documentar el diseño, el uso, los resultados y las limitaciones.

---

## 3. Arquitectura

La arquitectura completa, los diagramas Mermaid y el contrato JSON están en [`ARQUITECTURA.md`](ARQUITECTURA.md). En resumen:

```mermaid
flowchart LR
    G["GUI PySide6<br/>10 pestañas"] -- input.json --> E["engine.py"]
    E -- subprocess --> C["sosim (C++17)"]
    C -- output.json --> E
    E --> G
    C --> R["Registro de 8 módulos"]
    R --> M1["M1 processes + schedule"]
    R --> M2["M2 sync"]
    R --> M3["M3 memory"]
    R --> M4["M4 io"]
    R --> M5["M5 security"]
    R --> M6["M6 distributed"]
    R --> OS["SO integrado"]
```

**Separación de responsabilidades:** la GUI nunca calcula resultados; solo envía el escenario y dibuja la respuesta. Esto permite probar el núcleo por CLI, reutilizar la lógica y repartir el trabajo.

---

## 4. Desarrollo por módulo

### 4.1 Módulo 1 — Procesos, hilos y planificación

**Implementación**

- `scheduler.cpp`: FCFS, SJF, RR y Prioridad. SJF y Prioridad pueden ser apropiativos. Genera Gantt, espera, retorno, respuesta y cambios de contexto.
- `processes_sim.cpp`: demostración **real** de `fork()` + `execl()` + `waitpid()` en POSIX (fallback con proceso hijo en Windows) y de hilos `std::thread` protegidos por `std::mutex`.
- El árbol de procesos se construye con `pid`, `parent_pid` y `children`.
- GUI: «Lab 1A: Planificación» y «Lab 1B: Procesos e hilos».

**Evidencia**

```
FCFS: P1=24, P2=3, P3=3  → espera media 17
SJF : P2=3, P3=3, P1=24  → espera media 3
Hilos: esperado 6000, observado 6000, mutex_protected=true
fork/exec: parent_pid ≠ child_pid, exit_code=0, salida="SO-Sim demo"
```

**Estado:** completo. Los hilos se demuestran con `std::thread`; el planificador integrado sigue siendo de una sola CPU (se documenta como limitación).

### 4.2 Módulo 2 — Sincronización

**Implementación**

- `sync_sim.cpp`: productor-consumidor con semáforos `empty`, `full` y `mutex`.
- Modo discreto: simulación por pasos con detección de overflow, underflow e interbloqueo.
- Modo `realtime`: hilos reales con `std::mutex` y `condition_variable`.
- **Corrección clave:** si el trabajo está desbalanceado, los hilos sin contraparte se abortan de forma controlada. Antes, un escenario como 2 productores × 5 ítems y 1 consumidor × 5 ítems dejaba el proceso esperando para siempre.

**Evidencia**

| Escenario | Resultado |
|---|---|
| 2 productores × 5, 2 consumidores × 5, realtime | `produced=10`, `consumed=10`, `balanced_workload=true`, `final_buffer=0` |
| 2 productores × 5, 1 consumidor × 5, realtime | termina; `balanced_workload=false`, `consumed=5`, sin interbloqueo |
| Productor/consumidor en el SO integrado | sin overflow/underflow, buffer ≤ capacidad |

**Estado:** completo. La prueba de regresión del caso desbalanceado está en `test_kernel.py`.

### 4.3 Módulo 3 — Gestión de memoria

**Implementación**

- `memory_sim.cpp`: asignación contigua First/Best/Worst Fit con mapa de bloques, huecos y fragmentación externa.
- Paginación con reemplazo FIFO, LRU y Óptimo.
- En el SO integrado, un fallo de página bloquea al proceso durante `page_fault_penalty` ticks.
- Comparación de algoritmos con el mismo patrón de referencias.

**Evidencia**

| Algoritmo | Fallos (3 marcos, caso clásico) |
|---|---|
| FIFO | 15 |
| LRU | 12 |
| Óptimo | 9 |

En `demo_os_completo.json`: 6 fallos sobre 22 referencias (27.3 %).

**Estado:** completo.

### 4.4 Módulo 4 — Entrada/Salida y archivos

**Implementación**

- `io_sim.cpp`: modelos de `polling`, `interrupt` y `dma`; buffering simple/doble; dispositivos con latencia y bloques.
- Sistema de archivos contiguo, enlazado e indexado; propietarios, permisos `rwx` y verificación de operaciones.
- En el SO integrado, `io_every`/`io_duration` bloquean al proceso y el modo de E/S acumula IRQ y overhead.

**Evidencia**

| Modo | Ticks totales | Ticks de CPU | IRQ | Overhead | Throughput |
|---|---|---|---|---|---|
| polling | 48 | 48 | 0 | 100.0 % | 130.7 B/tick |
| interrupt | 48 | 17 | 14 | 35.4 % | 130.7 B/tick |
| dma | 34 | 6 | 3 | 17.6 % | 184.5 B/tick |

**Estado:** completo.

### 4.5 Módulo 5 — Seguridad

**Implementación**

- `security_sim.cpp`: usuarios con contraseña y hash salteado, bloqueo por intentos fallidos y ACL por recurso/permiso.
- Cifrado simétrico (`xor`, `aes-demo`) y asimétrico didáctico (`rsa-demo`).
- **Cifrado de archivo:** escribe el cifrado en un archivo temporal, lo vuelve a leer, lo descifra, compara con el original y elimina el archivo.
- Comparación de virtualización (VM vs contenedor).

**Evidencia**

```
auth_success=2, auth_failed=4, access_allowed=3, access_denied=2
file_demo: written=true, read=true, decrypted_matches=true, removed=true, ok=true
```

**Estado:** completo, con una aclaración importante: `aes-demo` es una demo didáctica de rondas XOR, **no AES real**; `rsa-demo` usa primos pequeños. La salida y la GUI lo etiquetan así.

### 4.6 Módulo 6 — Sistemas distribuidos

**Implementación**

- `distributed_sim.cpp`: nodos con estado y latencia, mensajes/RPC, reintentos, relojes de Lamport y elección de líder Bully.
- En el SO integrado, al terminar un proceso con `remote_node >= 0` se envía un RPC y avanza el reloj de Lamport.

**Evidencia**

```
protocol=rpc, leader_id=2, delivered_packets=5, dropped_packets=0,
rpcs_completed=2, avg_latency=6.0
```

Con un nodo caído, el paquete se descarta y el líder se elige entre los nodos disponibles.

**Estado:** completo.

### 4.7 SO integrado

`os_sim.cpp` ejecuta los seis módulos sobre los mismos PCB. En cada tick: llegadas y ACL → cola de trabajos → fallos de página → E/S → expropiación → despacho/ejecución (CPU, semáforos, RPC, E/S) → fin de quantum → detección de interbloqueo. Cada tick se guarda como frame para la GUI.

Resultado del escenario `demo_os_completo.json`:

| Métrica | Valor |
|---|---|
| Ticks totales | 20 |
| Utilización de CPU | 100 % |
| Espera media | 8.0 |
| Retorno medio | 18.7 |
| Respuesta media | 0.7 |
| Cambios de contexto | 12 |
| Fallos de página | 6 (27.3 %) |
| Operaciones de E/S | 1 (DMA, 1 IRQ) |
| ACL | 3 permitidos, 1 denegado |
| Mensajes distribuidos | 2 |

Procesos: `KernelInit` termina con 1 E/S y 1 RPC; `Productor` y `Consumidor` terminan; `Intruso` queda `SEC_DENIED` por ACL.

---

## 5. Análisis comparativo

La GUI incorpora dos pestañas de análisis:

- **Análisis 1–3:** compara FCFS/SJF/RR/Prioridad y FIFO/LRU/Óptimo (o First/Best/Worst Fit) sobre el escenario actual; genera gráficos y un reporte `.md`.
- **Análisis 4–6:** compara `polling`/`interrupt`/`dma`, evalúa autenticación/ACL/cifrado, resume el clúster (Lamport, líder, latencia) y verifica las invariantes de sincronización; también exporta un reporte `.md`.

Conclusiones cuantitativas:

1. **Planificación:** SJF minimiza la espera media en el caso clásico (3 vs 17 de FCFS); RR y Prioridad permiten explorar el compromiso respuesta/equidad.
2. **Memoria:** Óptimo reduce los fallos (9) frente a LRU (12) y FIFO (15); LRU se acerca al óptimo sin conocimiento del futuro.
3. **E/S:** DMA reduce el costo de CPU de 48 a 6 ticks y las IRQ de 14 a 3, a cambio de mayor latencia por bloque; es el mejor throughput en el escenario probado.
4. **Seguridad:** la ACL bloquea accesos no autorizados y el cifrado de archivo demuestra el flujo completo escritura → lectura → descifrado → verificación.
5. **Distribuidos:** Lamport mantiene el orden causal y Bully elige un líder disponible; los nodos caídos provocan descartes controlados.
6. **Sincronización:** los semáforos mantienen `mutex + empty + full` consistentes; el modo realtime no se cuelga con cargas desbalanceadas.

---

## 6. Pruebas y verificación

### 6.1 Pruebas de caja negra (`test_kernel.py`)

20 pruebas que cubren:

- Planificación (FCFS, SJF), memoria (FIFO/LRU/Óptimo), sincronización discreta y realtime.
- Regresión del cuelgue realtime desbalanceado.
- `fork/exec` e hilos reales.
- E/S y permisos del sistema de archivos.
- Seguridad (XOR, AES-demo, RSA-demo) y cifrado de archivo.
- Distribuidos (Lamport, Bully, nodos caídos).
- SO integrado: FCFS contiguo, fallos de página, bloqueo por fallo, espera/rechazo de memoria, productor-consumidor, interbloqueo, capacidad de marcos, comparación y *thrashing*.
- `demo_all.json` y `demo_os_completo.json` de extremo a extremo.

Resultado: **todas pasan**.

### 6.2 Pruebas de integración de la GUI (`test_gui_integracion.py`)

Verifica en modo *offscreen*:

- Existencia de las 10 pestañas.
- Que cargar `demo_os_completo.json` conserva `io`, `security`, `distributed` y los campos `owner`, `resource`, `access_op`, `io_*`, `remote_*`.
- Que el SO integrado ejecuta los módulos 4–6 y lo refleja en el resumen.

Resultado: **pasa**.

### 6.3 Compilación

```bash
make -C so-simulator/backend clean && make -C so-simulator/backend
```

Compila con `-std=c++17 -Wall -Wextra -pthread` sin errores ni advertencias en el entorno probado (macOS, Clang). `CMakeLists.txt` usa el mismo estándar y `file(GLOB ...)`, por lo que incluye automáticamente los archivos nuevos; la ruta CMake no se pudo ejecutar en el entorno de revisión porque `cmake` no estaba instalado.

---

## 7. Trazabilidad con la propuesta

| Requisito | Implementación | Evidencia | Estado |
|---|---|---|---|
| M1: FCFS, SJF, RR, Prioridad | `scheduler.cpp` | Pruebas FCFS=17, SJF=3; Gantt | ✅ |
| M1: fork/exec | `processes_sim.cpp` | `fork()+execl()+waitpid()` real; exit 0 | ✅ |
| M1: hilos | `std::thread` + `std::mutex` | `observado == hilos × iteraciones` | ✅ |
| M2: semáforos/mutex | `sync_sim.cpp` | `empty/full/mutex`, sin carreras | ✅ |
| M2: sin interbloqueo | Modo discreto + aborto controlado realtime | Interbloqueo detectado; realtime no se cuelga | ✅ |
| M3: contigua + fragmentación | `memory_sim.cpp` | First/Best/Worst, huecos, rechazos | ✅ |
| M3: paginación + FIFO/LRU/Óptimo | `memory_sim.cpp` | 15/12/9 fallos | ✅ |
| M3: comparación con el mismo patrón | `compare` en memoria y SO | Tabla comparativa | ✅ |
| M4: sondeo, interrupciones, DMA | `io_sim.cpp` | 48/17/6 ticks de CPU | ✅ |
| M4: buffering | `simulate_buffering` | Simple/doble; métricas | ✅ |
| M4: FS contiguo/enlazado/indexado + permisos | `simulate_filesystem` | Operaciones permitidas/denegadas | ✅ |
| M5: autenticación | `security_sim.cpp` | Hash salteado, bloqueo | ✅ |
| M5: ACL | `security_sim.cpp` y SO integrado | 3 permitidos / 1–2 denegados | ✅ |
| M5: cifrado simétrico/asimétrico | XOR, AES-demo, RSA-demo | Integridad verificada | ✅ |
| M5: cifrado/descifrado de archivo | `run_file_cipher_demo` | Escritura, lectura, descifrado, borrado | ✅ |
| M5: virtualización | `virtualization_comparison` | VM vs contenedor | ✅ |
| M6: RPC/mensajes | `distributed_sim.cpp` | 5 entregados, 2 RPC | ✅ |
| M6: Lamport | Relojes por nodo | `lamport_recv > lamport_send` | ✅ |
| M6: tolerancia a fallos | Nodos caídos, reintentos, Bully | Descarte y líder correcto | ✅ |
| SO integrado M1–M6 | `os_sim.cpp` + GUI | `demo_os_completo.json` | ✅ |
| Documentación | README, arquitectura, manual, informe, ficha, guía | Este repositorio | ✅ |
| Análisis comparativo con gráficos | `analysis_tab.py`, `analysis_extra_tab.py` | Gráficos y reportes `.md` | ✅ |
| Git y evidencia de equipo | Repositorio con historial y roles | GitHub + ficha técnica | ✅/⚠️ completar nombres |

---

## 8. Limitaciones y trabajo futuro

1. **Una sola CPU en el SO integrado.** Los hilos se demuestran, pero no se planifican por separado. Trabajo futuro: planificador de hilos y modelo SMP.
2. **Criptografía didáctica.** `aes-demo` no es AES. Trabajo futuro: OpenSSL o libsodium, y GPG para archivos.
3. **Óptimo aproximado en el integrado.** Depende del planificador; con un proceso es exacto.
4. **Windows:** `fork()` se sustituye por `_popen`; el PID del hijo no se expone en ese fallback.
5. **CMake** incluido pero no probado en el entorno de revisión; la ruta recomendada es `make`.
6. **Sustentación:** la guía está en [`GUIA_SUSTENTACION.md`](GUIA_SUSTENTACION.md); las diapositivas se elaboran fuera del repositorio.

---

## 9. Conclusiones

1. Los seis módulos están implementados y son ejecutables de forma independiente y integrada.
2. Los resultados de los algoritmos clásicos coinciden con los valores esperados, lo que respalda la corrección del núcleo.
3. La integración va más allá de sumar módulos: un proceso puede fallar de página, bloquearse en un semáforo, solicitar E/S, ser denegado por ACL y enviar un RPC, todo en la misma línea de tiempo.
4. La GUI permite observar y explicar esos fenómenos tick a tick, y exportar evidencia para el informe.
5. Las pruebas automatizadas cubren los casos felices, los casos límite y las regresiones detectadas durante la revisión.
6. La documentación ahora describe lo que realmente hace el sistema, incluidas sus limitaciones, sin presentar demos didácticas como implementaciones de producción.

---

## 10. Referencias

- Silberschatz, A., Galvin, P. B., Gagne, G. *Operating System Concepts*.
- Tanenbaum, A. S., Van Steen, M. *Distributed Systems*.
- Documentación de C++17 (`std::thread`, `std::mutex`, `std::condition_variable`, `std::filesystem`).
- Documentación de PySide6 y matplotlib.
- Repositorio del curso y propuesta del proyecto SW407.
