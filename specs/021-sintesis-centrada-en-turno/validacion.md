# Validacion -- Spec 021

> Fecha: 2026-12-13 | `python -m pytest`: 1526 passed / 0 failed / 39 skipped
>
> Suite especifica de Spec 021: `python -m pytest tests/test_config_grafo.py tests/test_estado_grafo.py tests/test_sintetizador_turnos.py tests/test_sintetizador_contexto.py tests/test_sintetizador_bloques.py tests/test_modelos_grafo.py tests/test_sintetizador.py tests/test_grafo_persistencia.py tests/test_grafo_hitl.py tests/test_grafo_limites.py tests/test_integracion_spec021.py tests/test_front_streamlit_api.py -q` -- pasa.

| RF | Como se comprueba | Test o comprobacion manual | Resultado |
|---|---|---|---|
| RF-1 | Automatico: notas de sintesis limitadas al turno actual. | `tests/test_integracion_spec021.py::test_dos_turnos_filtran_evidencia_actual_actualizan_resumen_y_aislan_hilos` | Sí |
| RF-2 | Automatico: resultados de sintesis limitados al turno actual. | `tests/test_integracion_spec021.py::test_dos_turnos_filtran_evidencia_actual_actualizan_resumen_y_aislan_hilos` | Sí |
| RF-3 | Automatico: trazas de sintesis limitadas al turno actual. | `tests/test_integracion_spec021.py::test_dos_turnos_filtran_evidencia_actual_actualizan_resumen_y_aislan_hilos` | Sí |
| RF-4 | Automatico: el prompt prioriza la pregunta actual; la prueba integrada comprueba la respuesta al seguimiento y el respaldo de ambigüedad evita el JSON de la tool. | `tests/test_modelos_grafo.py::test_prompt_sintetizador_prioriza_la_pregunta_actual`; `tests/test_integracion_spec021.py::test_dos_turnos_filtran_evidencia_actual_actualizan_resumen_y_aislan_hilos`; `tests/test_sintetizador_bloques.py::test_respaldo_ambiguo_no_duplica_notas_ni_expone_json_crudo` | Sí |
| RF-5 | Automatico: el seguimiento usa el origen guardado y la peticion explicita recupera una respuesta completa. | `tests/test_integracion_spec021.py::test_dos_turnos_filtran_evidencia_actual_actualizan_resumen_y_aislan_hilos`; `tests/test_sintetizador_turnos.py::test_repite_respuesta_completa_solicitada` | Sí |
| RF-6 | Automatico: se verifica el maximo configurable y el recorte del candidato. | `tests/test_config_grafo.py::test_maximo_de_vinetas_del_resumen_de_contexto`; `tests/test_sintetizador_contexto.py::test_nodo_limita_el_resumen_candidato_segun_configuracion` | Sí |
| RF-7 | Automatico: se reemplaza el destino corregido, el candidato se confirma al cierre y un plan aprobado no reaparece en el turno siguiente. | `tests/test_sintetizador_contexto.py::test_resumen_candidato_sustituye_el_dato_anterior_corregido`; `tests/test_grafo_hitl.py::test_resumen_candidato_se_confirma_al_cerrar_tras_aprobacion`; `tests/test_grafo_hitl.py::test_resumen_candidato_se_confirma_al_cerrar_tras_rechazo`; `tests/test_grafo_hitl.py::test_plan_aprobado_no_vuelve_a_pedirse_en_un_turno_siguiente` | Sí |
| RF-8 | Automatico: pregunta actual y resumen auxiliar; el prompt limita el uso del resumen. | `tests/test_modelos_grafo.py::test_prompt_sintetizador_usa_resumen_solo_si_es_necesario` | Sí |
| RF-9 | Automatico: se reproduce la respuesta completa solicitada y se aisla por hilo. | `tests/test_sintetizador_turnos.py::test_repite_respuesta_completa_solicitada`; `tests/test_grafo_persistencia.py::test_respuestas_completas_se_aislan_por_thread_id` | Sí |
| RF-10 | Automatico: la sintesis filtra, el estado conserva evidencia previa y la normalizacion no reutiliza rutas antiguas para crear planes nuevos. | `tests/test_integracion_spec021.py::test_dos_turnos_filtran_evidencia_actual_actualizan_resumen_y_aislan_hilos`; `tests/test_grafo_hitl.py::test_plan_aprobado_no_vuelve_a_pedirse_en_un_turno_siguiente` | Sí |
| RF-11 | Automatico: resumen ausente o insuficiente; respuesta acotada a evidencia actual y limitacion explicita. | `tests/test_sintetizador_turnos.py::test_resumen_insuficiente_usa_solo_evidencia_actual` (dos casos parametrizados) | Sí |
| RF-12 | Automatico: los cierres por limite mantienen el resumen terminal historico. | `tests/test_grafo_limites.py::test_limites_conservan_resumen_terminal_de_turnos_anteriores` (turnos y tools) | Sí |

## Criterios de finalizacion

- [x] Hay pruebas sin servicios externos para filtrado y conservacion del estado historico.
- [x] Hay pruebas para seguimientos con datos previos, resumen insuficiente y repeticion completa.
- [x] Hay pruebas para el maximo configurable de viñetas y el reemplazo de datos corregidos al cerrar.
- [x] Hay pruebas para la excepcion de resumen ante el limite de turnos y herramientas.
- [x] Todos los RF tienen comprobacion y la suite de regresion termina en verde: 1526 pasadas, 0 fallidas y 39 omitidas.

## Fuera de spec

Se actualizaron `README.md` para documentar CORS en el servicio de la API en Render (Spec 018) y `.dockerignore` para excluir el directorio `chroma` (Spec 020), corrigiendo dos fallos de la suite global. Estos ajustes no cambian el comportamiento de Spec 021.

## Veredicto

**Sí** -- los RF-1 a RF-12 tienen comprobaciones satisfactorias y la suite global termina en 1526 pasadas, 0 fallidas y 39 omitidas.
