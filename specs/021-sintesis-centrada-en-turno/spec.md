# Spec 021 — Síntesis centrada en el turno actual y contexto selectivo

> Estado: Aprobada · Fecha: 2026-11-21

## Contexto y objetivo

En una conversación persistente, la respuesta de cada turno debe atender la pregunta recién recibida. Las notas, los resultados y las trazas de turnos anteriores pueden mezclarse con los del turno actual y hacer que reaparezcan respuestas pasadas. Algunos seguimientos, sin embargo, necesitan datos previos para resolver referencias o para responder una petición expresa de recordar información. Esta funcionalidad separa la evidencia del turno actual, instruye al Sintetizador para que use el contexto anterior solo cuando sea pertinente y conserva un resumen breve de los datos previos útiles para seguimientos.

## Usuarios / actores

- Persona usuaria que hace consultas y seguimientos dentro de una conversación.
- Sintetizador que compone la respuesta del sistema a partir de la pregunta actual y la información pertinente.

## Historias de usuario

- H1: Como persona usuaria quiero que cada respuesta atienda mi pregunta más reciente para no recibir de nuevo respuestas de turnos anteriores.
- H2: Como persona usuaria quiero que el sistema recuerde los datos previos necesarios para entender y responder mis seguimientos sin tener que repetirlos.

## Requisitos funcionales (criterios de aceptación en EARS)

- RF-1: CUANDO el Sintetizador prepara una respuesta, EL SISTEMA le proporciona únicamente las notas generadas durante el turno actual como notas de evidencia.
- RF-2: CUANDO el Sintetizador prepara una respuesta, EL SISTEMA le proporciona únicamente los resultados generados durante el turno actual como resultados de evidencia.
- RF-3: CUANDO el Sintetizador prepara una respuesta, EL SISTEMA le proporciona únicamente las trazas generadas durante el turno actual como trazas de evidencia.
- RF-4: EL SISTEMA centra cada respuesta pública en la pregunta recibida en el turno actual y solo incorpora información anterior cuando la pregunta actual la necesita para responder o solicita recordarla.
- RF-5: CUANDO la pregunta actual depende de información previa o solicita recordar una respuesta anterior, EL SISTEMA consulta únicamente la información previa necesaria para responder.
- RF-6: EL SISTEMA conserva por conversación un resumen de contexto previo con un máximo de viñetas definido en la configuración y un valor predeterminado de cinco; cada viñeta puede contener entidades, hechos, parámetros, restricciones, decisiones y referencias necesarios para seguimientos, sin copiar respuestas completas de turnos anteriores.
- RF-7: CUANDO se cierra un turno, EL SISTEMA actualiza el resumen con la información que pueda ser necesaria para seguimientos posteriores y sustituye los datos que la persona haya corregido o reemplazado.
- RF-8: CUANDO el Sintetizador prepara una respuesta, EL SISTEMA le proporciona la pregunta actual y el resumen de contexto disponible como información auxiliar, le indica que lo use solo cuando sea necesario para responder la pregunta actual y no le envía la conversación anterior completa en bruto.
- RF-9: CUANDO la pregunta actual solicita repetir íntegramente una respuesta anterior, EL SISTEMA recupera y reproduce esa respuesta completa sin proporcionar al Sintetizador el resto de la conversación anterior en bruto.
- RF-10: EL SISTEMA conserva en el estado de la conversación las notas, los resultados y las trazas de todos los turnos, conforme a la Spec 005. El filtrado de RF-1 a RF-3 solo selecciona la evidencia enviada al Sintetizador y no elimina ni altera las colecciones persistidas. De forma independiente, al derivar una nueva propuesta de ruta o una solicitud de aprobación, EL SISTEMA solo considera resultados y trazas de ruta generados durante el turno actual; los registros históricos se conservan, pero no pueden volver a crear una propuesta ni reabrir una solicitud de aprobación ya cerrada.
- RF-11: SI el resumen no existe o no contiene información suficiente para responder la pregunta actual y esta no solicita recuperar una respuesta anterior concreta, ENTONCES EL SISTEMA responde solo con la pregunta y la información disponible del turno actual e indica cualquier limitación sin completar datos por suposición.
- RF-12: CUANDO se produce la respuesta terminal por alcanzar los límites de turnos o de herramientas de la Spec 005 (RF-41 o RF-50), EL SISTEMA devuelve el resumen de lo obtenido y el aviso de límite previstos por esa spec, aunque el resumen incluya información de turnos anteriores.

