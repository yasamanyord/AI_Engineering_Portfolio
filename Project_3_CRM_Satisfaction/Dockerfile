FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home analyst
COPY supportlens supportlens
USER analyst
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "supportlens.api:app", "--host", "0.0.0.0", "--port", "8000"]
