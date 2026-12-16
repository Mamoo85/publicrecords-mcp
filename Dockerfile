FROM python:3.12-slim
WORKDIR /app
COPY . /app
ENTRYPOINT ["python", "/app/publicrecords_mcp.py"]
