"""Tests del troceado: es donde se decide la calidad de la recuperación."""

from app.core.chunking import chunk_pages
from app.core.pdf import Page


def _pagina(numero: int, *parrafos: str) -> Page:
    return Page(number=numero, text="\n\n".join(parrafos))


class TestChunkPages:
    def test_asigna_la_seccion_vigente_a_cada_fragmento(self):
        paginas = [_pagina(1, "COMERCIO", "Puedes cambiar recursos. " * 40)]
        chunks = chunk_pages(paginas, target_chars=300, overlap_chars=0)
        assert chunks
        assert all(c.section == "COMERCIO" for c in chunks)

    def test_un_epigrafe_nuevo_cambia_la_seccion(self):
        paginas = [
            _pagina(1, "1. COMERCIO", "Cambias recursos. " * 60, "2. MANTENIMIENTO",
                    "Pagas un credito. " * 60)
        ]
        chunks = chunk_pages(paginas, target_chars=600, overlap_chars=0)
        secciones = {c.section for c in chunks}
        assert "1. COMERCIO" in secciones
        assert "2. MANTENIMIENTO" in secciones

    def test_registra_el_rango_de_paginas_recorrido(self):
        paginas = [
            _pagina(4, "Texto de la cuatro. " * 30),
            _pagina(5, "Texto de la cinco. " * 30),
        ]
        chunks = chunk_pages(paginas, target_chars=2000, overlap_chars=0)
        assert chunks[0].page_start == 4
        assert chunks[0].page_end == 5

    def test_los_ordinales_son_consecutivos_desde_cero(self):
        paginas = [_pagina(1, "Una regla cualquiera. " * 200)]
        chunks = chunk_pages(paginas, target_chars=400, overlap_chars=50)
        assert [c.ordinal for c in chunks] == list(range(len(chunks)))

    def test_ningun_fragmento_desborda_mucho_el_objetivo(self):
        paginas = [_pagina(1, "Una frase de regla bastante larga. " * 200)]
        chunks = chunk_pages(paginas, target_chars=500, overlap_chars=0)
        # Se permite pasarse por el ultimo bloque anadido, no por mas.
        assert all(len(c.content) < 1000 for c in chunks)

    def test_el_solape_repite_texto_entre_fragmentos_contiguos(self):
        paginas = [_pagina(1, "Primera frase. Segunda frase. Tercera frase. " * 40)]
        chunks = chunk_pages(paginas, target_chars=300, overlap_chars=120)
        assert len(chunks) > 1
        solapan = sum(
            1
            for anterior, siguiente in zip(chunks, chunks[1:], strict=False)
            if siguiente.content[:40] in anterior.content
        )
        assert solapan > 0

    def test_descarta_fragmentos_residuales_muy_cortos(self):
        assert chunk_pages([_pagina(1, "Corto.")], target_chars=1200) == []

    def test_sin_paginas_no_hay_fragmentos(self):
        assert chunk_pages([]) == []

    def test_el_fragmento_se_etiqueta_con_la_seccion_en_la_que_empieza(self):
        # Si una seccion nueva arranca a mitad de fragmento, la etiqueta debe
        # seguir siendo la seccion de apertura, no la ultima vista.
        paginas = [
            _pagina(1, "1. OBJETIVO", "Gana quien mas prestigio tenga.",
                    "2. PREPARACION", "Coloca el tablero en la mesa.")
        ]
        chunks = chunk_pages(paginas, target_chars=5000, overlap_chars=0)
        assert len(chunks) == 1
        assert chunks[0].section == "1. OBJETIVO"

    def test_el_primer_epigrafe_reclama_la_seccion_aunque_haya_texto_antes(self):
        # El titulo del documento no es un epigrafe, pero no debe dejar al
        # primer fragmento sin etiquetar.
        paginas = [_pagina(1, "Reglamento de Puerto Lunar", "1. OBJETIVO", "Gana el mejor.")]
        chunks = chunk_pages(paginas, target_chars=5000, overlap_chars=0)
        assert chunks[0].section == "1. OBJETIVO"
