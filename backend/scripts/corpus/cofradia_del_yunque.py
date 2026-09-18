"""Cofradía del Yunque — forja de piezas por encargo.

Es el reglamento que contradice a los demás a propósito. Tiene una fase de
comercio, como Puerto Lunar, pero prohíbe el trato entre jugadores; usa Cristal,
como Puerto Lunar, pero allí puntúa y aquí no. Una pregunta sin nombre de juego
—"¿puedo cambiar recursos con otro jugador?"— tiene por tanto dos respuestas
opuestas en el corpus, y la interfaz debe citar de cuál sale la suya.

Su sección final está escrita sin el vocabulario habitual ("la Cofradía cierra
sus puertas" en vez de "la partida termina") para que la recuperación léxica no
la encuentre por coincidencia de palabras y haya que llegar por significado.
"""

from scripts.corpus.model import Rulebook, Section

RULEBOOK = Rulebook(
    slug="cofradia-del-yunque",
    title="Cofradía del Yunque",
    publisher="Ediciones Órbita",
    sections=(
        Section(
            "1. OBJETIVO DEL JUEGO",
            (
                "Cofradía del Yunque es un juego de cartas para 2 a 4 herreros que "
                "compiten por el título de Maestro de la Cofradía. La partida se "
                "reparte en cinco hornadas.",
                "Gana quien acumule más Marcas de Maestría. El empate se resuelve a "
                "favor de quien tenga más Temple acumulado y, si persiste, a favor "
                "del jugador situado a la izquierda del último en forjar.",
            ),
        ),
        Section(
            "2. PREPARACIÓN",
            (
                "Cada jugador recibe un tablero de fragua, 3 Lingotes, 2 Carbón y "
                "una carta de Técnica inicial elegida entre dos que se le reparten.",
                "Baraja el mazo de Piezas y revela 5 cartas en la vitrina central. "
                "Estas son las piezas que pueden encargarse durante la primera hornada.",
                "El Cristal se coloca en una reserva aparte. Es un material escaso "
                "que nunca se reparte en la preparación.",
            ),
        ),
        Section(
            "3. ESTRUCTURA DE LA HORNADA",
            (
                "Una hornada consta de tres fases: fase de fragua, fase de comercio "
                "y fase de temple, siempre en ese orden.",
                "En la fase de fragua, cada jugador juega una carta de Técnica boca "
                "abajo y todas se revelan a la vez. Las Técnicas se resuelven de "
                "menor a mayor coste de Carbón.",
                "Un jugador puede tener como máximo 5 cartas de Técnica en la mano. "
                "Al final de la fase de fragua descarta hasta ese límite si lo supera.",
            ),
        ),
        Section(
            "4. FASE DE COMERCIO",
            (
                "La fase de comercio de la Cofradía es exclusivamente con el banco. "
                "Los jugadores NO pueden intercambiar recursos, cartas ni favores "
                "entre sí en ningún momento de la partida.",
                "Cambiar con el banco cuesta 3 unidades de un recurso por 1 unidad "
                "de otro. La única excepción es el Cristal, que nunca se compra ni "
                "se vende: solo se obtiene forjando.",
                "Un jugador puede repetir el cambio con el banco cuantas veces "
                "quiera mientras le queden recursos con los que hacerlo.",
            ),
        ),
        Section(
            "5. FORJAR PIEZAS",
            (
                "Forjar una pieza exige entregar los Lingotes y el Carbón impresos "
                "en la carta. La pieza forjada pasa al taller del jugador y otorga "
                "sus Marcas de Maestría al final de la partida.",
                "Cada pieza forjada genera además 1 Temple. El Temple no es un "
                "recurso gastable: es una medida de reputación que solo sirve para "
                "desempatar y para activar ciertas Técnicas.",
                "Una pieza que quede en la vitrina al final de la hornada se retira y "
                "se sustituye por otra nueva del mazo.",
            ),
        ),
        Section(
            "6. EL CRISTAL",
            (
                "El Cristal se obtiene únicamente forjando piezas marcadas con el "
                "símbolo del prisma. Cada una de ellas entrega 1 Cristal de la "
                "reserva al jugador que la forja.",
                "El Cristal no otorga ningún punto por sí mismo al final de la "
                "partida. Su valor es que permite pagar el coste de cualquier "
                "Técnica sustituyendo a un Lingote o a un Carbón, uno por uno.",
                "Un jugador no puede acumular más de 3 Cristales. Si tuviera que "
                "recibir un cuarto, lo devuelve a la reserva sin compensación.",
            ),
        ),
        Section(
            "7. CIERRE DE LA COFRADÍA",
            (
                "La Cofradía cierra sus puertas cuando se completa la quinta "
                "hornada, y con ella se detiene toda actividad en las fraguas. "
                "También cierra antes de tiempo si la vitrina se queda sin piezas "
                "que reponer, en cuyo caso se concluye la hornada en curso.",
                "Se hace entonces el recuento: las Marcas de Maestría de las piezas "
                "del taller, 1 marca adicional por cada 3 Lingotes sin usar y las "
                "marcas impresas en las Técnicas que sigan en la mano.",
                "El Carbón, el Temple y el Cristal sobrantes no se convierten en "
                "marcas. Quien reúna más Marcas de Maestría recibe el título.",
            ),
        ),
    ),
)
