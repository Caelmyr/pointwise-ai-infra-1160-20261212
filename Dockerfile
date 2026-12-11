FROM python:3.11-slim
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
COPY . .
EXPOSE 23610
CMD ["python3", "-m", "sweepslate", "--room", "/app/work/etch", "serve", "--port", "23610"]
