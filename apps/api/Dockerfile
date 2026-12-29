FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    FLASK_APP=manage.py \
    APP_HOST=0.0.0.0 \
    APP_PORT=5001

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential \
      default-jre-headless \
      libgl1 \
      libglib2.0-0 \
      libgomp1 \
      curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --upgrade pip \
    && pip install -r requirements.txt \
    && pip install gunicorn==23.0.0

ENV TZ=Asia/Shanghai \
    SJ_SYNC_CONTAINER=1
RUN ln -snf /usr/share/zoneinfo/Asia/Shanghai /etc/localtime \
    && echo Asia/Shanghai > /etc/timezone

# Fallback Oracle JDBC driver, used only when no DBeaver driver is mounted.
ARG OJDBC_VERSION=23.5.0.24.07
ARG OJDBC_MIRROR=https://repo.maven.apache.org/maven2
RUN mkdir -p /opt/jdbc-fallback /opt/jdbc /opt/dbeaver-drivers \
    && if [ -n "$OJDBC_VERSION" ]; then \
         curl -fsSL --retry 2 --max-time 120 \
           -o "/opt/jdbc-fallback/ojdbc11-${OJDBC_VERSION}.jar" \
           "${OJDBC_MIRROR}/com/oracle/database/jdbc/ojdbc11/${OJDBC_VERSION}/ojdbc11-${OJDBC_VERSION}.jar" \
         || rm -f "/opt/jdbc-fallback/ojdbc11-${OJDBC_VERSION}.jar"; \
       fi

COPY . .

RUN mkdir -p /app/instance/uploads /app/instance/sj_sync \
    && chmod +x /app/docker-entrypoint.sh

EXPOSE 5001

ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:5001", "--workers", "2", "--threads", "4", "--timeout", "300", "wsgi:app"]
