FROM python:3.12-slim

ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir --index-url "${PIP_INDEX_URL}" -r requirements.txt
COPY pubmed_mcp_server.py cinii_api.py ris_exporter.py ./

# 容器内以 nobody 运行；FastMCP streamable-http 默认监听 /mcp/。
USER nobody
EXPOSE 8000
ENV HOST=0.0.0.0 PORT=8000
CMD ["python", "pubmed_mcp_server.py"]
