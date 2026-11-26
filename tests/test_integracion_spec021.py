"""Prueba integrada del filtrado y la memoria selectiva de la Spec 021."""
from copy import deepcopy

from src.graph import configuracion_hilo, crear_grafo, invocar_grafo


PREGUNTA_INICIAL = "Calcula la ruta desde Atocha hasta Sol."
PREGUNTA_CORRECCION = "Corrijo destino a Bernabeu. Cuanto tarda desde alli?"
PREGUNTA_NUEVO_HILO = "Y el destino?"


def test_dos_turnos_filtran_evidencia_actual_actualizan_resumen_y_aislan_hilos():
    contextos = []

    def especialista(estado):
        mensaje = estado["mensaje"]
        if mensaje == PREGUNTA_INICIAL:
            marca = "HILO-A-TURNO-1"
            nota = "Ruta inicial desde Atocha hasta Sol."
        elif mensaje == PREGUNTA_CORRECCION:
            marca = "HILO-A-TURNO-2"
            nota = "Duracion actual: 20 min desde Atocha hasta Bernabeu."
        else:
            marca = "HILO-B-TURNO-1"
            nota = "En este hilo solo se conoce Plaza Mayor."
        return {
            "notas": [f"{marca}: {nota}"],
            "resultados": [{
                "especialista": "rag",
                "tool": "rag_ask",
                "status": "ok",
                "resultado": marca,
            }],
            "traza": [{
                "tool": "rag_ask",
                "args": {"pregunta": mensaje},
                "status": "ok",
                "preview": marca,
            }],
        }

    def sintetizador(contexto):
        contexto = deepcopy(dict(contexto))
        contextos.append(contexto)
        pregunta = contexto["pregunta_actual"]
        resumen = contexto["resumen_contexto"]

        if pregunta == PREGUNTA_INICIAL:
            assert resumen == []
            return {
                "respuesta": "Ruta desde Atocha hasta Sol.",
                "resumen_contexto_candidato": ["Origen: Atocha.", "Destino: Sol."],
            }

        if pregunta == PREGUNTA_CORRECCION:
            origen = next((dato for dato in resumen if dato.startswith("Origen: ")), None)
            assert origen == "Origen: Atocha."
            return {
                "respuesta": f"{origen} La ruta hasta Bernabeu tarda 20 min.",
                "resumen_contexto_candidato": [
                    origen,
                    "Destino: Bernabeu.",
                    "Duracion: 20 min.",
                ],
            }

        assert pregunta == PREGUNTA_NUEVO_HILO
        assert resumen == []
        assert contexto["notas"] == ["HILO-B-TURNO-1: En este hilo solo se conoce Plaza Mayor."]
        return {
            "respuesta": "En este hilo, la informacion disponible indica Plaza Mayor.",
            "resumen_contexto_candidato": ["Destino: Plaza Mayor."],
        }

    grafo = crear_grafo(
        modelo_supervisor=lambda mensajes: {"roles": ["rag"]},
        especialistas={"rag": especialista},
        modelo_sintetizador=sintetizador,
    )

    primero = invocar_grafo(grafo, {"mensaje": PREGUNTA_INICIAL}, "spec021-hilo-a")
    segundo = invocar_grafo(grafo, {"mensaje": PREGUNTA_CORRECCION}, "spec021-hilo-a")
    nuevo_hilo = invocar_grafo(grafo, {"mensaje": PREGUNTA_NUEVO_HILO}, "spec021-hilo-b")

    assert primero["resumen_contexto"] == ["Origen: Atocha.", "Destino: Sol."]
    assert primero["respuesta"] == "Ruta desde Atocha hasta Sol."
    contexto_segundo = contextos[1]
    assert contexto_segundo["pregunta_actual"] == PREGUNTA_CORRECCION
    assert contexto_segundo["resumen_contexto"] == ["Origen: Atocha.", "Destino: Sol."]
    assert contexto_segundo["notas"] == ["HILO-A-TURNO-2: Duracion actual: 20 min desde Atocha hasta Bernabeu."]
    assert [resultado["resultado"] for resultado in contexto_segundo["resultados"]] == ["HILO-A-TURNO-2"]
    assert [traza["preview"] for traza in contexto_segundo["traza"]] == ["HILO-A-TURNO-2"]
    assert "HILO-A-TURNO-1" not in str(contexto_segundo)
    assert "Atocha" in segundo["respuesta"] and "Bernabeu" in segundo["respuesta"]
    assert "Destino: Sol." not in segundo["resumen_contexto"]
    assert segundo["resumen_contexto"] == ["Origen: Atocha.", "Destino: Bernabeu.", "Duracion: 20 min."]

    contexto_nuevo_hilo = contextos[2]
    assert contexto_nuevo_hilo["resumen_contexto"] == []
    assert "HILO-A" not in str(contexto_nuevo_hilo)
    assert "Atocha" not in nuevo_hilo["respuesta"]
    assert nuevo_hilo["resumen_contexto"] == ["Destino: Plaza Mayor."]

    estado_a = grafo.get_state(configuracion_hilo("spec021-hilo-a")).values
    estado_b = grafo.get_state(configuracion_hilo("spec021-hilo-b")).values
    assert estado_a["resumen_contexto"] == ["Origen: Atocha.", "Destino: Bernabeu.", "Duracion: 20 min."]
    assert [nota.split(":", 1)[0] for nota in estado_a["notas"]] == [
        "HILO-A-TURNO-1",
        "HILO-A-TURNO-2",
    ]
    assert [resultado["resultado"] for resultado in estado_a["resultados"]] == [
        "HILO-A-TURNO-1",
        "HILO-A-TURNO-2",
    ]
    assert [traza["preview"] for traza in estado_a["traza"]] == [
        "HILO-A-TURNO-1",
        "HILO-A-TURNO-2",
    ]
    assert [nota.split(":", 1)[0] for nota in estado_b["notas"]] == ["HILO-B-TURNO-1"]
    assert [resultado["resultado"] for resultado in estado_b["resultados"]] == ["HILO-B-TURNO-1"]
    assert [traza["preview"] for traza in estado_b["traza"]] == ["HILO-B-TURNO-1"]
    assert estado_b["resumen_contexto"] == ["Destino: Plaza Mayor."]
    assert "HILO-A" not in str(estado_b)
    assert "HILO-B" not in str(estado_a)
