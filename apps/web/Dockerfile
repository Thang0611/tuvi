FROM node:24.19.0-bookworm-slim@sha256:a9f5f7c91a432850b2a8a7797adf5eadb6c733ceed61167806cee7ea7fbc29df AS dependencies
WORKDIR /home/node
USER node
COPY --chown=node:node package.json package-lock.json ./
COPY --chown=node:node apps/web/package.json ./apps/web/
RUN npm ci --workspace=apps/web --ignore-scripts --strict-peer-deps --engine-strict --no-audit --no-fund
COPY --chown=node:node apps/web/tsconfig.json apps/web/tsconfig.test.json apps/web/eslint.config.mjs ./apps/web/
COPY --chown=node:node apps/web/lib/ ./apps/web/lib/
COPY --chown=node:node contracts/examples/ ./contracts/examples/
