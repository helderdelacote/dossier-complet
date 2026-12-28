FROM ghcr.io/astral-sh/uv:0.13.15-python3.14-trixie-slim

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1

# Les dépendances d'abord : cette couche ne change pas quand seul le code change.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-install-project
COPY src ./src
RUN uv sync --locked --no-editable

# Un utilisateur sans droits, qui ne peut écrire que dans /donnees.
RUN useradd --uid 10001 --no-create-home app && mkdir /donnees && chown app /donnees
USER app
ENV PATH=/app/.venv/bin:$PATH BASE_SQLITE=/donnees/dossier-complet.db
VOLUME /donnees
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
  CMD ["python", "-c", "import socket; socket.create_connection(('127.0.0.1', 8000), 2).close()"]
CMD ["dossier-complet", "serveur", "--transport", "http", "--hote", "0.0.0.0"]
