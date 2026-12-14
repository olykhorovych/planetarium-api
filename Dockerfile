FROM python:3.15.3-slim

LABEL maintainer="olykhorovych@gmail.com"

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt requirements.txt

RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN adduser \
        --disabled-password \
        --no-create-home \
        django-user && \
        mkdir -p /app/media && \
        chown -R django-user:django-user /app/media && \
        chmod -R 755 /app/media

USER django-user
