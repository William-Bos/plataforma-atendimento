FROM node:22-bookworm-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY *.js ./
RUN install -d -m 0700 -o node -g node /sessao
USER node
CMD ["node", "servidor.js"]
