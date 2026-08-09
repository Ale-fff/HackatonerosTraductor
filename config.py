import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config.json"
ENV_FILE = BASE_DIR / ".env"

CLAVES = (
    "AZURE_ENDPOINT",
    "AZURE_DEPLOYMENT",
    "AZURE_API_KEY",
    "AZURE_API_VERSION",
    "SERVIDOR_URL",
    "LOTE",
    "REINTENTOS",
    "TIMEOUT",
)

DEFAULTS = {
    "AZURE_ENDPOINT": "",
    "AZURE_DEPLOYMENT": "gpt-4o-mini",
    "AZURE_API_KEY": "",
    "AZURE_API_VERSION": "2025-01-01-preview",
    "SERVIDOR_URL": "http://127.0.0.1:5090",
    "LOTE": "10",
    "REINTENTOS": "3",
    "TIMEOUT": "90",
}


def _leer_env():
    datos = {}
    if not ENV_FILE.exists():
        return datos
    for linea in ENV_FILE.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, _, valor = linea.partition("=")
        datos[clave.strip()] = valor.strip().strip('"').strip("'")
    return datos


def _leer_config_json():
    if not CONFIG_FILE.exists():
        return {}
    try:
        datos = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        if isinstance(datos, dict):
            return datos
    except (json.JSONDecodeError, OSError):
        return {}
    return {}


def get_config():
    archivo_env = _leer_env()
    config_json = _leer_config_json()
    resultado = {}
    for clave in CLAVES:
        valor = os.environ.get(clave)
        if not valor:
            valor = archivo_env.get(clave)
        if not valor:
            valor = config_json.get(clave)
        if not valor:
            valor = DEFAULTS.get(clave, "")
        resultado[clave] = valor

    def as_int(valor, default):
        try:
            return int(valor)
        except (TypeError, ValueError):
            return default

    resultado["LOTE"] = as_int(resultado["LOTE"], int(DEFAULTS["LOTE"]))
    resultado["REINTENTOS"] = as_int(resultado["REINTENTOS"], int(DEFAULTS["REINTENTOS"]))
    resultado["TIMEOUT"] = as_int(resultado["TIMEOUT"], int(DEFAULTS["TIMEOUT"]))
    return resultado
