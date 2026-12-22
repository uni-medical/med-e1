# The medref service in a container.  Everything but the AACOM glossary reader is the Python standard library;
# pypdf (with cryptography, for the encrypted glossary PDF, and fonttools) reads the glossary.
#
#   docker build -t medref plugins/medref
#   docker run -p 8000:8000 -v "$PWD":/med-e1 -v medref-data:/data medref
#
# /med-e1 is a med-e1 checkout whose blobs/ holds the packs; /data keeps the merged index.
FROM python:3.12-slim
RUN pip install --no-cache-dir pypdf==7.1.1 cryptography==50.0.2 fonttools==4.65.0
ENV PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
CMD ["python3", "/med-e1/plugins/medref/server/standalone.py", "/med-e1", "--data", "/data", "--port", "8000"]
