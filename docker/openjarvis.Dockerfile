# OpenJarvis at the base commit of PR #465, with its own dependencies; hidden tests only in the "verify" stage.
FROM python:3.12-slim-bookworm AS agent

ENV DEBIAN_FRONTEND=noninteractive PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

ARG DEPOT=https://github.com/open-jarvis/OpenJarvis.git
ARG COMMIT=5270149ea59f5c9eb4be23e4ab3e037a7cab8b31
RUN git clone -q --filter=blob:none "$DEPOT" /testbed \
    && git -C /testbed checkout -q "$COMMIT" \
    && rm -rf /testbed/.git
WORKDIR /testbed
RUN pip install -q -e ".[dev]" && pip freeze > /pip-freeze.txt

CMD ["sleep", "infinity"]

FROM agent AS verify
COPY hidden /hidden_tests
COPY verify_pytest.py /verify_pytest.py
