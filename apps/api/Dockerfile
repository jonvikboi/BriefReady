FROM python:3.12-slim
WORKDIR /srv
COPY apps/api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m brief && chown brief /srv
COPY apps/api apps/api
USER brief
EXPOSE 8000
CMD ["python","-m","uvicorn","apps.api.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
