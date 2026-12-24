FROM python:3.13-slim

COPY server.py /srv/server.py

# -I: ignore PYTHON* variables and the current folder.
CMD ["python3", "-I", "-u", "/srv/server.py"]
