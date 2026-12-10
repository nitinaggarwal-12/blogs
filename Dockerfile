FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8080

WORKDIR /app

# Copy portal runtime codebase and curated artifacts (see .dockerignore for excluded dev/preview files)
COPY . /app

# Execute all 3 Pattern simulation suites (20/20 assertions) and 13/13 forensic audit gates during Cloud Build
RUN python3 -B pattern-a-pooled/breach-simulation-suite/run_breach_simulations.py && \
    python3 -B pattern-b-sovereign-silo/exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py && \
    python3 -B pattern-c-hybrid-psc/zero-downtime-tier-upgrade-suite/run_tier_migration_suite.py && \
    python3 -B scripts/run_deep_forensic_audit.py

EXPOSE 8080

CMD ["python3", "-B", "server.py"]
