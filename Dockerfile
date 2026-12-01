# Funciona em amd64 e em arm64 (OCI Ampere A1): todas as dependências têm pacote pronto nas duas.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/models/huggingface \
    SENTENCE_TRANSFORMERS_HOME=/models/sentence-transformers \
    OMP_NUM_THREADS=2 \
    MKL_NUM_THREADS=2

WORKDIR /app

COPY requirements.txt .
# PyTorch só para CPU: o pacote padrão traz gigabytes de bibliotecas NVIDIA que o sistema não usa.
RUN pip install --index-url https://download.pytorch.org/whl/cpu "$(grep '^torch==' requirements.txt | tr -d '\r')" \
    && pip install -r requirements.txt

COPY app ./app
COPY data ./data
COPY config ./config
COPY scripts ./scripts

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
