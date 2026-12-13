FROM python:3.12-slim

ARG PIP_INDEX_URL=https://pypi.org/simple
RUN pip install --no-cache-dir --index-url "${PIP_INDEX_URL}" "dhole-mcp==17.7"

# /data 是 DHOLE_HOME（cache.db / sessions / 重排模型）的命名卷挂载点；
# 预建并属主化，保证首个卷初始化即为 nobody 可写。
RUN mkdir -p /data && chown 65534:65534 /data
USER nobody
EXPOSE 8765
# --host 用 compose 服务名：dhole 的 Host 防重绑定白名单由 --host 值构建，
# 绑 0.0.0.0 时只放行回环名，会拒绝 search-mcp:8765 的 Host 头（421）。
# 服务名在容器内经 Docker DNS 解析为自身 IP，uvicorn 绑定该地址，
# 白名单同时获得 search-mcp / search-mcp:*，api/worker 经服务名访问通过校验。
CMD ["dhole", "--http", "--host", "search-mcp", "--port", "8765"]
