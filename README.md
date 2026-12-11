<div align="center">

# SO-Sim — Simulador educativo de Sistema Operativo

![C++17](https://img.shields.io/badge/C%2B%2B-17-00599C?logo=cplusplus&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/GUI-PySide6-41CD52?logo=qt&logoColor=white)
![Pruebas](https://img.shields.io/badge/pruebas-20%20%2B%201%20GUI-brightgreen)
![Estado](https://img.shields.io/badge/estado-completo-brightgreen)

**Visualiza, tick a tick, cómo un sistema operativo planifica procesos, administra memoria, sincroniza hilos, gestiona E/S, aplica seguridad y coordina nodos distribuidos.**

</div>

---

## 📖 Acerca del proyecto

**SO-Sim** es el proyecto integrador del curso **SW407 Sistemas Operativos** (UNI-FIIS). Implementa los **seis módulos** del curso y los integra en un único SO simulado, con un núcleo en **C++17** y una GUI en **Python/PySide6**.

| # | Módulo | Incluye |
|---|---|---|
| 1 | Procesos y planificación | FCFS, SJF, RR, Prioridad; `fork/exec` real; hilos con `std::thread` |
| 2 | Sincronización | Productor-consumidor con mutex y semáforos; modo discreto y realtime |
| 3 | Memoria | Contigua (First/Best/Worst Fit), paginación y FIFO/LRU/Óptimo |
| 4 | E/S y archivos | Sondeo, interrupciones, DMA, buffering, FS y permisos |
| 5 | Seguridad | Autenticación, ACL, cifrado simétrico/asimétrico y cifrado de archivo |
| 6 | Distribuidos | RPC/mensajes, relojes de Lamport, Bully y nodos caídos |

El **SO integrado** ejecuta los seis módulos sobre los mismos PCB y la GUI anima CPU, colas, memoria, semáforos, E/S, ACL y clúster.

## ✨ Características

- **10 pestañas**: SO integrado, Análisis 1–3, Análisis 4–6 y los seis laboratorios (el 1 dividido en planificación y procesos/hilos).
- **fork/exec real** en POSIX (fallback documentado en Windows) y **hilos reales** cuyo contador se verifica.
- **Modo realtime robusto**: si el trabajo está desbalanceado, los hilos se abortan de forma controlada; no se cuelga.
- **Cifrado de archivo real**: escritura, lectura, descifrado, verificación de integridad y borrado del temporal.
- **Análisis comparativo M1–M6** con gráficos y exportación de reportes `.md`.
- **20 pruebas de caja negra + 1 prueba de integración de GUI**.

## 🚀 Inicio rápido

```bash
make -C so-simulator/backend
python3 -m pip install -r so-simulator/frontend/requirements.txt
python3 so-simulator/frontend/main.py
```

O todo en un paso: `./so-simulator/run.sh`.

Solo el motor:

```bash
./so-simulator/backend/build/sosim -i documentacion/ejemplos/demo_os_completo.json
# módulos: processes | schedule | sync | memory | io | security | distributed | os | all
```

## 🧪 Pruebas

```bash
python3 documentacion/pruebas/test_kernel.py
python3 documentacion/pruebas/test_gui_integracion.py
```

## 📂 Estructura

```
so-simulator/        # código: backend C++17 + frontend PySide6
documentacion/       # README, arquitectura, manual, informe, ficha, guía, ejemplos y pruebas
```

## 📚 Documentación

- [README detallado](documentacion/README.md)
- [Arquitectura y diagramas](documentacion/ARQUITECTURA.md)
- [Manual de uso](documentacion/MANUAL.md)
- [Informe final](documentacion/INFORME_FINAL.md)
- [Ficha técnica](documentacion/FICHA_TECNICA.md)
- [Guía de sustentación](documentacion/GUIA_SUSTENTACION.md)

## ⚠️ Limitaciones conocidas

- Una sola CPU: los hilos se demuestran con `std::thread`, pero el planificador integrado no los planifica por separado.
- `aes-demo` es una demo didáctica de rondas XOR, **no AES real**; `rsa-demo` usa primos pequeños.
- Óptimo aproximado en el SO integrado (exacto en el Laboratorio 3 y con un solo proceso).
- En Windows, `fork()` se sustituye por un proceso hijo vía `_popen`.
- La ruta probada es `make`; `CMakeLists.txt` se incluye pero no se probó en el entorno de revisión.
