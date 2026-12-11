# Manual de uso de SO-Sim

## 0. Puesta en marcha

```bash
make -C so-simulator/backend
python3 -m pip install -r so-simulator/frontend/requirements.txt
python3 so-simulator/frontend/main.py
```

También puede usar `./so-simulator/run.sh`, que compila y abre la GUI. La primera vez que se ejecuta se crea `so-simulator/shared_data/` con `input.json` y `output.json`.

La ventana tiene **10 pestañas**:

1. SO integrado
2. Análisis 1–3
3. Análisis 4–6
4. Lab 1A: Planificación
5. Lab 1B: Procesos e hilos
6. Lab 2: Sincronización
7. Lab 3: Memoria
8. Lab 4: E/S y Archivos
9. Lab 5: Seguridad
10. Lab 6: Distribuidos

---

## 1. Pestaña «SO integrado»

### 1.1 Configuración del sistema

| Control | Uso |
|---|---|
| Planificador | FCFS, SJF, RR o Prioridad. |
| Quantum | Solo para RR. |
| Apropiativo | SJF/Prioridad pueden expropiar. |
| Memoria | Paginada o contigua. |
| Marcos / Reemplazo / Penalización | Solo paginada: marcos físicos, FIFO/LRU/Óptimo y ticks de bloqueo por fallo. |
| Mem. total / Asignación | Solo contigua: unidades totales y First/Best/Worst Fit. |
| Buffer prod/cons | Capacidad del buffer del Módulo 2. |
| Modo E/S | `dma`, `interrupt` o `polling` (Módulo 4). |
| Nodos distribuidos | Cantidad de nodos del clúster (Módulo 6). |
| Aplicar ACL | Activa el control de acceso del Módulo 5. |

### 1.2 Tabla de procesos

Cada fila define un proceso. Las columnas son editables:

`PID · Nombre · Llegada · Ráfaga · Prioridad · Hilos · Padre · Rol · Mem · Pág. · Dueño · Recurso · Acceso · E/S c/ · E/S dur · Dispositivo · Nodo · Op. remota`

Las últimas ocho columnas pertenecen a los módulos 4–6:

- **Dueño / Recurso / Acceso**: sujeto, recurso y operación (`read`, `write`, `execute`) evaluados contra la ACL.
- **E/S c/ y E/S dur**: cada cuántos ticks de CPU solicita E/S y cuántos ticks dura el bloqueo.
- **Dispositivo**: nombre lógico del dispositivo (`disk`, `nic`, etc.).
- **Nodo / Op. remota**: nodo remoto destino (`-1` = sin RPC) y operación enviada.

Los botones **Añadir proceso**, **Quitar**, **Cargar escenario…** y **▶ Simular** están en la barra superior. Los PID deben ser únicos.

### 1.3 Reproducción

- **▶ Simular** ejecuta el núcleo y reproduce la simulación automáticamente.
- **Pausa/Reproducir**, **◀ ▶**, **⏮ ⏭** y la barra permiten navegar tick a tick.
- **Velocidad** cambia el intervalo de animación (0.5x a 10x).

### 1.4 Paneles

- **CPU**: proceso en ejecución y ticks restantes.
- **Colas**: listos, fallo de página, semáforo, espera de memoria y **bloqueados por E/S**.
- **Tabla**: PCB en vivo (estado, restante, fallos).
- **Memoria**: marcos (con `…` durante la carga) o bloques contiguos y huecos.
- **Sincronización**: `mutex`, `empty`, `full` y buffer.
- **Clúster**: relojes de Lamport por nodo.
- **Registro del kernel**: dispatch, fallos, `wait/signal`, ACL, E/S, RPC, fin de quantum, etc.
- **Gantt** y **línea de resultado** con métricas finales de los seis módulos.

### 1.5 Experimentos sugeridos

| Cambio | Qué observar |
|---|---|
| RR quantum 1 vs 6 | Más/menos cambios de contexto y distinta espera. |
| Marcos 3 vs 10 | Paso de *thrashing* a casi sin fallos. |
| Productor con ráfaga 6 y consumidor con ráfaga 3 | Interbloqueo detectado (el productor se bloquea en `empty`). |
| Memoria contigua con 24 u. totales | Procesos que esperan o son rechazados. |
| `io_every=3`, `io_duration=2`, modo `polling` vs `dma` | Diferencia de IRQ y overhead de CPU. |
| Proceso con `owner=invitado` y `access_op=write` sobre `/datos/proyecto` | Estado `SEC_DENIED`. |
| Proceso con `remote_node` distinto de `-1` | Mensajes y relojes de Lamport al terminar. |

---

## 2. Pestaña «Análisis 1–3»

Ejecuta el escenario actual con FCFS, SJF, RR y Prioridad, y con FIFO/LRU/Óptimo (paginado) o First/Best/Worst Fit (contiguo). Muestra gráficos, conclusiones automáticas y permite **exportar un reporte `.md`**.

