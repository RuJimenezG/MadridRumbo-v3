"""Spec 010 (corrección): el sintetizador solo fuerza los `bloques` y avisos de los resultados del turno actual.

`resultados` acumula todos los turnos de la conversación; cada entrada lleva `turno` (nº de mensajes de la persona
en `historial` cuando se produjo). Sin red ni LLM: modelo falso y grafo con dobles.
"""
from copy import deepcopy
import json

import pytest

from src.graph import configuracion_hilo, crear_grafo, invocar_grafo
from src.sintetizador import nodo_sintetizador
from tests.dobles_grafo import EjecutorFalso, LLMFalso
from tests.test_sintetizador_avisos import AVISO, BICI_OK, modelo_que_omite, resultado_ruta
from tests.test_sintetizador_bloques import MOTIVO, OPCIONES, PARRAFO_BICI, TEXTO_MODELO


def usuario(n):
    return [{"role": "user", "content": f"mensaje {i}"} for i in range(1, n + 1)]


def sintetizar(historial, *resultados):
    estado = {"notas": [], "traza": [], "historial": historial, "resultados": list(resultados)}
    return nodo_sintetizador(estado, modelo_que_omite)["respuesta"]


def de_turno(turno, **campos):
    return {**resultado_ruta(**campos), "turno": turno}


def test_ambigua_resuelta_en_el_turno_anterior_no_reaparece():
    respuesta = sintetizar(usuario(2), de_turno(1, estado="ambigua", bloques=[OPCIONES]), de_turno(2, bloques=[MOTIVO]))
    assert respuesta == f"{TEXTO_MODELO}\n\n{MOTIVO}" and OPCIONES not in respuesta


def test_dos_resultados_del_mismo_turno_se_incluyen_los_dos():
    respuesta = sintetizar(usuario(2), de_turno(1, bloques=[OPCIONES]),
                           de_turno(2, bloques=[MOTIVO]), de_turno(2, bloques=[PARRAFO_BICI], bici=BICI_OK))
    assert respuesta == f"{TEXTO_MODELO}\n\n{MOTIVO}\n\n{PARRAFO_BICI}"


def test_resultado_antiguo_con_bici_no_se_repite():
    antiguo = de_turno(1, bici=BICI_OK, bloques=[PARRAFO_BICI])
    respuesta = sintetizar(usuario(2), antiguo, de_turno(2, bloques=[MOTIVO]))
    assert respuesta == f"{TEXTO_MODELO}\n\n{MOTIVO}" and AVISO not in respuesta     # ni el bloque ni el aviso de Google


def test_el_turno_actual_se_cuenta_por_mensajes_de_la_persona():
    # Las respuestas del asistente en `historial` (si las hubiera) no cuentan como turno.
    historial = usuario(1) + [{"role": "assistant", "content": "hola"}] + usuario(1)
    assert sintetizar(historial, de_turno(1, bloques=[OPCIONES]), de_turno(2, bloques=[MOTIVO])).endswith(f"\n\n{MOTIVO}")


def test_sin_marca_de_turno_se_incluye_como_hasta_ahora():
    # Resultados sin `turno` (conversaciones guardadas antes de este cambio, dobles de otros tests) no se filtran.
    assert sintetizar(usuario(2), resultado_ruta(bloques=[MOTIVO])).endswith(f"\n\n{MOTIVO}")


def test_sin_historial_no_se_filtra_nada():
    estado = {"notas": [], "traza": [], "resultados": [de_turno(1, bloques=[OPCIONES])]}
    assert nodo_sintetizador(estado, modelo_que_omite)["respuesta"].endswith(f"\n\n{OPCIONES}")


def test_repite_respuesta_completa_solicitada():
    respuesta_anterior = "Ruta completa: Atocha → Sol. Duración: 12 minutos. Transbordos: ninguno."
    llamadas = []
    estado = {
        "mensaje": "Repite íntegramente la respuesta completa del turno 1.",
        "respuestas_anteriores": [
            {"turno": 1, "pregunta": "De Atocha a Sol.", "respuesta": respuesta_anterior},
            {"turno": 2, "pregunta": "¿Qué línea tomo?", "respuesta": "Respuesta de otro turno."},
        ],
        "notas": ["Evidencia que no debe modificar la respuesta anterior."],
        "resultados": [],
        "traza": [],
    }

    salida = nodo_sintetizador(estado, lambda contexto: llamadas.append(contexto) or "nueva respuesta")

    assert salida == {"respuesta": respuesta_anterior}
    assert llamadas == []


