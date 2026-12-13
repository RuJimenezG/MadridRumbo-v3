# Plan técnico — Spec 021

> Basado en `spec.md` (estado: Aprobada). No añade comportamiento que no esté en la spec.

## Archivos afectados

| Archivo | Crear / Modificar | Qué cambia | RF |
|---|---|---|---|
| `config.py` | Modificar | Añadir el máximo configurable de viñetas del resumen de contexto, con valor predeterminado de cinco. | RF-6 |
| `src/estado.py` | Modificar | Añadir el resumen de contexto, el resumen candidato pendiente de cierre, los límites de inicio de colecciones por turno y las respuestas finales necesarias para una petición explícita de repetición. | RF-6, RF-7, RF-9, RF-10 |
| `src/graph.py` | Modificar | Registrar los límites de notas, resultados y trazas al iniciar cada turno; conservarlos durante HITL; confirmar el resumen candidato y archivar la respuesta al cerrar el turno. Al derivar propuestas de ruta, usar solo resultados y trazas del turno actual para evitar recrear aprobaciones desde registros históricos. Mantener intactas las ramas de resumen terminal por límite. | RF-7, RF-9, RF-10, RF-12 |
| `src/sintetizador.py` | Modificar | Filtrar las tres colecciones a los elementos añadidos desde el inicio del turno; incluir pregunta y resumen previo como contexto auxiliar; limitar el respaldo a información del turno actual; permitir la recuperación de una respuesta completa solicitada. | RF-1 a RF-5, RF-8, RF-9, RF-11 |
| `src/modelos.py` | Modificar | Instruir al modelo para responder la pregunta actual, consultar el resumen solo si hace falta y producir la respuesta y el resumen actualizado en una salida estructurada. | RF-4 a RF-8 |
| `tests/test_config_grafo.py`, `tests/test_estado_grafo.py` | Modificar | Verificar el valor predeterminado configurable y los nuevos campos internos del estado. | RF-6, RF-7, RF-9 |
| `tests/dobles_grafo.py`, `tests/test_modelos_grafo.py` | Modificar | Adaptar los dobles a la respuesta estructurada e inspeccionar la instrucción y los datos que recibe el sintetizador, sin crear un cliente real. | RNF de coste, RF-4 a RF-9 |
| `tests/test_sintetizador.py`, `tests/test_sintetizador_contexto.py`, `tests/test_sintetizador_turnos.py` | Modificar | Cubrir filtrado de notas, resultados y trazas, foco en la pregunta actual, uso selectivo del resumen, repetición completa solicitada y respaldo con evidencia actual. | RF-1 a RF-5, RF-8, RF-9, RF-11 |
| `tests/test_grafo_persistencia.py` | Modificar | Verificar que el resumen y las respuestas recuperables quedan aislados por `thread_id`, y que filtrar la síntesis no borra el estado histórico. | RF-6, RF-9, RF-10 |
| `tests/test_grafo_hitl.py` | Modificar | Verificar que el resumen no se confirma mientras haya un plan pendiente y se actualiza al cierre definitivo tras la decisión. | RF-7 |
| `tests/test_grafo_limites.py` | Modificar | Verificar que los cierres por límite conservan el resumen terminal de turnos anteriores. | RF-12 |

## Contrato

El contrato público de `procesar_turno`, `aprobar_plan`, `/ask` y `/approve` no cambia. Las respuestas continúan exponiendo las seis claves y los tipos establecidos por la Spec 005; el resumen de contexto y el archivo de respuestas anteriores son internos al estado del grafo.

El contexto que recibe el modelo de síntesis contendrá la pregunta actual, las notas, resultados y trazas del turno actual, y el resumen previo cuando exista. Si la persona solicita repetir una respuesta anterior completa, se recuperará solo esa respuesta concreta. La salida interna del modelo incluirá la respuesta pública y un candidato de resumen; el grafo confirmará el candidato solo al cerrar el turno.

Ejemplo de entrada interna:

```json
{
  "pregunta_actual": "¿Y cuánto tarda ese trayecto?",
  "resumen_contexto": ["Trayecto consultado: Atocha → Sol"],
  "notas": ["[rutas] Duración estimada: 12 min."],
  "resultados": [{"especialista": "rutas", "turno": 2}],
  "traza": [{"tool": "planificar_ruta", "status": "ok"}],
  "respuesta_anterior_solicitada": null
}
```

Ejemplo de salida interna y pública:

