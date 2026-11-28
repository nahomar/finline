FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY passport ./passport
COPY web ./web
RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser
ENV PASSPORT_DEMO=0 PASSPORT_DB=/data/passport.db PASSPORT_MODEL=v1 PASSPORT_CHALLENGER=v2
# Required at run time: PASSPORT_SECRET and PASSPORT_LENDER_KEYS ("key1:lender-a,key2:lender-b").
# To connect lenders: PASSPORT_LENDERS. For the phone menu: PASSPORT_USSD_KEY. See passport/config.py.
# Run "python -m passport.jobs" every hour against the same /data volume.
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"
CMD ["uvicorn", "passport.api:app", "--host", "0.0.0.0", "--port", "8000"]
