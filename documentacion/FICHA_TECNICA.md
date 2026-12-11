# Ficha técnica del proyecto

## 1. Datos generales

| Campo | Valor |
|---|---|
| Nombre del proyecto | SO-Sim — Simulador educativo de Sistema Operativo |
| Curso | SW407 Sistemas Operativos |
| Facultad | UNI-FIIS |
| Repositorio | <https://github.com/devRMQ/Proyecto_SO_2026_2> |
| Lenguajes | C++17 (núcleo) · Python 3.10+ (GUI) |
| GUI | PySide6 (Qt 6) |
| Gráficos | matplotlib |
| Formato de intercambio | JSON |
| Build | `make` (probado) · CMake ≥ 3.15 (incluido) |
| Pruebas | `test_kernel.py` (20) · `test_gui_integracion.py` (1) |

## 2. Equipo y roles

> **Completar los nombres reales antes de la entrega.** La tabla deja explícitas las responsabilidades para la rúbrica de trabajo en equipo.

| Integrante | Rol | Responsabilidad principal | Evidencia |
|---|---|---|---|
| devRMQ (GitHub) | Arquitectura y núcleo | Diseño general, integración del SO, planificación y memoria | Commits del repositorio |
| Morales Quispe Rodrigo (devRMQ) | Sincronización y E/S | Módulos 2 y 4, pruebas de semáforos y archivos | Commits / pruebas |
| Luna Roca Fabrizio Santiago| Seguridad y distribuidos | Módulos 5 y 6, cifrado, ACL, Lamport/Bully | Commits / pruebas |
| Romani Cuyo Gabriel Alberto | GUI y documentación | Pestañas, análisis comparativo, manual e informe | Commits / documentos |

Responsabilidades transversales: revisión cruzada de pruebas, verificación de resultados clásicos y preparación de la sustentación.

## 3. Justificación tecnológica

La propuesta admite **C y/o Python**. Se eligió:

- **C++17 para el núcleo** porque permite modelar con precisión los recursos del SO (PCB, marcos, semáforos), usar `std::thread`, `std::mutex`, `std::condition_variable` y `std::filesystem`, y demostrar `fork/exec` con APIs del sistema. C++17 es compatible con C y añade RAII y contenedores que reducen errores sin ocultar el comportamiento de bajo nivel. Se compila con `-Wall -Wextra -pthread`.
- **Python 3.10+ con PySide6 para la GUI** porque acelera el desarrollo de una interfaz rica (tablas, animación, gráficos) y mantiene el núcleo desacoplado mediante JSON.
- **JSON como contrato** porque es legible, versionable y permite probar el motor por CLI sin la GUI.

No se usa un solo lenguaje: la división C++/Python es deliberada y se justifica por el rol de cada capa.

## 4. Requisitos y ejecución

```bash
# Requisitos: compilador C++17, make (o CMake), Python 3.10+
make -C so-simulator/backend
python3 -m pip install -r so-simulator/frontend/requirements.txt
python3 so-simulator/frontend/main.py
```

Pruebas:

```bash
python3 documentacion/pruebas/test_kernel.py
python3 documentacion/pruebas/test_gui_integracion.py
```

## 5. Alcance implementado

| Módulo | Estado | Observación |
|---|---|---|
| 1. Procesos y planificación | Completo | FCFS/SJF/RR/Prioridad, fork/exec real e hilos reales |
| 2. Sincronización | Completo | Semáforos/mutex, modo discreto y realtime robusto |
| 3. Memoria | Completo | Contigua, paginación, FIFO/LRU/Óptimo, comparación |
| 4. E/S y archivos | Completo | Sondeo/interrupciones/DMA, buffering, FS y permisos |
| 5. Seguridad | Completo | Auth, ACL, cifrado y archivo real, VM vs contenedor |
| 6. Distribuidos | Completo | RPC/mensajes, Lamport, Bully, fallos |
| SO integrado | Completo | Los seis módulos sobre los mismos PCB, con GUI |

## 6. Cronograma de trabajo

| Semana | Entregable | Estado |
|---|---|---|
| 1 | Ficha técnica, roles y propuesta | ✅ |
| 2–3 | Arquitectura y contrato JSON | ✅ |
| 4 | Módulo 1 (planificación, fork/exec, hilos) | ✅ |
| 5 | Módulo 2 (sincronización) | ✅ |
| 6–7 | Módulo 3 (memoria) y primeras pruebas | ✅ |
| 8–9 | Módulo 4 (E/S y archivos) | ✅ |
| 10–11 | Módulo 5 (seguridad) | ✅ |
| 12–13 | Módulo 6 (distribuidos) | ✅ |
| 14 | SO integrado y GUI completa | ✅ |
| 15 | Pruebas, documentación y sustentación | ✅ |

## 7. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Cuelgue del modo realtime | Aborto controlado y prueba de regresión con carga desbalanceada |
| Resultados distintos entre ejecuciones | Referencias de memoria deterministas y escenarios JSON versionados |
| Criptografía presentada como real | Etiquetas explícitas «didáctico» y limitaciones documentadas |
| Dependencia de PySide6 | Pruebas del núcleo por CLI independientes de la GUI |
| `fork()` no disponible en Windows | Fallback documentado con `_popen` |
| Pérdida de trabajo | Repositorio Git con historial y rama de integración |

## 8. Entregables

- Código fuente del núcleo y de la GUI.
- Escenarios de ejemplo (`documentacion/ejemplos/`).
- Pruebas automatizadas.
- `README.md`, `ARQUITECTURA.md`, `MANUAL.md`, `INFORME_FINAL.md`, esta ficha y la guía de sustentación.
- Repositorio GitHub actualizado.
