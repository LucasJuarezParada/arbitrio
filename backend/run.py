"""Servidor de desarrollo.

Existe como entrypoint propio por un detalle de Windows: psycopg en modo async
no funciona sobre el ProactorEventLoop, y uvicorn no elige el bucle segun la
politica global de asyncio, sino pasandole un `loop_factory` explicito a
asyncio.run. En win32 esa factoria devuelve ProactorEventLoop, asi que fijar
asyncio.set_event_loop_policy(...) no sirve de nada: hay que construir el bucle
nosotros.

Curiosamente uvicorn SI usa SelectorEventLoop cuando arranca un subproceso, que
es lo que hace --reload. Por eso ese camino se delega en uvicorn tal cual.

En Linux y macOS esto equivale a lanzar `uvicorn app.main:app`.
"""

import argparse
import asyncio
import sys

import uvicorn


def _serve_with_selector_loop(config: uvicorn.Config) -> None:
    """Arranca el servidor sobre un SelectorEventLoop explicito."""
    server = uvicorn.Server(config)
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        runner.run(server.serve())


def main() -> None:
    parser = argparse.ArgumentParser(description="Arranca la API de Meeple RAG")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reload", action="store_true", help="Recarga en caliente")
    args = parser.parse_args()

    needs_manual_loop = sys.platform == "win32" and not args.reload
    if needs_manual_loop:
        config = uvicorn.Config("app.main:app", host=args.host, port=args.port)
        _serve_with_selector_loop(config)
    else:
        uvicorn.run("app.main:app", host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