## Requisitos no funcionales

- Las pruebas de esta funcionalidad usan dobles y no realizan llamadas a LLM, APIs externas, embeddings ni ChromaDB reales.
- Los mensajes visibles siguen presentándose en español.

## Casos límite

- Conversación nueva sin contexto previo: se sintetiza con la pregunta y la evidencia del turno actual (RF-1 a RF-4, RF-8, RF-11).
- Seguimiento que depende de una referencia, un parámetro o un hecho anterior: se consulta únicamente la información necesaria conservada en el resumen para responder la pregunta (RF-4 a RF-8).
- Pregunta independiente después de varios turnos: no se vuelve a presentar información anterior si no es necesaria para responderla (RF-4, RF-8).
- La persona corrige un dato previo, como el origen o la fecha: el resumen conserva el dato corregido para los seguimientos posteriores (RF-7).
- El turno actual contiene una abstención, un error o información parcial: sus notas y resultados siguen disponibles para la respuesta actual, aunque exista un resumen previo (RF-1, RF-2, RF-11).
- El resumen no existe o no resuelve una referencia: el sistema contesta con lo disponible en el turno actual e indica la limitación (RF-11).
- La persona solicita repetir una respuesta anterior completa: se reproduce esa respuesta completa, sin recuperar el resto de la conversación (RF-5, RF-9).
- Se alcanza el límite de turnos o de herramientas: la respuesta terminal puede resumir información obtenida en turnos anteriores, conforme a la Spec 005 (RF-12).
- Un turno con plan pendiente no actualiza el resumen hasta que se cierre tras la decisión de aprobarlo o rechazarlo; si la decisión deja el turno pendiente, la actualización espera al cierre definitivo (RF-7).
- Los datos y trazas previos continúan conservándose aunque no se envíen como evidencia de la síntesis actual (RF-1 a RF-3, RF-10).
- Un resultado de ruta histórico permanece conservado y puede aportar contexto cuando un seguimiento lo necesite, pero no vuelve a crear una propuesta ni una aprobación pendiente en un turno posterior. Si se solicita expresamente repetir la respuesta anterior completa, se recupera conforme a RF-9 sin reabrir el plan (RF-5, RF-9, RF-10).

## Fuera de alcance

- Cambiar la selección o el orden de los especialistas y las herramientas que atienden una consulta.
- Cambiar el contrato público de la API o el formato del historial visible de la conversación.
- Volver a generar o modificar respuestas ya entregadas en turnos anteriores.
- Restaurar el resumen de contexto después de reiniciar el servicio a partir del historial visible.

## Criterios de finalización

- Hay pruebas sin servicios externos que comprueban que las notas, los resultados y las trazas de un turno anterior no se envían como evidencia de la síntesis actual y que siguen conservándose para el historial.
- Hay pruebas de seguimiento que verifican el uso de hechos previos pertinentes, la respuesta con información del turno actual cuando el resumen no basta y la reproducción de una respuesta anterior completa cuando se solicita.
- Hay una prueba que verifica que el máximo de viñetas se configura con cinco como valor predeterminado y que el resumen reemplaza información corregida solo al cerrarse el turno.
- Hay una prueba que verifica la excepción de resumen ante el límite de turnos o herramientas.
- Hay una prueba que verifica que los resultados y las trazas de ruta históricos se conservan, pero no recrean una propuesta ni reabren una aprobación cerrada en turnos posteriores.
- Todos los requisitos funcionales tienen una comprobación verificable y la suite de regresión termina en verde.

## Dudas abiertas

- Ninguna.
