FROM node:22-alpine AS frontend
WORKDIR /src
COPY package*.json ./
RUN npm ci
COPY index.html vite.config.js ./
COPY ui/ ui/
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY planner/ planner/
COPY --from=frontend /src/dist/ dist/
USER 65534
ENV PORT=8000
CMD ["sh","-c","exec gunicorn planner.wsgi:application --bind 0.0.0.0:${PORT} --workers 2 --threads 4 --timeout 180"]
