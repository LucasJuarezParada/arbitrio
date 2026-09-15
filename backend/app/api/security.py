"""Control de acceso: token de administrador y tope de consultas."""

from math import ceil
from secrets import compare_digest
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status

from app.config import Settings, get_settings

ADMIN_HEADER = "X-Admin-Token"


def require_admin(
    settings: Annotated[Settings, Depends(get_settings)],
    x_admin_token: Annotated[str | None, Header(alias=ADMIN_HEADER)] = None,
) -> None:
    """Exige el token de administrador si la instancia lo tiene configurado.

    Sin `ADMIN_TOKEN` en el entorno no hay nada que comprobar: es el caso del
    desarrollo local, donde pedir una cabecera solo estorba. Con token, ingesta
    y borrado quedan cerrados y la instancia pública se comporta como una demo
    de solo lectura.
    """
    if not settings.writes_protected:
        return

    # compare_digest en vez de `==`: el tiempo de una comparación de cadenas
    # depende del prefijo coincidente y filtra el token carácter a carácter.
    # Se comparan bytes porque la versión de str exige ASCII puro y una cabecera
    # con un acento haría saltar un TypeError — un 500 en vez de un 401.
    if x_admin_token is None or not compare_digest(
        x_admin_token.encode("utf-8"), settings.admin_token.encode("utf-8")
    ):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Esta instancia es de solo lectura: falta un token de administrador válido.",
        )


AdminDep = Depends(require_admin)


def client_key(request: Request) -> str:
    """Identifica al cliente para contarle las consultas.

    Se prefiere la primera entrada de `X-Forwarded-For` porque detras del proxy
    de Render `request.client.host` es la direccion del propio proxy, igual para
    todo el mundo: contar por ahi meteria a todos los visitantes en el mismo
    cubo. La cabecera es falsificable, asi que esto acota el uso accidental o
    perezoso, no a un atacante decidido; para eso haria falta un WAF delante.
    """
    reenviado = request.headers.get("X-Forwarded-For", "")
    if reenviado:
        primero = reenviado.split(",")[0].strip()
        if primero:
            return primero
    return request.client.host if request.client else "desconocido"


def enforce_rate_limit(request: Request) -> None:
    """Rechaza con 429 al cliente que se pasa del tope de consultas."""
    limitador = getattr(request.app.state, "rate_limiter", None)
    if limitador is None:
        return

    espera = limitador.check(client_key(request))
    if espera is None:
        return

    segundos = max(1, ceil(espera))
    raise HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        f"Demasiadas consultas seguidas. Vuelve a intentarlo en {segundos} s.",
        headers={"Retry-After": str(segundos)},
    )


RateLimitDep = Depends(enforce_rate_limit)
