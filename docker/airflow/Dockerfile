# Airflow image with Java (for Spark) and an isolated virtualenv for the project.
# The project code (src/, dbt/, dags/) is mounted at runtime, so code changes don't need a rebuild.
FROM apache/airflow:2.10.5-python3.11

USER root

# Java for PySpark, libgomp for LightGBM
RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-17-jre-headless libgomp1 procps \
    && rm -rf /var/lib/apt/lists/* \
    && ln -s "$(dirname "$(dirname "$(readlink -f "$(which java)")")")" /usr/lib/jvm/default-java

ENV JAVA_HOME=/usr/lib/jvm/default-java

# Project dependencies live in their own venv so they never conflict with Airflow's pinned constraints
COPY docker/airflow/requirements-fp.txt /tmp/requirements-fp.txt
RUN python -m venv /opt/fp-venv \
    && /opt/fp-venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/fp-venv/bin/pip install --no-cache-dir -r /tmp/requirements-fp.txt \
    && chown -R airflow: /opt/fp-venv

# Convenience wrappers: `fp ...` and `dbt ...` always use the project venv
RUN printf '#!/bin/bash\nexec /opt/fp-venv/bin/python -m fp.cli "$@"\n' > /usr/local/bin/fp \
    && printf '#!/bin/bash\nexec /opt/fp-venv/bin/dbt "$@"\n' > /usr/local/bin/dbt \
    && chmod +x /usr/local/bin/fp /usr/local/bin/dbt

USER airflow

ENV PYTHONPATH=/opt/airflow/src \
    FP_CONFIG_DIR=/opt/airflow/fp_config \
    DBT_PROFILES_DIR=/opt/airflow/dbt \
    DBT_PROJECT_DIR=/opt/airflow/dbt
