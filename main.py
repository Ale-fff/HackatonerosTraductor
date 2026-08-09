import json
import re
import time

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from config import get_config

app = FastAPI(
    title="Corrector Guarani-Castellano",
    description="Recibe oraciones en guarani con palabras en castellano y devuelve la version corregida usando gpt-4o-mini (Azure OpenAI).",
    version="1.0.0",
)

SYSTEM_PROMPT = (
    "Eres un corrector del idioma guarani. Recibes oraciones escritas mayormente en guarani "
    "pero que contienen algunas palabras o fragmentos en castellano. Tu tarea es reemplazar "
    "UNICAMENTE las palabras o fragmentos que esten en castellano por su equivalente correcto "
    "en guarani, conservando el resto de la oracion tal cual: mismo orden de palabras, misma "
    "gramatica y el mismo significado. No cambies palabras que ya estan bien en guarani. "
    "No agregues informacion nueva ni elimines contenido. Manten la ortografia guarani "
    "(vocales con tilde como a e i o u y, y letras como g y h nasales)."
)

PROMPT_TEMPLATE = (
    "Corrige cada oracion de la lista JSON de abajo. Reemplaza solo las palabras en castellano "
    "por su equivalente en guarani. Devuelve UNICAMENTE un objeto JSON valido con la forma "
    '{{"resultados": ["oracion corregida", "oracion corregida", ...]}} respetando el mismo orden '
    "y la misma cantidad de oraciones. Si una oracion no necesita cambios, devuelvela igual.\n\n"
    "Oraciones:\n{frases_json}"
)


class CorregirRequest(BaseModel):
    frases: list[str]


class CorregirResponse(BaseModel):
    resultados: list[str | None]


def _extraer_json(texto):
    texto = texto.strip()
    texto = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto, flags=re.IGNORECASE)
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        pass
    inicio = texto.find("{")
    fin = texto.rfind("}")
    if inicio != -1 and fin != -1 and fin > inicio:
        try:
            return json.loads(texto[inicio : fin + 1])
        except json.JSONDecodeError:
            return None
    return None


def _armar_errores(clave):
    return HTTPException(
        status_code=500,
        detail=f"Falta configurar {clave}. Definila como variable de entorno o en .env/config.json.",
    )


def _llamar_azure(frases, cfg):
    endpoint = cfg["AZURE_ENDPOINT"]
    deployment = cfg["AZURE_DEPLOYMENT"]
    api_key = cfg["AZURE_API_KEY"]
    api_version = cfg["AZURE_API_VERSION"]

    if not endpoint or endpoint == "REEMPLAZAR":
        raise _armar_errores("AZURE_ENDPOINT")
    if not deployment or deployment == "REEMPLAZAR":
        raise _armar_errores("AZURE_DEPLOYMENT")
    if not api_key:
        raise _armar_errores("AZURE_API_KEY")

    url = f"{endpoint.rstrip('/')}/openai/deployments/{deployment}/chat/completions?api-version={api_version}"
    payload = {
        "model": deployment,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": PROMPT_TEMPLATE.format(
                    frases_json=json.dumps(frases, ensure_ascii=False)
                ),
            },
        ],
        "temperature": 0.2,
    }
    headers = {"api-key": api_key, "Content-Type": "application/json"}
    reintentos = cfg["REINTENTOS"]
    timeout = cfg["TIMEOUT"]
    ultimo_error = None

    for intento in range(1, reintentos + 1):
        try:
            respuesta = requests.post(url, json=payload, headers=headers, timeout=timeout)
            if respuesta.status_code == 200:
                datos = respuesta.json()
                contenido = datos["choices"][0]["message"]["content"]
                objeto = _extraer_json(contenido)
                if objeto is None:
                    raise ValueError("El modelo no devolvio JSON valido")
                resultados = objeto.get("resultados")
                if not isinstance(resultados, list):
                    raise ValueError("La respuesta no contiene 'resultados'")
                return [str(r) if r is not None else "" for r in resultados]
            if respuesta.status_code in (429, 500, 502, 503, 504):
                ultimo_error = f"HTTP {respuesta.status_code}: {respuesta.text[:200]}"
                time.sleep(2 ** intento)
                continue
            ultimo_error = f"HTTP {respuesta.status_code}: {respuesta.text[:200]}"
            break
        except requests.RequestException as exc:
            ultimo_error = f"Error de red: {exc}"
            time.sleep(2 ** intento)

    raise HTTPException(status_code=502, detail=f"Azure no respondio: {ultimo_error}")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/corregir", response_model=CorregirResponse)
def corregir(peticion: CorregirRequest):
    cfg = get_config()
    frases = [f for f in (p.strip() for p in peticion.frases) if f]
    resultados: list[str | None] = [None] * len(peticion.frases)
    if not frases:
        return CorregirResponse(resultados=resultados)

    lote = max(1, cfg["LOTE"])
    grupos = []
    for i, frase in enumerate(peticion.frases):
        if frase.strip():
            grupos.append([frase.strip(), i])
    for inicio in range(0, len(grupos), lote):
        grupo = grupos[inicio : inicio + lote]
        frases_lote = [g[0] for g in grupo]
        try:
            corregidas = _llamar_azure(frases_lote, cfg)
        except HTTPException as exc:
            if exc.status_code == 500:
                raise
            continue
        for (frase, indice), corregida in zip(grupo, corregidas):
            if corregida.strip():
                resultados[indice] = corregida
    return CorregirResponse(resultados=resultados)
