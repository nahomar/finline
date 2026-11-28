FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY faydascore ./faydascore
COPY web ./web
RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser
ENV FAYDASCORE_DEMO=0 FAYDASCORE_DB=/data/faydascore.db FAYDASCORE_MODEL=v1 FAYDASCORE_CHALLENGER=v2
# Required at run time: FAYDASCORE_SECRET and FAYDASCORE_LENDER_KEYS ("key1:lender-a,key2:lender-b").
# To connect lenders: FAYDASCORE_LENDERS. For the phone menu: FAYDASCORE_USSD_KEY. See faydascore/config.py.
# Run "python -m faydascore.jobs" every hour against the same /data volume.
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"
CMD ["uvicorn", "faydascore.api:app", "--host", "0.0.0.0", "--port", "8000"]
