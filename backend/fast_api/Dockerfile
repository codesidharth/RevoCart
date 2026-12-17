FROM python:3.12-slim

WORKDIR /app

COPY fast_api/requirements.txt requirements.txt

RUN pip install --no-cache-dir -r requirements.txt

COPY fast_api/ ./fast_api/

EXPOSE 8001

CMD ["uvicorn", "fast_api.main:app", "--host", "0.0.0.0", "--port", "8001"]
