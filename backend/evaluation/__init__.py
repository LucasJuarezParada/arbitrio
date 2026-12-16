"""Evaluación de la recuperación del RAG.

Existe para poder responder con números a la única pregunta que importa de una
búsqueda híbrida: si fusionar dos recuperadores compensa la complejidad que
añade frente a usar solo uno. Mide la misma función SQL que sirve la API, sobre
el corpus realmente ingestado, con un conjunto de preguntas anotado a mano.
"""
