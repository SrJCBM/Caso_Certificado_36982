FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CASE36982_DATA_DIR=/data CASE36982_ACCESO_CLAVE_ARCHIVO=/claves/acceso.key
WORKDIR /app
RUN useradd --create-home --uid 10001 caso && mkdir /data /claves && chown caso:caso /data /claves
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
USER caso
EXPOSE 8080
CMD ["waitress-serve", "--listen=0.0.0.0:8080", "--call", "app:create_app"]
