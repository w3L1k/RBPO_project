FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATABASE_URL=sqlite:////data/helpdesk.db
WORKDIR /service
COPY requirements.lock .
RUN python -m pip install --no-cache-dir --require-hashes -r requirements.lock \
    && groupadd --gid 10001 helpdesk \
    && useradd --uid 10001 --gid helpdesk --no-create-home helpdesk \
    && mkdir /data && chown helpdesk:helpdesk /data
COPY --chown=10001:10001 app ./app
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
