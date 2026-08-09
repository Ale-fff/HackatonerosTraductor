import argparse
import json
import sys
from pathlib import Path

import requests

from config import get_config

BASE_DIR = Path(__file__).resolve().parent


def _leer_ruta(args, flag, default):
    ruta = Path(getattr(args, flag) or default)
    if not ruta.is_absolute():
        ruta = BASE_DIR / ruta
    return ruta


def main():
    parser = argparse.ArgumentParser(
        description="Corrige palabras en castellano dentro de oraciones en guarani "
        "(entrada.txt -> corregido.txt) usando el servidor FastAPI."
    )
    parser.add_argument("--url", help="URL del servidor (default: configuracion o 127.0.0.1:5090)")
    parser.add_argument("--entrada", default="entrada.txt", help="Archivo con las oraciones (1 por linea)")
    parser.add_argument("--salida", default="corregido.txt", help="Archivo con las oraciones corregidas")
    parser.add_argument("--pendientes", default="pendientes.txt", help="Archivo con las oraciones no procesadas")
    parser.add_argument("--lote", type=int, default=None, help="Oraciones por llamada")
    args = parser.parse_args()

    cfg = get_config()
    url = (args.url or cfg["SERVIDOR_URL"]).rstrip("/") + "/corregir"
    lote = args.lote or cfg["LOTE"]

    entrada = _leer_ruta(args, "entrada", "entrada.txt")
    salida = _leer_ruta(args, "salida", "corregido.txt")
    pendientes = _leer_ruta(args, "pendientes", "pendientes.txt")

    if not entrada.exists():
        print(f"ERROR: no existe el archivo de entrada '{entrada}'. Pegá tus oraciones (una por linea) y volvé a correr.")
        sys.exit(1)

    lineas = entrada.read_text(encoding="utf-8").splitlines()
    if not any(linea.strip() for linea in lineas):
        print("ERROR: el archivo de entrada está vacío.")
        sys.exit(1)

    print(f"Procesando {sum(1 for l in lineas if l.strip())} oraciones contra {url} ...")

    frases_indices = [(linea.strip(), i) for i, linea in enumerate(lineas) if linea.strip()]
    resultados = [""] * len(lineas)
    fallidas = []

    for inicio in range(0, len(frases_indices), lote):
        grupo = frases_indices[inicio : inicio + lote]
        frases = [f[0] for f in grupo]
        try:
            respuesta = requests.post(url, json={"frases": frases}, timeout=300)
            respuesta.raise_for_status()
            corregidas = respuesta.json().get("resultados", [])
        except (requests.RequestException, ValueError) as exc:
            print(f"  lote {inicio // lote + 1}: error al consultar el servidor: {exc}")
            for frase, _ in grupo:
                fallidas.append(frase)
            continue

        for (frase, indice), corregida in zip(grupo, corregidas):
            if corregida and corregida.strip():
                resultados[indice] = corregida.strip()
            else:
                fallidas.append(frase)

    if any(linea.strip() for linea in lineas):
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_text("\n".join(resultados) + ("\n" if resultados else ""), encoding="utf-8")
        print(f"Listo: {len(resultados)} líneas escritas en '{salida}'.")

    if fallidas:
        pendientes.parent.mkdir(parents=True, exist_ok=True)
        pendientes.write_text("\n".join(fallidas) + "\n", encoding="utf-8")
        print(f"Atención: {len(fallidas)} oración(es) quedaron en '{pendientes}'.")
    elif pendientes.exists():
        pendientes.unlink()


if __name__ == "__main__":
    main()
