FROM docker.io/library/alpine:3.24.2@sha256:294b683cb724975bec92580e1e685676bd4b50bda910ddb8c51d4cabeaec77e6
WORKDIR /lab
COPY versions.env apk-sha256.txt ./
COPY scripts/ scripts/
RUN ./scripts/install-openssl.sh
COPY policies/ policies/
ENV LAB_RUNTIME_LABEL=docker-image
USER 65534:65534
CMD ["/lab/scripts/run-tests.sh", "/tmp/lab-results"]