---

## 3. Pestaña «Análisis 4–6»

Ejecuta E/S, seguridad y distribuidos, y verifica la sincronización:

- **E/S**: compara `polling`, `interrupt` y `dma` (ticks de CPU, IRQ, throughput) y el sistema de archivos.
- **Seguridad**: autenticación, ACL y cifrado/descifrado de un archivo temporal.
- **Distribuidos**: RPC/mensajes, líder Bully, latencia, nodos y relojes de Lamport.
- **Sincronización**: invariantes del productor-consumidor.

El botón **Exportar reporte (.md)** guarda tablas y conclusiones para el informe.

---

## 4. Laboratorios

### Lab 1A: Planificación
Lista de procesos editable, algoritmo, quantum y opción apropiativa. Muestra Gantt, métricas por proceso, promedios y comparación de los cuatro algoritmos.

### Lab 1B: Procesos e hilos
- **Hilos** e **Iteraciones/hilo**: carga de trabajo de los `std::thread`.
- **Ejecutar fork/exec real**: crea un proceso hijo con `fork()+execl()` (POSIX) o `_popen` (Windows).
- **Mensaje del hijo**: texto que imprime el proceso hijo.
- La tabla muestra el árbol de procesos y el panel derecho el PID padre/hijo, salida, exit code y la verificación `observado == hilos × iteraciones`.

### Lab 2: Sincronización
Configura productores, consumidores, buffer e ítems. El modo **discreto** usa pasos y detecta interbloqueo; el modo **Hilos reales** usa `std::thread`.

> Si los totales están desbalanceados (`producers × items_per_producer ≠ consumers × items_per_consumer`), el modo realtime **aborta de forma controlada** los hilos que ya no tienen contraparte y reporta `balanced_workload=false`. No se cuelga.

### Lab 3: Memoria
- **Contigua**: tamaño total, estrategia y solicitudes ALLOC/FREE; mapa de bloques, huecos y fragmentación externa.
- **Paginada**: marcos, algoritmo y cadena de referencias; fallos y comparación.

### Lab 4: E/S y Archivos
Modo de transferencia, buffering, dispositivos y sistema de archivos (contiguo/enlazado/indexado) con archivos, propietarios, permisos rwx y operaciones. Muestra tiempos, IRQ, overhead, bloques usados y si cada operación fue permitida.

### Lab 5: Seguridad
Usuarios y contraseñas, ACL, cifrado (`xor`, `aes-demo`, `rsa-demo`) y comparación VM/contenedor. Incluye la demostración de **archivo**: escribe el cifrado, lo lee, lo descifra y verifica integridad.

> `aes-demo` es una demo didáctica de rondas XOR, **no AES real**. `rsa-demo` usa primos pequeños. Así se evita presentar como criptografía de producción algo que no lo es.

### Lab 6: Distribuidos
Nodos (online/fallido, latencia), mensajes/RPC, reintentos y protocolo. Muestra timeline, relojes de Lamport, líder Bully y métricas de entrega/descarte.

---

## 5. Uso por línea de comandos

```bash
./so-simulator/backend/build/sosim -i escenario.json -o salida.json
./so-simulator/backend/build/sosim -i escenario.json -m io --stdout
./so-simulator/backend/build/sosim -i documentacion/ejemplos/demo_os_completo.json
```

Módulos disponibles: `processes`, `schedule`, `sync`, `memory`, `io`, `security`, `distributed`, `os`, `all`.

Si se omite `-o`, el programa imprime el JSON en la salida estándar. Si se omite `-m`, usa el campo `module` del escenario.

---

## 6. Pruebas

```bash
python3 documentacion/pruebas/test_kernel.py
python3 documentacion/pruebas/test_gui_integracion.py
```

La primera prueba requiere el binario compilado. La segunda requiere PySide6 y matplotlib y se ejecuta en modo *offscreen*.

---

## 7. Solución de problemas

| Síntoma | Solución |
|---|---|
| `Nothing to be done for 'all'` | No es un error: el binario ya está actualizado. |
| Cambié un `.hpp` y no cambia nada | `make -C so-simulator/backend clean && make -C so-simulator/backend`. |
| `ERROR: falta -i input.json` | Ejecute `./so-simulator/backend/build/sosim -i documentacion/ejemplos/demo_os.json`. |
| `externally-managed-environment` al instalar | Use un entorno virtual: `python3 -m venv .venv && source .venv/bin/activate`. |
| La GUI no encuentra el binario | Compile con `make -C so-simulator/backend` o ejecute `so-simulator/run.sh`. |
| El modo realtime muestra `balanced_workload=false` | Es informativo: el trabajo no estaba balanceado y los hilos restantes se abortaron sin bloquear. |
| `cmake: command not found` | Use `make`; es la ruta probada. |
