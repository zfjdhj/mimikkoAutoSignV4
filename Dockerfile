FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai \
    HOME=/tmp \
    MIMIKKO_RELOAD_CONFIG=1

WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY main.py api4_mimikko_cn.cer ./
COPY proto/ ./proto/
COPY task/ ./task/
COPY util/ ./util/
COPY ["助手列表.json", "/app/defaults/助手列表.json"]
COPY docker/entrypoint.py /app/entrypoint.py

RUN groupadd --gid 1000 mimikko \
    && useradd --uid 1000 --gid 1000 --no-create-home mimikko \
    && mkdir -p /data \
    && chown 1000:1000 /data \
    && ln -s /data/log log

WORKDIR /data
USER 1000:1000
ENTRYPOINT ["python", "/app/entrypoint.py"]
CMD ["python", "/app/main.py"]
