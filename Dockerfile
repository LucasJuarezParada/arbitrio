# Imagen única: compila el frontend y lo sirve desde la propia API.
#
# El frontend llama a rutas relativas (/api/...), así que servirlo desde el
# mismo origen que la API hace innecesarios tanto CORS como una variable con la
# URL del backend. En producción ocupa el lugar que en desarrollo ocupa el
# proxy de Vite.

# --------------------------------------------------------------------------
# 1. Build del frontend
# --------------------------------------------------------------------------
FROM node:20-alpine AS frontend

WORKDIR /build

# Las dependencias se copian solas para que Docker reutilice la capa mientras
# package-lock.json no cambie, que es casi siempre.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# --------------------------------------------------------------------------
# 2. Runtime
# --------------------------------------------------------------------------
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY backend/pyproject.toml backend/run.py ./
COPY backend/app ./app

# Instalación editable: deja el paquete en /app/app en lugar de copiarlo a
# site-packages. Importa porque main.py localiza el frontend relativo a su
# propio fichero, y desde site-packages ese cálculo apuntaría a otro sitio.
RUN pip install --no-cache-dir -e .

COPY --from=frontend /build/dist ./static

# Un proceso que solo lee PDFs y habla con Postgres no necesita ser root.
# /app se queda de root: el usuario que ejecuta puede leer su codigo pero no
# reescribirlo, asi que una ejecucion remota de codigo no tendria donde
# persistir dentro del contenedor. Nada necesita escribir en disco — los PDFs
# se procesan en memoria y PYTHONDONTWRITEBYTECODE evita los .pyc.
RUN useradd --create-home --uid 10001 arbitrio
USER arbitrio

EXPOSE 8000

# Render inyecta $PORT; en local vale el 8000 de siempre. run.py equivale a
# lanzar uvicorn: su rodeo con el bucle de eventos es solo para Windows.
CMD ["sh", "-c", "python run.py --host 0.0.0.0 --port ${PORT:-8000}"]
