FROM docker.io/library/python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /opt/lab002
COPY requirements.txt versions.env model-sha256.txt ./
COPY scripts/fetch_model.py scripts/
# Wheels only, every file hash pinned; model files are checked against model-sha256.txt.
RUN pip install --require-hashes --only-binary=:all: -r requirements.txt \
 && python scripts/fetch_model.py /opt/lab002/model
COPY lab002.py queries.tsv ./
COPY corpus/ corpus/
COPY tests/ tests/
COPY scripts/run-tests.sh scripts/compare_sweep.py scripts/
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin labuser
ENV LAB002_MODEL_DIR=/opt/lab002/model LAB002_RUNTIME_LABEL=docker-image
USER labuser
CMD ["/opt/lab002/scripts/run-tests.sh", "/tmp/lab-results"]
