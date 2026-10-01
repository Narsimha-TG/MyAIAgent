FROM python:3.11-slim

# Git మరియు ప్రాథమిక టూల్స్
RUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# డిపెండెన్సీలను ఇన్‌స్టాల్ చేయడం
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# పూర్తి ప్రాజెక్ట్ కాపీ
COPY . .

# లాగ్స్ రియల్ టైమ్‌లో రావడానికి
ENV PYTHONUNBUFFERED=1

CMD ["python", "main.py"]