"""Conjunto dorado de preguntas sobre el corpus sintético.

Cada pregunta trae fragmentos de texto (`answer_spans`) copiados literalmente del
reglamento que la responde. Un fragmento recuperado cuenta como relevante si
contiene alguno de esos textos **y además pertenece al juego correcto**: en un
corpus escrito con solapamiento deliberado, recuperar la regla equivalente de
otro juego es exactamente el fallo que interesa castigar.

Anotar por texto y no por identificador de fragmento es lo que permite volver a
trocear el corpus, cambiar el tamaño objetivo o regenerar los PDFs sin
reetiquetar nada: el conjunto dorado sobrevive a los cambios de `chunking`.
"""

import re
from dataclasses import dataclass

# Familias de pregunta. No son decorativas: el informe desglosa por familia
# porque el promedio global esconde justo lo que se quiere ver — el léxico gana
# en `literal` y `numerica`, el vectorial en `parafrasis`, y `colision` es donde
# se paga el no distinguir de qué juego habla la pregunta.
PARAPHRASE = "parafrasis"
LITERAL = "literal"
NUMERIC = "numerica"
COLLISION = "colision"

_WHITESPACE = re.compile(r"\s+")


def canonical(text: str) -> str:
    """Forma comparable: sin mayúsculas y con los espacios colapsados.

    La extracción del PDF reparte los saltos de línea donde le conviene al
    maquetado, así que comparar el texto crudo fallaría por un salto de línea a
    mitad de la frase anotada.
    """
    return _WHITESPACE.sub(" ", text).strip().casefold()


@dataclass(frozen=True)
class Question:
    """Una pregunta anotada contra el corpus."""

    id: str
    game_slug: str
    question: str
    answer_spans: tuple[str, ...]
    kind: str

    def matches(self, content: str) -> bool:
        """¿Este texto de fragmento contiene la respuesta anotada?"""
        haystack = canonical(content)
        return any(canonical(span) in haystack for span in self.answer_spans)


