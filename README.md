# Corrector Guaraní-Castellano

Corrige palabras en **castellano** que aparecen dentro de oraciones en **guaraní** y las
reemplaza por su equivalente en guaraní usando **gpt-4o-mini** (Azure OpenAI).

Arquitectura: una API **FastAPI** (servidor ASGI con **uvicorn**) que se puede correr local
o desplegar en **Railway**, y un cliente por consola que procesa `entrada.txt`.

## Estructura

```
HackatonTraductor/
├── main.py             # API FastAPI (POST /corregir, GET /health)
├── config.py           # Lectura de configuración (env > .env > config.json)
├── config.json         # Configuración local (fallback; no se sube a git)
├── corregir.py         # Cliente: entrada.txt -> corregido.txt (+ pendientes.txt)
├── entrada.txt         # Pegá acá tus oraciones (una por línea)
├── requirements.txt    # Dependencias
├── runtime.txt         # Versión de Python para Railway
├── Procfile            # Comando de arranque (Railway)
├── railway.json        # Config de build/deploy para Railway
├── .env                # Secretos y configuración local (no se sube)
└── .env.example        # Plantilla de .env
```

## Configuración necesaria

La API de Azure requiere el **endpoint** de tu recurso y el **nombre del deployment** del
modelo (no alcanza solo con la API key):

| Variable | Ejemplo |
|---|---|
| `AZURE_ENDPOINT` | `https://TU-RECURSO.openai.azure.com/` |
| `AZURE_DEPLOYMENT` | `gpt-4o-mini` |
| `AZURE_API_KEY` | tu key de Azure |
| `AZURE_API_VERSION` | `2025-01-01-preview` |

Completalos en tu `.env` (local) o como Variables en Railway. Sin endpoint configurado, la
API responde un error claro.

## Uso local

```bash
pip install -r requirements.txt
uvicorn main:app --port 5090          # en una terminal
```

En otra terminal:

```bash
# Pegá tus oraciones en entrada.txt (una por línea) y luego:
python corregir.py
```

Resultado:
- `corregido.txt` — oraciones corregidas (mismo orden y cantidad de líneas).
- `pendientes.txt` — oraciones que no pudieron procesarse (solo si hubo errores).

Repetí cada vez que quieras traducir más oraciones: llená `entrada.txt` y corré `python corregir.py`.

Para apuntar a una URL remota:

```bash
python corregir.py --url https://tu-app.up.railway.app
```

## Deploy en Railway

1. Subí la carpeta a un repositorio de **GitHub** (los archivos sensibles `.env` y
   `config.json` ya están en `.gitignore`).
2. En [railway.app](https://railway.app): **New Project → Deploy from GitHub repo** y elegí el repo.
3. Railway detecta `requirements.txt` (Nixpacks), instala y arranca con el comando de
   `Procfile`/`railway.json` (puerto `$PORT` automático).
4. En la pestaña **Variables** del proyecto agregá:
   - `AZURE_ENDPOINT`
   - `AZURE_DEPLOYMENT`
   - `AZURE_API_KEY`
   - `AZURE_API_VERSION`
5. Railway genera una URL pública tipo `https://tu-app.up.railway.app`. Verificá el estado en
   `https://tu-app.up.railway.app/health` (debe responder `{"status":"ok"}`).
6. Desde tu PC: `python corregir.py --url https://tu-app.up.railway.app`

> Nota: Railway puede apagar la app tras inactividad en planes gratuitos; la primera llamada
> puede tardar en "despertarla".
