# finbot (Cloud Run service). Build context: finbot/
FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json tsconfig.json ./
RUN npm ci
COPY src ./src
COPY test ./test
RUN npm test && npm prune --omit=dev

FROM node:22-slim
ENV NODE_ENV=production
WORKDIR /app
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist/src ./dist/src
COPY package.json ./
USER node
ARG GIT_SHA=""
ENV GIT_SHA=${GIT_SHA}
CMD ["node", "dist/src/server.js"]
