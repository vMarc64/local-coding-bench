FROM python:3.12-slim-bookworm
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
RUN pip install -q pytest==8.4.1
COPY hidden /hidden_tests
COPY verify_pytest.py /verify_pytest.py
