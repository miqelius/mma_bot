FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY api_client.py bot.py config.py main.py ./
USER nobody
CMD ["python", "main.py"]
