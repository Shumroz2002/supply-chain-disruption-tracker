FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY sql ./sql
COPY tracker ./tracker
RUN useradd --create-home app
USER app
CMD ["python", "-m", "tracker", "schedule", "--minutes", "60"]