def test_no_recupera_respuesta_completa_si_la_peticion_la_esta_negando():
    llamadas = []
    estado = {
        "mensaje": "No hace falta repetir la respuesta completa; contesta solo a esta pregunta.",
        "respuestas_anteriores": [
            {"turno": 1, "pregunta": "Consulta anterior.", "respuesta": "Respuesta archivada."}
        ],
        "notas": [],
        "resultados": [],
        "traza": [],
    }

    salida = nodo_sintetizador(
        estado,
        lambda contexto: llamadas.append(contexto) or "Respuesta de la pregunta actual.",
    )

    assert salida["respuesta"] == "Respuesta de la pregunta actual."
    assert len(llamadas) == 1


def _grafo_con_evidencia_por_turno(modelo_sintetizador):
    """Produce notas, resultados y trazas distinguibles en cada turno del hilo."""
    def especialista(estado):
        marca = "ANTIGUO" if estado["mensaje"] == "Primera consulta." else "ACTUAL"
        return {
            "notas": [f"NOTA-{marca}"],
            "resultados": [{
                "especialista": "rag",
                "tool": "rag_ask",
                "status": "error",
                "resultado": f"RESULTADO-{marca}",
            }],
            "traza": [{
                "tool": "rag_ask",
                "args": {"pregunta": marca},
                "status": "error",
                "preview": f"TRAZA-{marca}",
            }],
        }

    return crear_grafo(
        modelo_supervisor=lambda mensajes: {"roles": ["rag"]},
        especialistas={"rag": especialista},
        modelo_sintetizador=modelo_sintetizador,
    )


def test_dos_turnos_envian_al_sintetizador_solo_evidencia_actual_y_conservan_historial():
    llamadas = []

    def sintetizador(contexto):
        llamadas.append(deepcopy(dict(contexto)))
        return "Respuesta sintetizada."

    grafo = _grafo_con_evidencia_por_turno(sintetizador)
    invocar_grafo(grafo, {"mensaje": "Primera consulta."}, "sintesis-turno-actual")
    invocar_grafo(grafo, {"mensaje": "Seguimiento."}, "sintesis-turno-actual")

    contexto_actual = llamadas[1]
    assert contexto_actual["notas"] == ["NOTA-ACTUAL"]
    assert [resultado["resultado"] for resultado in contexto_actual["resultados"]] == ["RESULTADO-ACTUAL"]
    assert [entrada["preview"] for entrada in contexto_actual["traza"]] == ["TRAZA-ACTUAL"]

    persistido = grafo.get_state(configuracion_hilo("sintesis-turno-actual")).values
    assert persistido["notas"] == ["NOTA-ANTIGUO", "NOTA-ACTUAL"]
    assert [resultado["resultado"] for resultado in persistido["resultados"]] == ["RESULTADO-ANTIGUO", "RESULTADO-ACTUAL"]
    assert [entrada["preview"] for entrada in persistido["traza"]] == ["TRAZA-ANTIGUO", "TRAZA-ACTUAL"]


def test_dos_turnos_el_respaldo_determinista_usa_solo_evidencia_actual():
    llamadas = []

    def sintetizador(contexto):
        llamadas.append(deepcopy(dict(contexto)))
        if len(llamadas) == 2:
            raise RuntimeError("fallo controlado del modelo")
        return "Primera respuesta."

    grafo = _grafo_con_evidencia_por_turno(sintetizador)
    invocar_grafo(grafo, {"mensaje": "Primera consulta."}, "respaldo-turno-actual")
    segunda = invocar_grafo(grafo, {"mensaje": "Seguimiento."}, "respaldo-turno-actual")

    assert llamadas[1]["notas"] == ["NOTA-ACTUAL"]
    assert [resultado["resultado"] for resultado in llamadas[1]["resultados"]] == ["RESULTADO-ACTUAL"]
    assert [entrada["preview"] for entrada in llamadas[1]["traza"]] == ["TRAZA-ACTUAL"]
    assert "NOTA-ACTUAL" in segunda["respuesta"]
    assert "RESULTADO-ACTUAL" in segunda["respuesta"]
    assert "TRAZA-ACTUAL" in segunda["respuesta"]
    assert "ANTIGUO" not in segunda["respuesta"]


