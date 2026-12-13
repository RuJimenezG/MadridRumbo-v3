"""Síntesis anclada de los resultados del grafo multiagente.

El modelo recibe únicamente datos ya producidos por especialistas. Si no puede
responder, un renderizado determinista conserva la información disponible y
explica que la síntesis automática ha fallado.
"""
from __future__ import annotations

from copy import deepcopy
import json
import logging
import re
import unicodedata
from typing import Any, Callable, Mapping

import config
from src.modelos import crear_modelo_sintetizador

logger = logging.getLogger(__name__)

ModeloSintetizador = Callable[[Mapping[str, Any]], Mapping[str, Any] | str]


def _respuesta_completa_solicitada(estado: Mapping[str, Any]) -> str | None:
    """Recupera una sola respuesta archivada ante una petición explícita de repetición completa."""
    pregunta = estado.get("mensaje")
    anteriores = estado.get("respuestas_anteriores", [])
    if not isinstance(pregunta, str) or not isinstance(anteriores, list):
        return None
    normalizada = unicodedata.normalize("NFD", pregunta.lower())
    normalizada = "".join(caracter for caracter in normalizada if unicodedata.category(caracter) != "Mn")
    verbos_repeticion = r"(?:repite\w*|repetir|reproduce\w*|reproducir|copia\w*|copiar|muestra\w*|mostrar|escribe\w*|escribir|pega\w*|pegar)"
    if re.search(rf"\bno\b.{{0,32}}\b{verbos_repeticion}\b", normalizada):
        return None
    solicita_repetir = re.search(
        rf"\b{verbos_repeticion}\b|"
        r"\b(otra\s+vez|de\s+nuevo)\b",
        normalizada,
    )
    solicita_respuesta_completa = (
        "respuesta" in normalizada
        and re.search(r"\b(completa|completo|integra|entera|entero|toda|todo)\b", normalizada)
    )
    if not solicita_repetir or not solicita_respuesta_completa:
        return None

    referencia_turno = re.search(r"\bturno\s+(\d+)\b", normalizada)
    turno_solicitado = int(referencia_turno.group(1)) if referencia_turno else None
    for anterior in reversed(anteriores):
        if not isinstance(anterior, Mapping):
            continue
        if turno_solicitado is not None and anterior.get("turno") != turno_solicitado:
            continue
        respuesta = anterior.get("respuesta")
        if isinstance(respuesta, str) and respuesta.strip():
            return respuesta
    return None


def contexto_anclado(
    estado: Mapping[str, Any],
    *,
    filtrar_turno_actual: bool = True,
) -> dict[str, list[Any]]:
    """Selecciona la evidencia añadida desde el inicio del turno actual."""
    indices = estado.get("indices_inicio_turno")

    def seleccionar(nombre: str) -> list[Any]:
        valores = estado.get(nombre, [])
        if not isinstance(valores, list):
            return []
        if filtrar_turno_actual and isinstance(indices, Mapping):
            inicio = indices.get(nombre)
            if not isinstance(inicio, int) or isinstance(inicio, bool) or inicio < 0:
                return []
            valores = valores[min(inicio, len(valores)):]
        return deepcopy(valores)

    return {
        "notas": seleccionar("notas"),
        "resultados": seleccionar("resultados"),
        "traza": seleccionar("traza"),
    }


# Aviso al LLM de que ciertos textos se añaden después, literales (spec 010, RF-39).
NOTA_BLOQUES = "Zona, precio, clima, bici y opciones se añaden después de forma automática; no los repitas ni los resumas."


# Tras aprobar el plan la ruta ya se mostró: el LLM solo confirma (spec 010, RF-42).
NOTA_APROBACION = "El plan ya se mostró; confirma brevemente la aprobación sin repetir la ruta."


def _sin_textos(texto: str, bloques: list[str]) -> str:
    """Quita de `texto` cada bloque (los más largos primero) y colapsa los espacios que dejan."""
    for bloque in sorted(bloques, key=len, reverse=True):
        texto = texto.replace(bloque, "")
    return re.sub(r"[ \t]{2,}", " ", texto).strip()


