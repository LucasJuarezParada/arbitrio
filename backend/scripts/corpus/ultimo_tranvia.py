"""El Último Tranvía — construcción de líneas urbanas.

Aporta al corpus dos cosas que los otros reglamentos no tienen: nombres propios
(la Línea Malva, la Cochera Norte, el Depósito de Sauces) y cifras exactas
repartidas por el texto. Son el terreno donde la búsqueda léxica gana a la
semántica, igual que las preguntas parafraseadas son el terreno contrario: el
corpus está escrito para que ninguno de los dos recuperadores baste por sí solo.

El límite de 3 cartas en la mano coincide a propósito con el de Puerto Lunar,
para que "¿cuántas cartas puedo tener en la mano?" no se pueda responder bien
sin identificar antes de qué juego se habla.
"""

from scripts.corpus.model import Rulebook, Section

RULEBOOK = Rulebook(
    slug="el-ultimo-tranvia",
    title="El Último Tranvía",
    publisher="Cartonaje Municipal",
    sections=(
        Section(
            "1. OBJETIVO DEL JUEGO",
            (
                "El Último Tranvía es un juego de 2 a 4 jugadores que dirigen "
                "compañías de tranvías en una ciudad de principios de siglo. La "
                "partida se juega a lo largo de seis jornadas.",
                "Gana el jugador con más Puntos de Línea al cerrar la sexta jornada. "
                "El desempate lo decide quién transporte más Pasajeros; si sigue "
                "habiendo empate, gana quien conserve más Billetes.",
            ),
        ),
        Section(
            "2. PREPARACIÓN",
            (
                "Monta el plano de la ciudad uniendo los cuatro cuadrantes. Cada "
                "jugador recibe 6 Raíles de su color, 4 Billetes y 1 carta de Encargo.",
                "Coloca el tranvía neutral en la Cochera Norte. Este tranvía no "
                "pertenece a nadie y se mueve según las cartas de Horario.",
                "El Depósito de Sauces empieza siempre cerrado y solo abre cuando "
                "algún jugador completa su tercera parada.",
            ),
        ),
        Section(
            "3. ESTRUCTURA DE LA JORNADA",
            (
                "Cada jornada tiene tres partes: reparto de Horarios, turnos de los "
                "jugadores y recaudación. No existe fase de mantenimiento en El "
                "Último Tranvía.",
                "En su turno, un jugador realiza exactamente dos acciones de esta "
                "lista: tender un Raíl, mover su tranvía, recoger Pasajeros o "
                "reclamar un Encargo. Puede repetir la misma acción dos veces.",
                "Tender un Raíl cuesta 2 Billetes si conecta con la red propia y 4 "
                "Billetes si empieza una red nueva.",
            ),
        ),
        Section(
            "4. LA LÍNEA MALVA",
            (
                "La Línea Malva es el trazado central del plano y solo puede "
                "recorrerla un jugador por jornada. El primero que tienda un Raíl "
                "sobre ella la reserva hasta el final de esa jornada.",
                "Recorrer la Línea Malva entera de punta a punta otorga 5 Puntos de "
                "Línea inmediatos y 2 Billetes. Solo puede cobrarse una vez por "
                "partida y por jugador.",
                "Si dos jugadores reclaman la Línea Malva en la misma jornada, la "
                "conserva quien tenga menos Puntos de Línea en ese momento.",
            ),
        ),
        Section(
            "5. PASAJEROS Y RECAUDACIÓN",
            (
                "Recoger Pasajeros exige que el tranvía del jugador esté en una "
                "parada con fichas de Pasajero disponibles. Se toman hasta 3 "
                "Pasajeros por acción, nunca más.",
                "Durante la recaudación, cada jugador cobra 1 Billete por cada "
                "Pasajero que haya dejado en su destino correcto durante la jornada. "
                "Un Pasajero en destino incorrecto no paga nada y vuelve a la reserva.",
                "Ningún jugador puede llevar más de 6 Pasajeros a bordo a la vez. El "
                "exceso se descarta al final de su turno.",
            ),
        ),
        Section(
            "6. ENCARGOS",
            (
                "Un jugador puede tener como máximo 3 cartas de Encargo sin cumplir "
                "en la mano. Al recibir una carta que supere ese límite, descarta "
                "inmediatamente hasta quedarse con 3.",
                "Reclamar un Encargo consume una de las dos acciones del turno y "
                "exige tener tendida la ruta que la carta describe. Los Encargos "
                "cumplidos se colocan boca arriba y ya no pueden intercambiarse.",
                "Los jugadores no pueden intercambiar Billetes ni Pasajeros en "
                "ningún momento. El único trato permitido es ceder un Encargo sin "
                "cumplir a cambio de nada, y solo durante la recaudación.",
            ),
        ),
        Section(
            "7. FIN DE LA PARTIDA",
            (
                "La partida acaba tras la recaudación de la sexta jornada. Si el "
                "mazo de Horarios se agota antes, la partida termina igualmente al "
                "cerrar la jornada en curso.",
                "Cada jugador suma: los Puntos de Línea impresos en sus Encargos "
                "cumplidos, 1 punto por cada 2 Billetes restantes y 2 puntos por cada "
                "parada de su red conectada a la Cochera Norte.",
                "Los Raíles sin conectar a ninguna parada no otorgan puntos y se "
                "retiran antes del recuento.",
            ),
        ),
    ),
)
