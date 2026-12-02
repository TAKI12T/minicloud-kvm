"""Point d'entrée ASGI local : frontend compilé et API existante."""
from pathlib import Path
from starlette.responses import FileResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.applications import Starlette
from backend.main import app as api_app

DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

async def index(request):
    return FileResponse(DIST / "index.html", headers={
        "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
    })

static_app = Starlette(routes=[Route("/", index), Mount("/assets", app=StaticFiles(directory=DIST / "assets"))])

async def app(scope, receive, send):
    if scope["type"] == "http" and (scope["path"] == "/" or scope["path"].startswith("/assets/")):
        await static_app(scope, receive, send)
    else:
        await api_app(scope, receive, send)