def contexto_para_modelo(estado: Mapping[str, Any], tras_aprobacion: bool = False) -> dict[str, Any]:
    """Prepara evidencia actual, pregunta y resumen auxiliar sin enviar el historial bruto.

    Con `tras_aprobacion`, la nota es la de confirmar la aprobación sin repetir la ruta (RF-42).
    El respaldo y los avisos obligatorios usan también la evidencia filtrada por `contexto_anclado`.
    """
    contexto = contexto_anclado(estado)
    pregunta = estado.get("mensaje", "")
    resumen = estado.get("resumen_contexto", [])
    contexto["pregunta_actual"] = pregunta if isinstance(pregunta, str) else ""
    contexto["resumen_contexto"] = deepcopy(resumen) if isinstance(resumen, list) else []
    turno = turno_actual(estado)
    resultados = []
    for r in contexto["resultados"]:
        marca = r.get("turno") if isinstance(r, Mapping) else None
        if turno is not None and isinstance(marca, int) and marca != turno:
            continue   # resultado de un turno anterior: el LLM no lo ve
        resultados.append(r)
    bloques: list[str] = []
    for i, r in enumerate(resultados):
        if not isinstance(r, Mapping) or r.get("tool") != "planificar_ruta":
            continue
        bruto = r.get("resultado")
        try:
            datos = json.loads(bruto) if isinstance(bruto, str) else bruto
        except ValueError:
            continue   # ilegible: se deja tal cual
        if not isinstance(datos, Mapping) or not isinstance(datos.get("bloques"), list):
            continue
        propios = [b.strip() for b in datos["bloques"] if isinstance(b, str) and b.strip()]
        if not propios:
            continue
        limpio = {k: v for k, v in datos.items() if k != "bloques"}
        if isinstance(limpio.get("mensaje"), str):
            limpio["mensaje"] = _sin_textos(limpio["mensaje"], propios)
        resultados[i] = {**r, "resultado": limpio if isinstance(bruto, Mapping) else json.dumps(limpio, ensure_ascii=False, default=str)}
        bloques += propios
    contexto["resultados"] = resultados
    if bloques:
        contexto["notas"] = [_sin_textos(n, bloques) if isinstance(n, str) else n for n in contexto["notas"]]
        contexto["nota"] = NOTA_BLOQUES
    if tras_aprobacion:
        contexto["nota"] = NOTA_APROBACION
    return contexto


def turno_actual(estado: Mapping[str, Any]) -> int | None:
    """Nº de turno = mensajes de la persona en `historial` (no cambia al reanudar tras el HITL); None si no hay historial."""
    historial = estado.get("historial")
    if not isinstance(historial, list):
        return None
    return sum(1 for m in historial if isinstance(m, Mapping) and m.get("role") == "user")


def _avisos_obligatorios(contexto: Mapping[str, Any], turno: int | None = None) -> list[str]:
    """Textos que el LLM no puede omitir: los `bloques` de planificar_ruta (spec 010) y luego sus avisos (spec 009).

    Los avisos son el de Google de la bici (RF-12) y la atribución a Open-Meteo. Se leen de `resultados[].resultado`
    (el JSON completo de la tool), no de las notas, que el especialista puede haber reescrito. `resultados` acumula toda
    la conversación: con `turno` solo cuentan los del turno actual (los que no llevan marca de turno se incluyen).
    """
    bloques: list[str] = []
    avisos: list[str] = []
    for resultado in contexto.get("resultados", []):
        if not isinstance(resultado, Mapping) or resultado.get("tool") != "planificar_ruta":
            continue
        marca = resultado.get("turno")
        if turno is not None and isinstance(marca, int) and marca != turno:
            continue   # resultado de un turno anterior (p. ej. una ambigua ya resuelta): no se vuelve a forzar
        try:  # un resultado ilegible solo se omite: no debe activar el respaldo ni tapar los demás
            bruto = resultado.get("resultado")
            datos = json.loads(bruto) if isinstance(bruto, str) else bruto
            if not isinstance(datos, Mapping):
                raise TypeError("el resultado no es un objeto")
            if isinstance(datos.get("bloques"), list):
                bloques += [b.strip() for b in datos["bloques"] if isinstance(b, str) and b.strip()]
            bici, clima = datos.get("bici"), datos.get("clima")
            if isinstance(bici, Mapping) and bici.get("estado") == "ok" and isinstance(bici.get("aviso"), str):
                avisos.append(bici["aviso"].strip())
            if isinstance(clima, Mapping) and clima.get("estado") == "ok":
                avisos.append(f"{config.CLIMA_ATRIBUCION}.")
        except Exception as e:  # noqa: BLE001 - solo el tipo del error: el contenido puede ser sensible
            logger.warning("Resultado de planificar_ruta ilegible: %s", type(e).__name__)
    return [a for a in dict.fromkeys([*bloques, *avisos]) if a]


