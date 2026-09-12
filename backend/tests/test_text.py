"""Tests de la reconstrucción del texto extraído del PDF.

pypdf emite un salto de línea por cada línea impresa, sin distinguir el corte a
mitad de frase del final de párrafo. Todo lo que hay aquí protege esa
reconstrucción, que es de lo que depende la calidad del troceado.
"""

from app.core.text import is_heading, normalize, split_sentences


class TestIsHeading:
    def test_acepta_epigrafe_numerado(self):
        assert is_heading("1. OBJETIVO DEL JUEGO")

    def test_acepta_numeracion_de_dos_niveles(self):
        assert is_heading("3.2 Fase de construcción")

    def test_acepta_numeracion_con_parentesis(self):
        assert is_heading("4) Contratos")

    def test_acepta_rotulo_en_mayusculas(self):
        assert is_heading("FIN DE LA PARTIDA")

    def test_rechaza_prosa_que_acaba_en_punto(self):
        assert not is_heading("El jugador roba dos cartas de recurso.")

    def test_rechaza_linea_corta_de_prosa_partida(self):
        # Falso positivo clásico: una línea envuelta a mitad de párrafo que
        # empieza en mayúscula por casualidad.
        assert not is_heading("Puerto Lunar es un juego de 2 a 4")

    def test_rechaza_linea_demasiado_larga(self):
        assert not is_heading("PALABRA " * 20)

    def test_el_punto_de_la_numeracion_no_cuenta_como_fin_de_frase(self):
        # "1." parecía cerrar una frase y descartaba el epígrafe entero.
        assert is_heading("2. PREPARACIÓN")


class TestNormalize:
    def test_une_la_linea_partida_a_mitad_de_frase(self):
        assert normalize("el jugador\nroba") == "el jugador roba"

    def test_une_palabra_partida_por_guion(self):
        assert normalize("coloni-\nzar") == "colonizar"

    def test_separa_el_parrafo_tras_un_punto(self):
        assert normalize("Fin del ciclo.\nGana quien más tenga.") == (
            "Fin del ciclo.\n\nGana quien más tenga."
        )

    def test_el_epigrafe_no_se_pega_al_parrafo_siguiente(self):
        salida = normalize("2. PREPARACIÓN\nColoca el tablero en la mesa.")
        assert salida == "2. PREPARACIÓN\n\nColoca el tablero en la mesa."

    def test_el_epigrafe_no_absorbe_el_parrafo_anterior(self):
        salida = normalize("Compiten por ser el mejor\n3. EL CICLO")
        assert salida == "Compiten por ser el mejor\n\n3. EL CICLO"

    def test_la_linea_en_blanco_corta_aunque_la_frase_siga(self):
        assert normalize("uno\n\n\n\ndos") == "uno\n\ndos"

    def test_la_vineta_empieza_elemento_nuevo(self):
        assert normalize("Puedes hacer dos cosas\n- Comerciar") == (
            "Puedes hacer dos cosas\n\n- Comerciar"
        )


class TestSplitSentences:
    def test_no_toca_un_texto_por_debajo_del_limite(self):
        assert split_sentences("Una frase corta.", 100) == ["Una frase corta."]

    def test_parte_por_frases_respetando_el_limite(self):
        texto = "Frase una. Frase dos. Frase tres. Frase cuatro."
        piezas = split_sentences(texto, 25)
        assert len(piezas) > 1
        assert all(len(p) <= 25 for p in piezas)

    def test_no_pierde_contenido_al_partir(self):
        texto = "Alfa uno. Beta dos. Gamma tres."
        assert "".join(split_sentences(texto, 15)).replace(" ", "") == texto.replace(" ", "")
