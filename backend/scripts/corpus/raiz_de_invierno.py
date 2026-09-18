"""Raíz de Invierno — colocación de trabajadores en un bosque.

Comparte con Puerto Lunar el vocabulario estructural (fase de mantenimiento,
ficha de Primer Jugador, pasar) pero resuelve cada una de esas reglas de forma
distinta a propósito: el Primer Jugador rota hacia la derecha, el mantenimiento
no cuesta recursos y pasar da una recompensa en vez de cerrar el turno sin más.
Esas divergencias son las que convierten una pregunta genérica —"¿a quién pasa
la ficha de Primer Jugador?"— en una prueba real de si la recuperación acierta
el juego, y no solo el tema.
"""

from scripts.corpus.model import Rulebook, Section

RULEBOOK = Rulebook(
    slug="raiz-de-invierno",
    title="Raíz de Invierno",
    publisher="Molino Verde",
    sections=(
        Section(
            "1. OBJETIVO DEL JUEGO",
            (
                "Raíz de Invierno es un juego de 1 a 5 jugadores que cuidan de un "
                "bosque durante un año completo. La partida dura doce rondas "
                "agrupadas en cuatro estaciones de tres rondas cada una.",
                "Gana quien reúna más Puntos de Bosque al final del invierno. En "
                "caso de empate, gana el jugador con más Semillas sin plantar. Si el "
                "empate continúa, los jugadores empatados comparten la victoria.",
            ),
        ),
        Section(
            "2. PREPARACIÓN",
            (
                "Despliega el tapete del claro en el centro de la mesa. Cada jugador "
                "toma 3 trabajadores de su color, 2 Savia y 1 Musgo.",
                "Forma el mazo de Augurios barajando las cuarenta cartas y reparte 3 "
                "a cada jugador, que las conserva en secreto durante toda la partida.",
                "La ficha de Primer Jugador se entrega al jugador que haya visto un "
                "árbol más recientemente. Coloca el marcador de estación en Primavera.",
            ),
        ),
        Section(
            "3. ESTRUCTURA DE LA RONDA",
            (
                "Cada ronda se resuelve en dos fases y en este orden: fase de "
                "trabajo y fase de mantenimiento. Raíz de Invierno no tiene fase de "
                "comercio: los jugadores nunca intercambian recursos entre sí.",
                "En la fase de trabajo, comenzando por el Primer Jugador y siguiendo "
                "en el sentido contrario a las agujas del reloj, cada jugador coloca "
                "un trabajador en un claro libre y resuelve su efecto.",
                "Un jugador que pase recupera inmediatamente 1 Savia como "
                "compensación y queda fuera de la ronda. A diferencia de otros "
                "juegos, pasar aquí es una jugada rentable y no un último recurso.",
            ),
        ),
        Section(
            "4. RECURSOS Y PLANTACIÓN",
            (
                "Hay tres recursos: Savia, Musgo y Semillas. La Savia se gasta para "
                "activar claros, el Musgo protege del frío y las Semillas se "
                "convierten en árboles al plantarlas.",
                "Plantar cuesta 1 Semilla y 2 Savia, y solo puede hacerse en un claro "
                "donde el jugador tenga ya un trabajador. Cada árbol plantado vale 3 "
                "Puntos de Bosque al final de la partida.",
                "Ningún jugador puede almacenar más de 8 unidades de un mismo "
                "recurso. El excedente se devuelve a la reserva general en cuanto se "
                "supera el límite.",
            ),
        ),
        Section(
            "5. FASE DE MANTENIMIENTO",
            (
                "La fase de mantenimiento de Raíz de Invierno no cuesta recursos: "
                "ningún jugador paga nada por sus trabajadores. Simplemente los "
                "recupera todos del tapete y los devuelve a su reserva personal.",
                "Después, cada jugador con más de 5 cartas de Augurio en la mano "
                "descarta hasta quedarse con 5 exactamente.",
                "Por último, la ficha de Primer Jugador pasa al jugador de la "
                "derecha y avanza el marcador de ronda. Al terminar la tercera ronda "
                "de una estación, avanza también el marcador de estación.",
            ),
        ),
        Section(
            "6. EL INVIERNO",
            (
                "Durante las tres rondas de la estación de Invierno, cada jugador "
                "debe pagar 1 Musgo al comienzo de la fase de trabajo. Quien no pueda "
                "pagarlo pierde 2 Puntos de Bosque y no coloca trabajadores esa ronda.",
                "Los claros del borde del tapete quedan cerrados en Invierno y no "
                "admiten trabajadores. Los árboles ya plantados no se ven afectados.",
            ),
        ),
        Section(
            "7. FIN DE LA PARTIDA",
            (
                "La partida termina al completar la tercera ronda de la estación de "
                "Invierno, es decir, la duodécima ronda. No hay ronda de desempate.",
                "Cada jugador suma: 3 Puntos de Bosque por árbol plantado, 1 punto "
                "por cada 2 Musgo en su reserva y los puntos impresos en los Augurios "
                "que cumpla. La Savia sobrante no otorga puntos.",
                "Los Augurios se revelan todos a la vez al terminar el recuento de "
                "árboles. Un Augurio que no se cumpla no resta puntos.",
            ),
        ),
    ),
)