def _texto_resultado_respaldo(
    resultado: Mapping[str, Any],
) -> tuple[list[str], bool, bool, bool]:
    """Extrae texto dirigido a la persona y evita serializar el objeto de una tool."""
    bruto = resultado.get("resultado")
    datos: object = bruto
    if isinstance(bruto, str):
        try:
            datos = json.loads(bruto)
        except (TypeError, ValueError):
            return ([bruto.strip()] if bruto.strip() else [], resultado.get("status") != "ok", False, False)

    if not isinstance(datos, Mapping):
        return [], resultado.get("status") != "ok", False, False

    es_ruta = resultado.get("tool") == "planificar_ruta"
    estado = datos.get("estado")
    bloques = [
        bloque.strip()
        for bloque in datos.get("bloques", [])
        if isinstance(bloque, str) and bloque.strip()
    ] if isinstance(datos.get("bloques"), list) else []
    ambigua = es_ruta and estado == "ambigua"
    lineas: list[str] = []

    if ambigua and bloques:
        lineas.extend(bloques)
    else:
        mensaje = datos.get("mensaje")
        if isinstance(mensaje, str) and mensaje.strip():
            lineas.append(_sin_textos(mensaje, bloques) if es_ruta and bloques else mensaje.strip())
        for bloque in bloques if es_ruta else []:
            if bloque and not any(bloque in linea for linea in lineas):
                lineas.append(bloque)

    if not lineas:
        for campo in ("respuesta", "texto", "contenido", "descripcion", "resumen"):
            valor = datos.get(campo)
            if isinstance(valor, str) and valor.strip():
                lineas.append(valor.strip())
                break

    if not lineas:
        for campo, valor in datos.items():
            if campo in {"estado", "bloques", "candidatos"} or not isinstance(valor, (str, int, float, bool)):
                continue
            texto = str(valor).strip()
            if texto:
                lineas.append(f"{campo}: {texto}")

    estados_limitados = {"ambigua", "error", "sin_ruta", "ruta_no_calculada"}
    hay_limitacion = resultado.get("status") != "ok" or estado in estados_limitados
    return lineas, hay_limitacion, ambigua, es_ruta


def _lineas_respaldo(contexto: Mapping[str, Any]) -> tuple[list[str], bool, bool]:
    """Recoge evidencia legible, evitando repetir notas de ruta y objetos JSON."""
    resultados = contexto.get("resultados", [])
    resultados = resultados if isinstance(resultados, list) else []
    procesados = [
        _texto_resultado_respaldo(resultado) if isinstance(resultado, Mapping) else
        ([resultado] if isinstance(resultado, str) and resultado.strip() else ([], False, False, False))
        for resultado in resultados
    ]
    hay_resultado_rutas = any(es_ruta for _, _, _, es_ruta in procesados)
    lineas: list[str] = []
    hay_limitacion = False
    hay_ruta_ambigua = False

    for nota in contexto.get("notas", []):
        if not isinstance(nota, str) or not nota.strip():
            continue
        if hay_resultado_rutas and nota.lstrip().startswith("[rutas]"):
            continue
        lineas.append(nota.strip())
        normalizada = nota.lower()
        hay_limitacion = hay_limitacion or "error" in normalizada or "no lo sé" in normalizada

    for textos, limitada, ambigua, _ in procesados:
        lineas.extend(textos)
        hay_limitacion = hay_limitacion or limitada
        hay_ruta_ambigua = hay_ruta_ambigua or ambigua

    for entrada in contexto.get("traza", []):
        if not isinstance(entrada, Mapping):
            continue
        status = entrada.get("status")
        preview = entrada.get("preview")
        if status != "ok" or (isinstance(preview, str) and "no lo sé" in preview.lower()):
            if isinstance(preview, str) and preview.strip():
                textos, _, _, _ = _texto_resultado_respaldo({
                    **dict(entrada),
                    "resultado": preview,
                })
                lineas.extend(textos)
            hay_limitacion = True

    for obligatorio in _avisos_obligatorios(contexto):
        if not any(obligatorio in linea for linea in lineas):
            lineas.append(obligatorio)

    unicas = list(dict.fromkeys(linea for linea in lineas if linea.strip()))
    return unicas, hay_limitacion, hay_ruta_ambigua


