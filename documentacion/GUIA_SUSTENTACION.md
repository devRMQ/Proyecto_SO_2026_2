# Guía de sustentación oral

**Duración sugerida:** 10–12 minutos + preguntas.

## 0. Preparación (antes de entrar)

```bash
make -C so-simulator/backend
python3 documentacion/pruebas/test_kernel.py
python3 documentacion/pruebas/test_gui_integracion.py
python3 so-simulator/frontend/main.py
```

- Dejar abierta la pestaña **SO integrado** con `documentacion/ejemplos/demo_os_completo.json` cargado.
- Tener a mano `documentacion/ejemplos/demo_os.json` (sin E/S/seguridad/distribuidos) como contraste.
- Verificar que la simulación se reproduce y que el resumen muestra E/S, ACL y distribuido.
- Tener una copia de los reportes `.md` exportados por si falla la red o la proyección.

## 1. Guion sugerido

### Minuto 0–1 · Problema y arquitectura

- «SO-Sim simula los seis módulos del curso y los integra en un solo SO.»
- Mostrar el diagrama de `ARQUITECTURA.md`: GUI → JSON → núcleo C++ → JSON → GUI.
- Destacar: la GUI no calcula; el núcleo es verificable por CLI y tiene 20 pruebas de caja negra.

### Minuto 1–4 · SO integrado (demo principal)

1. Cargar `demo_os_completo.json` y pulsar **▶ Simular**.
2. Mientras corre, señalar:
   - CPU y cola de listos;
   - fallos de página y bloqueo (`BLOCKED_PF`);
   - semáforos `mutex/empty/full` y buffer;
   - cola de **bloqueados por E/S**;
   - estado `SEC_DENIED` del proceso `Intruso`;
   - relojes de Lamport del clúster.
3. Al terminar, leer el resumen: 20 ticks, CPU 100 %, 6 fallos, 12 cambios de contexto, 1 E/S, 3 ACL permitidos / 1 denegado, 2 mensajes.
4. Abrir el **registro del kernel** y mostrar una línea de ACL y una de RPC.

**Idea fuerza:** un mismo proceso sufre planificación, memoria, sincronización, E/S, seguridad y distribuidos en la misma línea de tiempo.

### Minuto 4–6 · Módulo 1

- **Lab 1A:** ejecutar FCFS y luego SJF con los mismos procesos. Comparar espera media (17 vs 3) y el Gantt.
- **Lab 1B:** pulsar la demostración. Mostrar `parent_pid ≠ child_pid`, `exit_code=0`, salida del hijo y `observado == hilos × iteraciones`.
- Aclarar: «fork/exec es real en POSIX; en Windows usamos un proceso hijo con `_popen` y lo indicamos».

### Minuto 6–8 · Módulos 2 y 3

- **Lab 2:** ejecutar 2 productores / 2 consumidores en modo realtime → invariantes OK.
- Ejecutar el caso desbalanceado (2 productores × 5 y 1 consumidor × 5) → termina y reporta `balanced_workload=false`. Explicar el bug corregido: antes los hilos esperaban para siempre.
- **Lab 3:** mostrar FIFO/LRU/Óptimo = 15/12/9 y el mapa de memoria paginada. En contigua, mostrar fragmentación externa y un proceso en espera/rechazado.

### Minuto 8–11 · Módulos 4, 5 y 6

- **Análisis 4–6:** ejecutar y mostrar el gráfico de E/S (polling 48, interrupt 17, DMA 6 ticks de CPU) y el de seguridad.
- **Lab 5:** mostrar el resultado del archivo: escrito, leído, descifrado, integridad y eliminado. Aclarar que `aes-demo` es didáctico, no AES real.
- **Lab 6:** mostrar líder Bully, nodos caídos, paquetes entregados/descartados y relojes de Lamport.

### Minuto 11–12 · Conclusiones y limitaciones

- Los seis módulos están implementados, integrados y probados.
- Limitaciones: una CPU (hilos no planificados por separado), criptografía didáctica, Óptimo aproximado en el integrado, CMake no probado.
- Cierre: «El valor del proyecto es que permite **observar** interacciones que en un SO real son invisibles».

## 2. Preguntas frecuentes y respuestas breves

| Pregunta | Respuesta |
|---|---|
| ¿Por qué C++ y no C? | C++17 permite `std::thread`, RAII y contenedores manteniendo control de bajo nivel; es compatible con C. La GUI va en Python para acelerar el desarrollo. |
| ¿Por qué JSON? | Contrato legible y estable que desacopla núcleo y GUI; permite probar por CLI y versionar escenarios. |
| ¿Cómo detectan el interbloqueo? | En el SO integrado: nadie corre, nadie está listo, no hay llegadas ni timers y hay procesos bloqueados. En el modo discreto se marca `no_deadlock=false`. |
| ¿Qué pasa si el realtime está desbalanceado? | Los hilos sin contraparte se abortan de forma controlada; se reporta `balanced_workload=false` y el proceso termina. |
| ¿Por qué `aes-demo` no es AES? | Es una demo de rondas XOR para explicar el flujo; se etiqueta así para no afirmar algo falso. El trabajo futuro es integrar OpenSSL/GPG. |
| ¿Cómo se integra la ACL? | Antes de admitir un proceso se comprueba `owner` + `resource` + `access_op` contra las reglas; si falla, el proceso termina como `SEC_DENIED`. |
| ¿Cómo se integra la E/S? | Cada `io_every` ticks de CPU el proceso pasa a `BLOCKED_IO` durante `io_duration`; el modo acumula IRQ y overhead. |
| ¿Cómo se integra el RPC? | Al terminar un proceso con `remote_node >= 0` se envía un mensaje, avanza el reloj de Lamport y se contabiliza. |
| ¿Los resultados son reproducibles? | Sí: las referencias de memoria se generan de forma determinista y los escenarios son JSON. |
| ¿Qué falta? | Planificación de hilos/SMP, criptografía real y diapositivas fuera del repositorio. |

## 3. Plan B

Si la GUI falla:

```bash
./so-simulator/backend/build/sosim -i documentacion/ejemplos/demo_os_completo.json -o /tmp/out.json
python3 -m json.tool /tmp/out.json | head -60
python3 documentacion/pruebas/test_kernel.py
```

Mostrar el JSON y explicar las mismas métricas desde la terminal. Tener capturas de la GUI como respaldo.

## 4. Lista de verificación

- [ ] Binario compilado y pruebas en verde.
- [ ] `demo_os_completo.json` carga y simula.
- [ ] Se ven las 10 pestañas.
- [ ] El resumen menciona E/S, ACL y distribuido.
- [ ] Se explicó el bug realtime y su corrección.
- [ ] Se aclaró que `aes-demo` es didáctico.
- [ ] Se mencionaron las limitaciones sin que las pregunte el jurado.
- [ ] Roles y nombres del equipo están en `FICHA_TECNICA.md`.
