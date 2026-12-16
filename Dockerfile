FROM node:22-bookworm-slim AS build-frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY workbench/ ./workbench/
COPY agent.py expert_eda.py ./
COPY --from=build-frontend /app/frontend/dist ./frontend/dist

ENV WORKBENCH_DATA_DIR=/data
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "workbench.api:app", "--host", "0.0.0.0", "--port", "8000"]