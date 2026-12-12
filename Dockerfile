FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml ./
COPY requirements.lock ./
COPY src ./src
COPY configs ./configs
COPY frontend ./frontend
RUN pip install --no-cache-dir -r requirements.lock -e . \
    && useradd --create-home intern \
    && mkdir -p /app/runs /app/models \
    && chown -R intern:intern /app
USER intern
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "robot_intern.web.server:create_app", \
     "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
