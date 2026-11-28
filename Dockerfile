FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY finline ./finline
COPY web ./web
RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser
ENV FINLINE_DEMO=0 FINLINE_DB=/data/finline.db FINLINE_MODEL=v1 FINLINE_CHALLENGER=v2
# Required at run time: FINLINE_SECRET and FINLINE_LENDER_KEYS ("key1:lender-a,key2:lender-b").
# To connect lenders: FINLINE_LENDERS. For the phone menu: FINLINE_USSD_KEY. See finline/config.py.
# Run "python -m finline.jobs" every hour against the same /data volume.
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"
CMD ["uvicorn", "finline.api:app", "--host", "0.0.0.0", "--port", "8000"]
