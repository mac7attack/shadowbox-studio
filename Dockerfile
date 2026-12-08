FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/app/data \
    FONTS_DIR=/app/fonts

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy font downloader and bake open-licensed Google Fonts (+ OFL licenses) into the image
COPY scripts/download_fonts.py scripts/download_fonts.py
RUN python scripts/download_fonts.py

# Copy application source and default configs
COPY backend ./backend
COPY frontend ./frontend
COPY settings.json sizes.json ./

RUN mkdir -p /app/data/designs

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
