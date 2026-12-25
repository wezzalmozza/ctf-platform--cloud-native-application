FROM node:24-alpine
ENV NODE_ENV=production
WORKDIR /srv
COPY package.json package-lock.json ./
RUN npm ci && npm cache clean --force
COPY server.js bot.js ./
USER 10001
EXPOSE 8080
CMD ["node", "server.js"]
