FROM node:24-alpine

WORKDIR /app

COPY package*.json ./
RUN npm ci --omit=dev

COPY src ./src
RUN mkdir -p /app/data

ENV PORT=5000
EXPOSE 5000

CMD ["node", "src/index.js"]