@pytest.mark.parametrize("resumen", [[], ["Destino: Sol."]], ids=["ausente", "insuficiente"])
def test_resumen_insuficiente_usa_solo_evidencia_actual(resumen):
    from src.modelos import crear_modelo_sintetizador

    prompts = []
    estado = {
        "mensaje": "Y el horario?",
        "historial": usuario(2),
        "indices_inicio_turno": {"notas": 1, "resultados": 1, "traza": 1},
        "resumen_contexto": resumen,
        "notas": ["NOTA-ANTERIOR: el horario era 18:00.", "NOTA-ACTUAL: no se obtuvo el horario."],
        "resultados": [
            {"turno": 1, "resultado": "RESULTADO-ANTERIOR: horario 18:00."},
            {"turno": 2, "resultado": "RESULTADO-ACTUAL: horario no disponible."},
        ],
        "traza": [
            {"status": "ok", "preview": "TRAZA-ANTERIOR: horario 18:00."},
            {"status": "error", "preview": "TRAZA-ACTUAL: horario no disponible."},
        ],
    }
    sintetizador = crear_modelo_sintetizador(
        generar=lambda prompt: prompts.append(prompt)
        or json.dumps({
            "respuesta": "No se obtuvo el horario con la informacion del turno actual y el resumen no contiene ese dato.",
            "resumen_contexto_candidato": [],
        }, ensure_ascii=False)
    )

    salida = nodo_sintetizador(estado, sintetizador)

    assert "horario" in salida["respuesta"].lower() and "no se obtuvo" in salida["respuesta"].lower()
    assert "18:00" not in salida["respuesta"]
    assert "Pregunta actual:\nY el horario?" in prompts[0]
    assert "RESULTADO-ACTUAL" in prompts[0] and "TRAZA-ACTUAL" in prompts[0]
    assert "ANTERIOR" not in prompts[0]
    assert "indica la limitaci\u00f3n" in prompts[0].lower()
    assert "no completes datos por suposici\u00f3n" in prompts[0].lower()


# --- grafo completo: dos turnos de la misma conversación ---

def _ruta(estado, **campos):
    return json.dumps({"estado": estado, "mensaje": estado, **campos}, ensure_ascii=False)


def test_en_el_grafo_las_opciones_del_primer_turno_no_salen_en_el_segundo():
    ejecutor = EjecutorFalso({"planificar_ruta": [
        _ruta("ambigua", bloques=[OPCIONES]),
        _ruta("ruta_no_calculada", bloques=["No se pudo calcular la ruta."]),
    ]})
    llm = LLMFalso([
        {"tool": "planificar_ruta", "args": {"origen": "Sol", "destino": "Bernabéu"}}, {"final": "Elige una opción."},
        {"tool": "planificar_ruta", "args": {"origen": "Sol", "destino": "Bernabéu", "opcion_origen": 2}},
        {"final": "Sin ruta."},
    ])
    grafo = crear_grafo(modelo_supervisor=lambda m: {"roles": ["rutas"]}, modelos_especialistas={"rutas": llm},
                        ejecutar=ejecutor, modelo_sintetizador=lambda estado: "Resumen.")

    def turno(mensaje):
        return invocar_grafo(grafo, {"mensaje": mensaje, "tools_turno": 0, "limite_tools_alcanzado": False,
                                     "turno_contabilizado": False, "limite_turnos": False}, "dos-turnos")

    primero = turno("De Sol a Bernabéu")
    assert primero["respuesta"] == f"Resumen.\n\n{OPCIONES}"
    segundo = turno("La opción 2")
    assert segundo["respuesta"] == "Resumen.\n\nNo se pudo calcular la ruta."
    assert OPCIONES not in segundo["respuesta"]
    assert [r["turno"] for r in segundo["resultados"]] == [1, 2]                  # cada resultado lleva su turno
    assert grafo.get_state(configuracion_hilo("dos-turnos")).values["respuesta"] == segundo["respuesta"]
