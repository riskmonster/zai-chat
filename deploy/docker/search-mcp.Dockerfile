FROM python:3.12-slim

ARG PIP_INDEX_URL=https://pypi.org/simple
RUN pip install --no-cache-dir --index-url "${PIP_INDEX_URL}" "dhole-mcp==17.7"

USER nobody
EXPOSE 8765
CMD ["dhole", "--http", "--host", "0.0.0.0", "--port", "8765"]
