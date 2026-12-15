FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CASE36982_DATA_DIR=/data
WORKDIR /app
RUN useradd --create-home --uid 10001 caso && mkdir /data && chown caso:caso /data
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY caso36982 ./caso36982
USER caso
EXPOSE 8080
CMD ["waitress-serve", "--listen=0.0.0.0:8080", "--call", "caso36982:create_app"]
