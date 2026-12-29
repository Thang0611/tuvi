FROM node:24.19.0-bookworm-slim AS dependencies
WORKDIR /home/node
USER node
COPY --chown=node:node package.json package-lock.json ./
COPY --chown=node:node apps/web/package.json ./apps/web/
RUN npm ci --workspace=apps/web --ignore-scripts --strict-peer-deps --engine-strict --no-audit --no-fund
COPY --chown=node:node apps/web/tsconfig.json apps/web/tsconfig.test.json apps/web/eslint.config.mjs ./apps/web/
COPY --chown=node:node apps/web/lib/ ./apps/web/lib/
COPY --chown=node:node contracts/examples/ ./contracts/examples/