```json
{
  "respuesta": "El trayecto tarda unos 12 minutos.",
  "resumen_contexto": ["Trayecto consultado: Atocha → Sol"]
}
```

La salida pública conserva su forma actual:

```json
{
  "respuesta": "El trayecto tarda unos 12 minutos.",
  "plan": [],
  "log": [],
  "traza": [],
  "hitl_pendiente": false,
  "done": true
}
```

## Lógica clave

```text
al iniciar un mensaje válido:
    registrar índices iniciales de notas, resultados y trazas
    añadir la pregunta al historial del hilo

al sintetizar:
    seleccionar únicamente las entradas desde los índices del turno actual
    preparar pregunta actual + evidencia actual + resumen anterior
    si se solicita repetir una respuesta completa:
        recuperar la respuesta concreta y usar solo ese contenido previo
    si no:
        generar respuesta y candidato de resumen en una sola llamada
    si el modelo falla:
        responder con respaldo determinista basado en evidencia del turno actual

al derivar una propuesta de ruta o aprobación pendiente:
    usar solo resultados y trazas de ruta del turno actual
    conservar los registros históricos sin recrear propuestas ni reabrir aprobaciones cerradas

al cerrar el turno:
    limitar el candidato al máximo configurado
    guardar el nuevo resumen y la respuesta final en el estado del hilo
si el turno sigue pendiente de HITL:
    conservar el candidato sin confirmarlo
si se activa el límite de turnos o herramientas:
    usar el flujo de resumen terminal existente, que puede incluir turnos anteriores
```

Los índices de inicio se establecen al entrar un nuevo mensaje y sobreviven a la pausa y reanudación HITL del mismo turno. No se añaden campos a las entradas públicas de `traza`; el filtro de RF-1 a RF-3 afecta solo al contexto de síntesis y no elimina las colecciones persistidas. Por separado, la derivación de propuestas de ruta usa únicamente resultados y trazas del turno actual. La respuesta completa anterior solo se incorpora cuando se solicita expresamente.

## Decisiones técnicas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Guardar límites de inicio por turno y filtrar por posición las listas acumuladas. | Añadir metadatos de turno a las notas y alterar el esquema público de trazas. | Permite filtrar las tres colecciones sin modificar la forma pública de cada traza ni cambiar las notas consumidas por los especialistas. |
| Generar respuesta y candidato de resumen en una misma salida estructurada del sintetizador. | Ejecutar una segunda llamada al modelo solo para resumir el contexto. | Evita una llamada adicional y mantiene pregunta, evidencia actual y actualización del contexto en el mismo paso. |
| Confirmar el resumen candidato en el nodo de cierre del turno, no al producir la primera respuesta pendiente de aprobación. | Actualizar el resumen antes de completar el flujo HITL. | El resumen recoge el resultado final de aprobación o rechazo y no trata una propuesta pendiente como resultado cerrado. |
| Mantener el resumen y las respuestas anteriores en el checkpoint por `thread_id`; recuperar una sola respuesta completa cuando se solicite. | Enviar todo el historial conversacional al sintetizador o cambiar la persistencia PostgreSQL de la API. | Conserva el aislamiento por conversación, evita introducir cambios en el contrato de historial y limita la información previa enviada al modelo. |
| Mantener independientes los cierres terminales por límite. | Aplicarles el filtro de síntesis ordinaria del turno. | La Spec 005 exige resumir lo obtenido al alcanzar límites y la Spec 021 establece explícitamente esa excepción. |
| Usar la configuración existente y los dobles inyectables, sin dependencias nuevas. | Añadir una librería de memoria o de resumen. | Cumple la Constitución, centraliza el límite y permite validar sin APIs. |

## Estrategia de tests

Todas las pruebas usan modelos, ejecutores y checkpointers falsos; no llaman a Gemini, APIs externas, embeddings ni ChromaDB real.

