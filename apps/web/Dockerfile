FROM node:24.19.0-bookworm-slim@sha256:a9f5f7c91a432850b2a8a7797adf5eadb6c733ceed61167806cee7ea7fbc29df AS dependencies
WORKDIR /home/node
USER node
COPY --chown=node:node package.json package-lock.json ./
COPY --chown=node:node apps/web/package.json ./apps/web/
RUN npm ci --workspace=apps/web --ignore-scripts --strict-peer-deps --engine-strict --no-audit --no-fund
COPY --chown=node:node apps/web/tsconfig.json apps/web/tsconfig.test.json apps/web/eslint.config.mjs ./apps/web/
COPY --chown=node:node apps/web/lib/ ./apps/web/lib/
COPY --chown=node:node contracts/examples/ ./contracts/examples/

FROM dependencies AS build
ARG NEXT_PUBLIC_ACCOUNTS_ENABLED=0
ARG NEXT_PUBLIC_ADMIN_ENABLED=0
ARG NEXT_PUBLIC_CHART_PERIODS_ENABLED=1
ARG NEXT_PUBLIC_CHART_EXPORT_ENABLED=1
ENV NEXT_TELEMETRY_DISABLED=1
COPY --chown=node:node apps/web/next.config.mjs ./apps/web/
COPY --chown=node:node apps/web/app/ ./apps/web/app/
RUN npm run build -w apps/web

FROM node:24.19.0-bookworm-slim@sha256:a9f5f7c91a432850b2a8a7797adf5eadb6c733ceed61167806cee7ea7fbc29df AS runtime
WORKDIR /home/node
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
USER node
COPY --chown=node:node --from=build /home/node/apps/web/.next/standalone/ ./
COPY --chown=node:node --from=build /home/node/apps/web/.next/static/ ./apps/web/.next/static/
EXPOSE 3000
CMD ["node", "apps/web/server.js"]
