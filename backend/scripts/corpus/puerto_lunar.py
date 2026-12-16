"""Puerto Lunar — comercio en una colonia lunar.

Juego de colocación de naves. Es el reglamento original del repositorio; los
otros tres se escribieron después, alrededor de él, para que compartan
terminología y la recuperación tenga que distinguir de verdad entre juegos.
"""

from scripts.corpus.model import Rulebook, Section

RULEBOOK = Rulebook(
    slug="puerto-lunar",
    title="Puerto Lunar",
    publisher="Ediciones Órbita",
    sections=(
        Section(
            "1. OBJETIVO DEL JUEGO",
            (
                "Puerto Lunar es un juego de 2 a 4 jugadores que compiten por "
                "convertirse en el mejor comerciante de la colonia. La partida se "
                "desarrolla a lo largo de ocho rondas, llamadas ciclos.",
                "Gana el jugador que acumule más Puntos de Prestigio al terminar el "
                "octavo ciclo. En caso de empate, gana el jugador con más Cristal en "
                "su reserva. Si el empate persiste, gana el jugador que antes pasó "
                "en el último ciclo.",
            ),
        ),
        Section(
            "2. PREPARACIÓN",
            (
                "Coloca el tablero en el centro de la mesa. Cada jugador elige un "
                "color y toma sus 5 naves, su ficha de prestigio y 3 Créditos.",
                "Baraja las cartas de Contrato y reparte 2 a cada jugador. Cada "
                "jugador descarta 1 de ellas, de modo que todos empiezan con una "
                "única carta de Contrato en la mano.",
                "Coloca 4 cartas de Contrato boca arriba junto al tablero. Este es "
                "el mercado. El jugador más joven recibe la ficha de Primer Jugador.",
            ),
        ),
        Section(
            "3. ESTRUCTURA DEL CICLO",
            (
                "Cada ciclo consta de tres fases que se resuelven en orden: fase de "
                "acciones, fase de comercio y fase de mantenimiento.",
                "Durante la fase de acciones, empezando por el Primer Jugador y "
                "siguiendo en el sentido de las agujas del reloj, cada jugador "
                "coloca una de sus naves en un espacio libre del tablero y ejecuta "
                "la acción correspondiente. Se continúa dando turnos hasta que todos "
                "los jugadores hayan pasado.",
                "Un jugador puede pasar en cualquier momento de su turno, incluso si "
                "aún le quedan naves disponibles. Una vez que un jugador pasa, no "
                "vuelve a actuar durante esa fase de acciones.",
            ),
        ),
        Section(
            "4. FASE DE COMERCIO",
            (
                "En la fase de comercio los jugadores pueden intercambiar recursos "
                "entre sí libremente, en cualquier proporción acordada. Los Puntos "
                "de Prestigio NO se pueden intercambiar bajo ninguna circunstancia.",
                "Las cartas de Contrato sí pueden intercambiarse, pero solo boca "
                "arriba: el receptor debe poder leer el contrato antes de aceptar el "
                "trato. No se permiten acuerdos sobre acciones futuras: todo "
                "intercambio debe resolverse de inmediato.",
                "Un jugador puede vender 2 unidades de cualquier recurso al banco a "
                "cambio de 1 Crédito. Esta operación puede repetirse tantas veces "
                "como se desee durante la fase de comercio.",
            ),
        ),
        Section(
            "5. FASE DE MANTENIMIENTO",
            (
                "Cada jugador paga 1 Crédito por cada dos naves que tenga colocadas "
                "en el tablero, redondeando hacia arriba. Un jugador que no pueda "
                "pagar debe retirar naves del tablero hasta poder hacerlo.",
                "A continuación, todos los jugadores recuperan sus naves. Se "
                "descartan las cartas de Contrato del mercado que no se hayan "
                "reclamado y se reponen 4 nuevas desde el mazo.",
                "Por último, la ficha de Primer Jugador pasa al jugador de la "
                "izquierda y comienza el siguiente ciclo.",
            ),
        ),
        Section(
            "6. CONTRATOS",
            (
                "Para reclamar un contrato, el jugador debe entregar exactamente los "
                "recursos indicados en la carta durante su turno de la fase de "
                "acciones. Reclamar un contrato no consume ninguna nave.",
                "Un jugador puede tener como máximo 3 cartas de Contrato sin "
                "reclamar en la mano. Si al recibir una carta superara ese límite, "
                "debe descartar inmediatamente hasta quedarse con 3.",
                "Los contratos reclamados se colocan boca arriba delante del jugador "
                "y otorgan sus Puntos de Prestigio al final de la partida. Un "
                "contrato reclamado ya no puede intercambiarse.",
            ),
        ),
        Section(
            "7. FIN DE LA PARTIDA",
            (
                "La partida termina inmediatamente después de la fase de "
                "mantenimiento del octavo ciclo. No se juega un ciclo adicional.",
                "Cada jugador suma: los Puntos de Prestigio de sus contratos "
                "reclamados, 1 punto por cada 3 Créditos restantes y 2 puntos por "
                "cada Cristal en su reserva.",
                "Los recursos que no sean Cristal no otorgan puntos al final de la "
                "partida. El jugador con más Puntos de Prestigio gana. Los empates "
                "se resuelven según se indica en la sección 1.",
            ),
        ),
    ),
)
