# Imagem do front (Next.js) + pipeline Python (plano/), para o Easypanel na VPS ARM.
# Spec: docs/superpowers/specs/2026-12-02-front-nextjs-design.md ("Exigências para o passo 6").
# Python: só biblioteca padrão (README). Debian bookworm traz Python 3.11.

FROM node:22-bookworm-slim AS build
WORKDIR /app/web
ENV NEXT_TELEMETRY_DISABLED=1
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM node:22-bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 \
 && rm -rf /var/lib/apt/lists/*

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000 \
    APP_RAIZ=/app \
    PYTHON=python3 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY plano/ ./plano/
COPY schemas/ ./schemas/
COPY --from=build /app/web/.next/standalone ./web/
COPY --from=build /app/web/.next/static ./web/.next/static

# app_commit (CLAUDE.md §7): gravado só se o build receber o SHA; sem ele o log fica com app_commit nulo.
ARG GIT_SHA=""
RUN if [ -n "$GIT_SHA" ]; then printf '%s\n' "$GIT_SHA" > /app/VERSION; fi

WORKDIR /app/web
EXPOSE 3000
CMD ["node", "server.js"]