def renderizar_respaldo(
    estado: Mapping[str, Any],
    *,
    filtrar_turno_actual: bool = True,
) -> str:
    """Devuelve una respuesta sencilla con evidencia actual o todo el estado terminal."""
    contexto = contexto_anclado(estado, filtrar_turno_actual=filtrar_turno_actual)
    lineas, hay_limitacion, hay_ruta_ambigua = _lineas_respaldo(contexto)
    if hay_ruta_ambigua and lineas:
        cabecera = "Hay varias opciones para el origen o el destino. Indica cuál prefieres:"
        return "\n".join([cabecera, *[f"- {linea}" for linea in lineas]])

    cabecera = "No se ha podido sintetizar la respuesta automáticamente."
    if not lineas:
        return f"{cabecera} No se ha obtenido información de los especialistas."

    etiqueta = "Información disponible (puede ser parcial):" if hay_limitacion else "Información obtenida:"
    return "\n".join([cabecera, etiqueta, *[f"- {linea}" for linea in lineas]])


def nodo_sintetizador(
    estado: Mapping[str, Any],
    modelo: ModeloSintetizador | None = None,
    tras_aprobacion: bool = False,
) -> dict[str, Any]:
    """Genera una síntesis sencilla o activa el respaldo si el modelo falla.

    `tras_aprobacion` (nodo `sintetizador_aprobacion`, spec 010 RF-42): el LLM solo confirma la aprobación y no se
    añaden bloques ni avisos. Se pasa por el nodo y no se deduce de `plan_aprobado`, que no se borra entre turnos.
    """
    respuesta_anterior = _respuesta_completa_solicitada(estado)
    if respuesta_anterior is not None:
        return {"respuesta": respuesta_anterior}

    contexto = contexto_anclado(estado)
    try:
        modelo_efectivo = modelo or crear_modelo_sintetizador()
        salida_modelo = modelo_efectivo(contexto_para_modelo(estado, tras_aprobacion))
        candidato: list[str] | None = None
        if isinstance(salida_modelo, Mapping):
            respuesta = salida_modelo.get("respuesta")
            resumen = salida_modelo.get("resumen_contexto_candidato")
            if not isinstance(resumen, list) or any(not isinstance(vineta, str) for vineta in resumen):
                raise ValueError("Resumen candidato del sintetizador no interpretable.")
            limite = config.MAX_VINETAS_RESUMEN_CONTEXTO
            if not isinstance(limite, int) or isinstance(limite, bool) or limite < 0:
                raise ValueError("Límite del resumen candidato no interpretable.")
            candidato = [vineta.strip() for vineta in resumen if vineta.strip()][:limite]
        else:
            respuesta = salida_modelo
        if not isinstance(respuesta, str) or not respuesta.strip():
            raise ValueError("Respuesta del sintetizador no interpretable.")
        actualizacion: dict[str, Any] = {"respuesta": respuesta}
        if candidato is not None:
            actualizacion["resumen_contexto_candidato"] = candidato
        if tras_aprobacion:
            return actualizacion
        # Se compara con el texto ya acumulado: el bloque de bici lleva dentro el aviso de Google y el de clima la atribución.
        texto = respuesta
        for obligatorio in _avisos_obligatorios(contexto, turno_actual(estado)):
            if obligatorio not in texto:
                texto = f"{texto}\n\n{obligatorio}"
        actualizacion["respuesta"] = texto
        return actualizacion
    except Exception:
        # El registro público lo añade la instrumentación efímera del nodo; no
        # se reincorpora el antiguo log textual al estado persistible.
        return {"respuesta": renderizar_respaldo(contexto)}
