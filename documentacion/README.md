# SO-Sim — Simulador educativo de Sistema Operativo (Módulos 1–6)

Proyecto integrador de **SW407 Sistemas Operativos** (UNI-FIIS). Implementa y visualiza los **seis módulos** del curso:

| # | Módulo | Qué se simula |
|---|---|---|
| 1 | Procesos y planificación | FCFS, SJF, RR y Prioridad; fork/exec real; hilos con `std::thread`; PCB y diagrama de Gantt |
| 2 | Sincronización | Productor-consumidor con mutex y semáforos; modo discreto y modo con hilos reales |
| 3 | Memoria | Asignación contigua (First/Best/Worst Fit), paginación y reemplazo FIFO/LRU/Óptimo |
| 4 | E/S y archivos | Sondeo, interrupciones y DMA; buffering; FS contiguo, enlazado e indexado; permisos |
| 5 | Seguridad | Autenticación con hash salteado, ACL, cifrado simétrico/asimétrico y cifrado de un archivo real; VM vs contenedor |
| 6 | Sistemas distribuidos | RPC y paso de mensajes, relojes de Lamport, elección de líder Bully, nodos caídos |

Además hay un **SO integrado** que ejecuta los seis módulos sobre los mismos procesos (PCB), tick a tick, con una GUI que anima CPU, colas, memoria, semáforos, E/S, seguridad, clúster y registro del kernel.

El **núcleo va en C++17** (`sosim`) y se ejecuta como proceso independiente. **Python/PySide6** lo lanza con `subprocess`, lee el JSON de salida y lo anima. El contrato JSON mantiene los módulos desacoplados.

---

## Características principales

- **Simulación integrada M1–M6**: los procesos sufren fallos de página, se bloquean en semáforos, hacen E/S, pasan por ACL y envían RPC a otros nodos.
- **fork/exec real** (`fork()` + `execl()` + `waitpid()` en POSIX; fallback con proceso hijo en Windows) y **hilos reales** con `std::thread`/`std::mutex` cuyo contador se verifica contra `hilos × iteraciones`.
- **Modo realtime robusto**: si el trabajo de productores y consumidores está desbalanceado, los hilos restantes se abortan de forma controlada y se reporta `balanced_workload=false` en vez de colgarse.
- **Cifrado de archivo real**: el Módulo 5 escribe el texto cifrado en un archivo temporal, lo vuelve a leer, lo descifra y comprueba la integridad; luego elimina el archivo.
- **GUI con 10 pestañas**: SO integrado, dos análisis comparativos y los seis laboratorios (el 1 se divide en planificación y procesos/hilos).
- **Análisis comparativo M1–M6** con gráficos y exportación de reportes `.md`.
- **Pruebas de caja negra** contra el binario y **pruebas de integración de la GUI**.

---

## Organización de carpetas

```
SO-Sim-Completo/
├── README.md                      # portada del repositorio
├── so-simulator/                  # SOLO CÓDIGO
│   ├── backend/                   #   núcleo C++17
│   │   ├── src/                   #     módulos, scheduler, memoria, sync, E/S, seguridad, distribuidos
│   │   ├── include/nlohmann/      #     JSON header-only
│   │   ├── Makefile               #     compilación con make
│   │   └── CMakeLists.txt         #     compilación con CMake
│   ├── frontend/                  #   GUI PySide6 + puente subprocess
│   │   └── ui/                    #     pestañas, widgets, gráficos
│   └── run.sh                     #   compila y abre la GUI en un paso
└── documentacion/                 # TODO LO QUE NO ES CÓDIGO
    ├── README.md                  #   este archivo
    ├── ARQUITECTURA.md            #   diseño, diagramas y contrato JSON
    ├── MANUAL.md                  #   manual de uso de la GUI y del CLI
    ├── INFORME_FINAL.md           #   informe técnico con resultados y conclusiones
    ├── FICHA_TECNICA.md           #   datos del proyecto, equipo, roles y justificación tecnológica
    ├── GUIA_SUSTENTACION.md       #   guion de la demostración oral
    ├── ejemplos/                  #   escenarios JSON
    └── pruebas/                   #   test_kernel.py y test_gui_integracion.py
```

