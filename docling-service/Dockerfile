# GPU-accelerated Docling service using CUDA 12.1
FROM nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

# System deps
RUN apt-get update && apt-get install -y \
    python3.11 python3.11-dev python3-pip \
    libgl1 libglib2.0-0 libsm6 libxext6 libxrender-dev \
    wget curl \
    && rm -rf /var/lib/apt/lists/*

# Make python3.11 the default
RUN ln -sf /usr/bin/python3.11 /usr/bin/python3 && \
    ln -sf /usr/bin/python3.11 /usr/bin/python

WORKDIR /app
COPY requirements.txt .

# Install with GPU torch — uses CUDA wheels
RUN pip install --no-cache-dir --timeout=300 --retries=5 \
    torch --index-url https://download.pytorch.org/whl/cu121 && \
    pip install --no-cache-dir --timeout=300 --retries=5 -r requirements.txt

COPY main.py .
EXPOSE 8001
CMD ["python3", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