| Área | Comprobaciones |
|---|---|
| Filtrado por turno | Con dos turnos en un hilo, el sintetizador recibe solo notas, resultados y trazas del actual; la síntesis de respaldo tampoco incorpora elementos anteriores. El estado persistido conserva las colecciones completas. |
| Pregunta y contexto previo | El modelo recibe la pregunta actual y el resumen como contexto auxiliar. Los casos autónomos ignoran datos anteriores; los seguimientos usan hechos previos pertinentes sin volver a presentar respuestas ajenas a la pregunta. |
| Resumen | Se comprueba el valor predeterminado de cinco viñetas, un límite alternativo mediante configuración, la incorporación de datos útiles y la sustitución de valores corregidos al cerrar el turno. |
| HITL | Antes de resolver el plan, el resumen persistido no cambia. Después del cierre por aprobación o rechazo, se confirma el candidato final; una decisión que deje otro plan pendiente no cierra ni actualiza el resumen. Los resultados históricos de ruta permanecen conservados y no recrean una aprobación en turnos posteriores. |
| Respuesta anterior completa | Una petición explícita produce exactamente la respuesta anterior solicitada y no pasa el resto de las respuestas al contexto del modelo. |
| Contexto ausente o insuficiente | El sintetizador utiliza pregunta y evidencia del turno actual, comunica la limitación y no inventa el antecedente. |
| Límites | Los cierres por máximo de turnos y máximo de herramientas conservan su aviso y el resumen terminal que puede incluir información de turnos anteriores. |
| Aislamiento | Dos `thread_id` mantienen resúmenes y respuestas anteriores independientes; un hilo nuevo empieza sin ellos. |

No se requiere validación manual ni cambia el contrato HTTP o CLI. La persistencia del historial PostgreSQL se mantiene cubierta por sus pruebas actuales y no se usa como memoria del agente.

## Riesgos

- Un modelo puede devolver una salida estructurada incompleta o inválida; debe activarse el respaldo determinista con evidencia del turno actual y evitar reutilizar datos antiguos como respuesta.
- Un error al resumir puede dejar el contexto anterior sin actualizar. El respaldo debe mantener el turno respondible y no confirmar un resumen candidato inválido.
- El checkpoint actual es `InMemorySaver`: el resumen y el archivo de respuestas completas no se restauran tras reiniciar el proceso. La restauración del resumen queda fuera de alcance; si se exige repetir respuestas anteriores tras un reinicio, hará falta revisar el alcance de RF-9 y la separación definida en la Spec 016.
- El archivo de respuestas completas crece con los turnos; el límite existente de turnos de conversación acota su tamaño en la configuración actual.

## Trazabilidad

| RF | Parte del plan | Test |
|---|---|---|
| RF-1 | Límites de inicio y selección de notas actuales en `src/sintetizador.py` | `tests/test_sintetizador_turnos.py::test_el_sintetizador_solo_recibe_notas_del_turno_actual` |
| RF-2 | Selección de resultados actuales | `tests/test_sintetizador_turnos.py::test_el_llm_solo_ve_los_resultados_del_turno_actual` |
| RF-3 | Selección de trazas actuales sin cambiar la proyección pública | `tests/test_sintetizador_turnos.py::test_el_sintetizador_solo_recibe_trazas_del_turno_actual` |
| RF-4 | Instrucción del modelo centrada en `pregunta_actual` | `tests/test_modelos_grafo.py::test_prompt_sintetizador_prioriza_la_pregunta_actual` |
| RF-5 | Uso pertinente de hechos del resumen previo | `tests/test_sintetizador_turnos.py::test_seguimiento_usa_solo_el_contexto_previo_necesario` |
| RF-6 | Límite centralizado y estado por conversación | `tests/test_config_grafo.py::test_limite_resumen_contexto` y `tests/test_grafo_persistencia.py::test_resumen_contexto_aislado_por_thread_id` |
| RF-7 | Candidato de resumen confirmado al cerrar turno | `tests/test_grafo_hitl.py::test_resumen_se_actualiza_al_cerrar_decision_hitl` |
| RF-8 | Pregunta y resumen en el contexto con instrucción de uso condicional | `tests/test_modelos_grafo.py::test_prompt_sintetizador_usa_resumen_solo_si_es_necesario` |
| RF-9 | Recuperación de una respuesta anterior concreta | `tests/test_sintetizador_turnos.py::test_repite_respuesta_completa_solicitada` |
| RF-10 | Conservación de colecciones históricas y selección de resultados de ruta del turno actual para derivar propuestas | `tests/test_grafo_persistencia.py::test_filtrar_sintesis_no_elimina_notas_resultados_ni_trazas`; `tests/test_grafo_hitl.py::test_plan_aprobado_no_vuelve_a_pedirse_en_un_turno_siguiente` |
| RF-11 | Respaldo con evidencia del turno actual y limitación explícita | `tests/test_sintetizador_turnos.py::test_resumen_insuficiente_usa_solo_evidencia_actual` |
| RF-12 | Excepción en cierres terminales | `tests/test_grafo_limites.py::test_limites_conservan_resumen_terminal_de_turnos_anteriores` |

La siguiente fase será descomponer este plan en tareas, una por una, solo tras tu aprobación.
