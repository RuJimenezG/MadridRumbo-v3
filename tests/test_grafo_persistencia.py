"""Persistencia del StateGraph por ``configurable.thread_id``, sin APIs."""
from langgraph.checkpoint.memory import InMemorySaver

from src.graph import _registrar_mensaje, crear_grafo, invocar_grafo, recuperar_estado


def _grafo_persistente(checkpointer=None):
    """Crea un grafo determinista cuya síntesis no depende de proveedores."""
    return crear_grafo(
        modelo_supervisor=lambda mensajes: {"roles": []},
        modelo_sintetizador=lambda contexto: "Resumen de pruebas.",
        checkpointer=checkpointer,
    )


def test_entrada_registra_indices_de_las_colecciones_al_comenzar_turno():
    """La nueva síntesis puede separar las entradas del turno de las ya persistidas."""
    estado = {
        "mensaje": "Nueva pregunta.",
        "notas": ["nota anterior 1", "nota anterior 2"],
        "resultados": [{"turno": 1}, {"turno": 1}, {"turno": 2}],
        "traza": [{"tool": "rag_ask", "args": {}, "status": "ok", "preview": "previo"}],
    }

    actualizacion = _registrar_mensaje(estado)

    assert actualizacion["indices_inicio_turno"] == {
        "notas": 2,
        "resultados": 3,
        "traza": 1,
    }
    assert actualizacion["historial"] == [{"role": "user", "content": "Nueva pregunta."}]


def test_mismo_thread_id_recupera_historial_y_contexto_entre_turnos():
    """RF-35 y RF-36: el saver retiene la conversación del mismo hilo."""
    grafo = _grafo_persistente()

    invocar_grafo(grafo, {"mensaje": "Primera consulta sobre Metro."}, "hilo-uno")
    invocar_grafo(grafo, {"mensaje": "Segunda consulta del mismo hilo."}, "hilo-uno")
    recuperado = recuperar_estado(grafo, "hilo-uno")

    assert [entrada["content"] for entrada in recuperado["historial"]] == [
        "Primera consulta sobre Metro.",
        "Segunda consulta del mismo hilo.",
    ]
    assert recuperado["mensaje"] == "Segunda consulta del mismo hilo."
    assert recuperado["respuesta"] == "Resumen de pruebas."


def test_thread_nuevo_empieza_vacio_aun_con_estado_de_entrada_minimo():
    """RF-37: un thread desconocido no hereda el checkpoint de otro hilo."""
    grafo = _grafo_persistente()

    assert recuperar_estado(grafo, "hilo-nuevo") == {}

    salida = invocar_grafo(grafo, {"mensaje": "Consulta inicial."}, "hilo-nuevo")

    assert salida["historial"] == [{"role": "user", "content": "Consulta inicial."}]


def test_checkpointer_inyectado_aisla_dos_thread_id():
    """RF-53: dos conversaciones guardadas en el mismo saver no se mezclan."""
    saver = InMemorySaver()
    grafo = _grafo_persistente(checkpointer=saver)

    invocar_grafo(grafo, {"mensaje": "Solo pertenece al hilo A."}, "hilo-a")
    invocar_grafo(grafo, {"mensaje": "Solo pertenece al hilo B."}, "hilo-b")

    estado_a = recuperar_estado(grafo, "hilo-a")
    estado_b = recuperar_estado(grafo, "hilo-b")
    assert [entrada["content"] for entrada in estado_a["historial"]] == ["Solo pertenece al hilo A."]
    assert [entrada["content"] for entrada in estado_b["historial"]] == ["Solo pertenece al hilo B."]


def test_respuestas_completas_se_aislan_por_thread_id():
    """RF-9: archiva la respuesta cerrada en el hilo que la produjo."""
    def sintetizar(contexto):
        return {
            "respuesta": f"Respuesta de {contexto['pregunta_actual']}",
            "resumen_contexto_candidato": [],
        }

    grafo = crear_grafo(
        modelo_supervisor=lambda mensajes: {"roles": []},
        modelo_sintetizador=sintetizar,
    )
    pregunta_a1 = "Primera consulta privada del hilo A."
    pregunta_a2 = "Segunda consulta privada del hilo A."
    pregunta_b = "Consulta privada del hilo B."
    invocar_grafo(grafo, {"mensaje": pregunta_a1}, "respuestas-hilo-a")
    invocar_grafo(grafo, {"mensaje": pregunta_a2}, "respuestas-hilo-a")
    invocar_grafo(grafo, {"mensaje": pregunta_b}, "respuestas-hilo-b")

    respuestas_a = recuperar_estado(grafo, "respuestas-hilo-a")["respuestas_anteriores"]
    respuestas_b = recuperar_estado(grafo, "respuestas-hilo-b")["respuestas_anteriores"]

    assert respuestas_a == [
        {
            "turno": 1,
            "pregunta": pregunta_a1,
            "respuesta": f"Respuesta de {pregunta_a1}",
        },
        {
            "turno": 2,
            "pregunta": pregunta_a2,
            "respuesta": f"Respuesta de {pregunta_a2}",
        },
    ]
    assert respuestas_b == [{
        "turno": 1,
        "pregunta": pregunta_b,
        "respuesta": f"Respuesta de {pregunta_b}",
    }]
