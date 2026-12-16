FROM python:3.12-slim
WORKDIR /app
COPY . /app
ENTRYPOINT ["python", "/app/publicrecords_mcp.py"]
LABEL io.modelcontextprotocol.server.name="io.github.Mamoo85/publicrecords-mcp"
