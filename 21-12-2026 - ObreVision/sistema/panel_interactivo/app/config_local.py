"""Carga .env local sin bibliotecas adicionales; variables de entorno ganan prioridad."""
import os
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]

def load_config():
    env_file = BASE / '.env'
    if not env_file.is_file():
        return
    for line in env_file.read_text(encoding='utf-8-sig').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        if key.startswith('DB_') or key == 'OBREVISION_EXIT_PIN':
            continue
        if not key.replace('_', '').isalnum() or key[0].isdigit():
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        os.environ.setdefault(key, value)

load_config()