QUESTIONS: tuple[Question, ...] = (
    # --- Puerto Lunar ------------------------------------------------------
    Question(
        id="pl-duracion",
        game_slug="puerto-lunar",
        question="¿Cuántos ciclos dura una partida de Puerto Lunar?",
        answer_spans=("a lo largo de ocho rondas, llamadas ciclos",),
        kind=COLLISION,
    ),
    Question(
        id="pl-empate",
        game_slug="puerto-lunar",
        question="¿Cómo se resuelve un empate en Puerto Lunar?",
        answer_spans=("gana el jugador con más Cristal en su reserva",),
        kind=COLLISION,
    ),
    Question(
        id="pl-prestigio-intercambio",
        game_slug="puerto-lunar",
        question="En Puerto Lunar, ¿se pueden intercambiar Puntos de Prestigio?",
        answer_spans=("Los Puntos de Prestigio NO se pueden intercambiar",),
        kind=COLLISION,
    ),
    Question(
        id="pl-mantenimiento",
        game_slug="puerto-lunar",
        question="¿Cuánto cuesta mantener las naves en Puerto Lunar?",
        answer_spans=("paga 1 Crédito por cada dos naves",),
        kind=NUMERIC,
    ),
    Question(
        id="pl-primer-jugador",
        game_slug="puerto-lunar",
        question="En Puerto Lunar, ¿a quién pasa la ficha de Primer Jugador?",
        answer_spans=("la ficha de Primer Jugador pasa al jugador de la izquierda",),
        kind=COLLISION,
    ),
    Question(
        id="pl-limite-mano",
        game_slug="puerto-lunar",
        question="¿Cuántas cartas de Contrato puedo tener en la mano en Puerto Lunar?",
        answer_spans=("como máximo 3 cartas de Contrato sin reclamar",),
        kind=COLLISION,
    ),
    Question(
        id="pl-cristal-puntos",
        game_slug="puerto-lunar",
        question="¿Cuántos puntos vale cada Cristal al final de una partida de Puerto Lunar?",
        answer_spans=("2 puntos por cada Cristal en su reserva",),
        kind=COLLISION,
    ),
    Question(
        id="pl-pasar",
        game_slug="puerto-lunar",
        question="En Puerto Lunar, ¿puedo dejar de actuar aunque me sobren naves?",
        answer_spans=("puede pasar en cualquier momento de su turno, incluso si",),
        kind=PARAPHRASE,
    ),
    Question(
        id="pl-venta-banco",
        game_slug="puerto-lunar",
        question="¿A cuánto paga el banco los recursos en Puerto Lunar?",
        answer_spans=("vender 2 unidades de cualquier recurso al banco a cambio de 1 Crédito",),
        kind=NUMERIC,
    ),
    # --- Raíz de Invierno --------------------------------------------------
    Question(
        id="ri-primer-jugador",
        game_slug="raiz-de-invierno",
        question="En Raíz de Invierno, ¿a quién pasa la ficha de Primer Jugador?",
        answer_spans=("la ficha de Primer Jugador pasa al jugador de la derecha",),
        kind=COLLISION,
    ),
    Question(
        id="ri-duracion",
        game_slug="raiz-de-invierno",
        question="¿Cuántas rondas dura Raíz de Invierno?",
        answer_spans=("doce rondas agrupadas en cuatro estaciones",),
        kind=COLLISION,
    ),
    Question(
        id="ri-pasar",
        game_slug="raiz-de-invierno",
        question="En Raíz de Invierno, ¿gano algo por retirarme de la ronda?",
        answer_spans=("recupera inmediatamente 1 Savia como compensación",),
        kind=PARAPHRASE,
    ),
    Question(
        id="ri-plantar",
        game_slug="raiz-de-invierno",
        question="¿Qué cuesta plantar en Raíz de Invierno?",
        answer_spans=("Plantar cuesta 1 Semilla y 2 Savia",),
        kind=NUMERIC,
    ),
    Question(
        id="ri-limite-recursos",
        game_slug="raiz-de-invierno",
        question="¿Hay tope de recursos almacenados en Raíz de Invierno?",
        answer_spans=("puede almacenar más de 8 unidades de un mismo",),
        kind=PARAPHRASE,
    ),
    Question(
        id="ri-invierno-musgo",
        game_slug="raiz-de-invierno",
        question="En Raíz de Invierno, ¿qué ocurre si no puedo pagar el Musgo del Invierno?",
        answer_spans=("pierde 2 Puntos de Bosque y no coloca trabajadores",),
        kind=LITERAL,
    ),
    Question(
        id="ri-arbol-valor",
        game_slug="raiz-de-invierno",
        question="¿Cuántos puntos vale un árbol plantado en Raíz de Invierno?",
        answer_spans=(
            "Cada árbol plantado vale 3",
            "3 Puntos de Bosque por árbol plantado",
        ),
        kind=NUMERIC,
    ),
    Question(
        id="ri-comercio",
        game_slug="raiz-de-invierno",
        question="¿Se puede comerciar con otros jugadores en Raíz de Invierno?",
        answer_spans=("nunca intercambian recursos entre sí",),
        kind=COLLISION,
    ),
    Question(
        id="ri-limite-mano",
        game_slug="raiz-de-invierno",
        question="¿Cuántos Augurios puedo conservar en la mano en Raíz de Invierno?",
        answer_spans=("descarta hasta quedarse con 5 exactamente",),
        kind=COLLISION,
    ),
    # --- El Último Tranvía -------------------------------------------------
    Question(
        id="ut-linea-malva",
        game_slug="el-ultimo-tranvia",
        question="¿Qué es la Línea Malva?",
        answer_spans=("trazado central del plano y solo puede",),
        kind=LITERAL,
    ),
    Question(
        id="ut-linea-malva-puntos",
        game_slug="el-ultimo-tranvia",
        question="¿Cuánto da recorrer entera la Línea Malva?",
        answer_spans=("otorga 5 Puntos de Línea inmediatos y 2 Billetes",),
        kind=NUMERIC,
    ),
    Question(
        id="ut-coste-rail",
        game_slug="el-ultimo-tranvia",
        question="En El Último Tranvía, ¿cuánto cuesta tender un Raíl?",
        answer_spans=("cuesta 2 Billetes si conecta con la red propia",),
        kind=NUMERIC,
    ),
    Question(
        id="ut-acciones",
        game_slug="el-ultimo-tranvia",
        question="¿Cuántas acciones hago en mi turno en El Último Tranvía?",
        answer_spans=("realiza exactamente dos acciones",),
        kind=NUMERIC,
    ),
    Question(
        id="ut-limite-pasajeros",
        game_slug="el-ultimo-tranvia",
        question="¿Cuántos Pasajeros caben en mi tranvía a la vez?",
        answer_spans=("puede llevar más de 6 Pasajeros a bordo",),
        kind=NUMERIC,
    ),
    Question(
        id="ut-cochera-norte",
        game_slug="el-ultimo-tranvia",
        question="¿Dónde empieza el tranvía neutral?",
        answer_spans=("Coloca el tranvía neutral en la Cochera Norte",),
        kind=LITERAL,
    ),
    Question(
        id="ut-deposito-sauces",
        game_slug="el-ultimo-tranvia",
        question="¿Cuándo abre el Depósito de Sauces?",
        answer_spans=("solo abre cuando algún jugador completa su tercera parada",),
        kind=LITERAL,
    ),
    Question(
        id="ut-limite-mano",
        game_slug="el-ultimo-tranvia",
        question="¿Cuántos Encargos sin cumplir puedo tener en El Último Tranvía?",
        answer_spans=("como máximo 3 cartas de Encargo sin cumplir",),
        kind=COLLISION,
    ),
    Question(
        id="ut-empate",
        game_slug="el-ultimo-tranvia",
        question="¿Cómo se deshace un empate en El Último Tranvía?",
        answer_spans=("quién transporte más Pasajeros",),
        kind=COLLISION,
    ),
    # --- Cofradía del Yunque -----------------------------------------------
    Question(
        id="cy-fin-partida",
        game_slug="cofradia-del-yunque",
        question="¿Cuándo se acaba una partida de Cofradía del Yunque?",
        answer_spans=("La Cofradía cierra sus puertas cuando se completa la quinta",),
        kind=PARAPHRASE,
    ),
    Question(
        id="cy-comercio",
        game_slug="cofradia-del-yunque",
        question="En Cofradía del Yunque, ¿puedo cambiar recursos con otro jugador?",
        answer_spans=("NO pueden intercambiar recursos, cartas ni favores",),
        kind=COLLISION,
    ),
    Question(
        id="cy-cambio-banco",
        game_slug="cofradia-del-yunque",
        question="¿A qué cambio comercia el banco en Cofradía del Yunque?",
        answer_spans=("cuesta 3 unidades de un recurso por 1 unidad",),
        kind=NUMERIC,
    ),
    Question(
        id="cy-cristal-puntos",
        game_slug="cofradia-del-yunque",
        question="¿El Cristal da puntos al final en Cofradía del Yunque?",
        answer_spans=("El Cristal no otorga ningún punto por sí mismo",),
        kind=COLLISION,
    ),
    Question(
        id="cy-temple",
        game_slug="cofradia-del-yunque",
        question="¿Para qué sirve el Temple?",
        answer_spans=("solo sirve para desempatar y para activar ciertas Técnicas",),
        kind=PARAPHRASE,
    ),
    Question(
        id="cy-limite-cristal",
        game_slug="cofradia-del-yunque",
        question="¿Cuántos Cristales puedo acumular en Cofradía del Yunque?",
        answer_spans=("no puede acumular más de 3 Cristales",),
        kind=NUMERIC,
    ),
    Question(
        id="cy-limite-mano",
        game_slug="cofradia-del-yunque",
        question="¿Cuántas cartas de Técnica puedo tener en la mano?",
        answer_spans=("como máximo 5 cartas de Técnica en la mano",),
        kind=COLLISION,
    ),
    Question(
        id="cy-obtener-cristal",
        game_slug="cofradia-del-yunque",
        question="¿Cómo se consigue Cristal en Cofradía del Yunque?",
        answer_spans=("únicamente forjando piezas marcadas con el",),
        kind=PARAPHRASE,
    ),
)

KINDS: tuple[str, ...] = (PARAPHRASE, LITERAL, NUMERIC, COLLISION)