`shared_data/` (el `input.json`/`output.json` que intercambian la GUI y el núcleo) se crea sola dentro de `so-simulator/` la primera vez que ejecutas la GUI.

---

## Requisitos

- Compilador C++17 (Clang/GCC/MSVC) y `make`, o CMake ≥ 3.15
- Python 3.10+
- `pip install -r so-simulator/frontend/requirements.txt` (PySide6 y matplotlib)

## Cómo correrlo (desde la carpeta raíz)

```bash
make -C so-simulator/backend                                   # compila el núcleo
python3 -m pip install -r so-simulator/frontend/requirements.txt
python3 so-simulator/frontend/main.py                          # abre la GUI
```

O todo en un paso: `./so-simulator/run.sh` (si da *Permission denied*: `chmod +x so-simulator/run.sh`).

> El `Makefile` compila todo `backend/src/*.cpp` (incluido `processes_sim.cpp`), pero **no detecta cambios en los `.hpp`**. Si editas un header: `make -C so-simulator/backend clean && make -C so-simulator/backend`.

### Solo el motor, por terminal

```bash
./so-simulator/backend/build/sosim -i documentacion/ejemplos/demo_os_completo.json
./so-simulator/backend/build/sosim -i documentacion/ejemplos/demo_all.json -m io
# módulos: processes | schedule | sync | memory | io | security | distributed | os | all
```

---

## Pruebas

```bash
python3 documentacion/pruebas/test_kernel.py          # caja negra (núcleo C++)
python3 documentacion/pruebas/test_gui_integracion.py # GUI offscreen (PySide6)
```

`test_kernel.py` verifica, entre otras cosas:

- FCFS con espera media 17 y SJF con espera media 3.
- FIFO/LRU/Óptimo = 15/12/9 fallos de página.
- Productor-consumidor sin overflow/underflow, incluido el **modo realtime balanceado** y el **desbalanceado que antes se colgaba**.
- `fork/exec` real y contador de hilos `observado == hilos × iteraciones`.
- E/S: `cpu_ticks(polling) > cpu_ticks(interrupt) > cpu_ticks(dma)` y permisos del FS.
- Seguridad: integridad del cifrado y **cifrado/descifrado de un archivo temporal** para XOR, AES-demo y RSA-demo.
- Distribuidos: líder Bully correcto, RPC entregado y paquete descartado con nodo caído.
- `demo_all.json` contiene los seis módulos y `demo_os_completo.json` termina con E/S, ACL y RPC ejecutados.

`test_gui_integracion.py` comprueba que la pestaña «SO integrado» conserva `io`, `security`, `distributed` y todos los campos por proceso (`owner`, `resource`, `access_op`, `io_*`, `remote_*`), y que el escenario completo se ejecuta desde la GUI.

---

## Documentación

- **[ARQUITECTURA.md](ARQUITECTURA.md)** — diseño, diagramas Mermaid, contrato JSON y decisiones.
- **[MANUAL.md](MANUAL.md)** — uso paso a paso de las 10 pestañas y del CLI.
- **[INFORME_FINAL.md](INFORME_FINAL.md)** — informe técnico con resultados y conclusiones por módulo.
- **[FICHA_TECNICA.md](FICHA_TECNICA.md)** — datos, equipo, roles, justificación de C++17 + Python.
- **[GUIA_SUSTENTACION.md](GUIA_SUSTENTACION.md)** — guion de la sustentación oral.

---

## Limitaciones conocidas

- **Una sola CPU**: los hilos se muestran en el PCB y se demuestran con `std::thread`, pero el planificador del SO integrado no planifica hilos por separado.
- **Cifrado didáctico**: `aes-demo` es una transformación por rondas XOR (no AES real) y `rsa-demo` usa primos pequeños. Se documenta así para evitar afirmaciones incorrectas; el objetivo es explicar el flujo, no sustituir OpenSSL/GPG.
- **Óptimo aproximado en el SO integrado**: el futuro global depende del planificador; con un solo proceso coincide con el óptimo clásico.
- **Windows**: `fork()` no existe; el Módulo 1 usa un proceso hijo vía `_popen` y lo indica en `mechanism`.
- **CMake**: el proyecto incluye `CMakeLists.txt`, pero la ruta probada y recomendada es `make`.
