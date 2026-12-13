# Tareas — Spec 021: Síntesis centrada en el turno actual y contexto selectivo

> Una tarea cada vez: `/sdd-implementar Tn`. Tests primero. Marca `[x]` solo al terminar la tarea y deja `python -m pytest` en verde.

- [x] T1. Probar primero el límite configurable del resumen y los nuevos campos internos de contexto, candidato de resumen, límites por turno y respuestas recuperables; después añadirlos a `config.py` y `src/estado.py`. (RF-6, RF-7, RF-9)
      Hecho cuando: `python -m pytest tests/test_config_grafo.py tests/test_estado_grafo.py -q` pasa.

- [x] T2. Probar primero que cada mensaje nuevo registra el inicio de notas, resultados y trazas, y que esos índices se conservan al reanudar HITL; después actualizar la entrada del grafo. (RF-1 a RF-3, RF-7, RF-10)
      Hecho cuando: `python -m pytest tests/test_grafo_persistencia.py tests/test_grafo_hitl.py -q` pasa.

- [x] T3. Probar primero que, con dos turnos en un hilo, la síntesis y su respaldo reciben solo notas, resultados y trazas del turno actual; después aplicar el filtro sin borrar las colecciones históricas. (RF-1 a RF-3, RF-10)
      Hecho cuando: `python -m pytest tests/test_sintetizador_turnos.py -q` pasa.

- [x] T4. Probar primero que el modelo recibe la pregunta actual y el resumen como contexto auxiliar, junto con la instrucción de usarlo solo cuando sea necesario; después actualizar el contexto y el prompt del Sintetizador. (RF-4, RF-5, RF-8)
      Hecho cuando: `python -m pytest tests/test_modelos_grafo.py tests/test_sintetizador.py -q` pasa.

- [x] T5. Probar primero la salida estructurada de respuesta y candidato de resumen, el límite configurable de viñetas y el reemplazo de datos corregidos; después adaptar `ModeloSintetizador`, `nodo_sintetizador` y los dobles de prueba. (RF-6, RF-7)
      Hecho cuando: `python -m pytest tests/test_sintetizador_contexto.py tests/test_modelos_grafo.py tests/test_config_grafo.py -q` pasa.

- [x] T6. Probar primero que el resumen candidato no se confirma mientras un plan siga pendiente y sí se actualiza cuando el turno cierra tras aprobación o rechazo; después conectar la confirmación al cierre del grafo. (RF-7)
      Hecho cuando: `python -m pytest tests/test_grafo_hitl.py -q` pasa.

- [x] T7. Probar primero que una solicitud explícita reproduce íntegramente la respuesta anterior concreta sin enviar el resto del historial; después archivar respuestas cerradas y resolver la petición desde el contexto del hilo. (RF-5, RF-9)
      Hecho cuando: `python -m pytest tests/test_sintetizador_turnos.py::test_repite_respuesta_completa_solicitada tests/test_grafo_persistencia.py::test_respuestas_completas_se_aislan_por_thread_id -q` pasa.

- [x] T8. Probar primero que un resumen ausente o insuficiente limita la respuesta a la evidencia actual y que los cierres por límite conservan su resumen terminal; después completar esos respaldos y mantener separada la rama terminal. (RF-11, RF-12)
      Hecho cuando: `python -m pytest tests/test_sintetizador_turnos.py tests/test_grafo_limites.py -q` pasa.

- [x] T9. Crear primero una prueba integrada de dos turnos que compruebe el filtrado de datos anteriores, el uso de hechos previos pertinentes, la actualización tras una corrección y el aislamiento entre hilos; después resolver cualquier incompatibilidad de integración de la Spec 021. (RF-1 a RF-10)
      Hecho cuando: `python -m pytest tests/test_integracion_spec021.py -q` pasa con dobles y sin servicios externos.

- [x] T10. Validación final RF por RF (`/sdd-validar`). (RF-1 a RF-12)
      Hecho cuando: `validacion.md` contiene evidencia y veredicto «Sí» para cada RF, y `python -m pytest` termina en verde.

- [x] T11. Corregir los defectos hallados en la prueba desplegada: presentar la ambigüedad sin volcar JSON cuando falla la síntesis y evitar recrear planes aprobados desde resultados históricos; comprobar que el panel HITL sigue cerrado tras el siguiente turno. (RF-4, RF-7, RF-10; Spec 005)
      Hecho cuando: pasan `tests/test_sintetizador_bloques.py::test_respaldo_ambiguo_no_duplica_notas_ni_expone_json_crudo`, `tests/test_grafo_hitl.py::test_plan_aprobado_no_vuelve_a_pedirse_en_un_turno_siguiente` y `tests/test_front_streamlit_api.py::test_plan_aprobado_no_reaparece_en_panel_tras_una_pregunta_siguiente`.
