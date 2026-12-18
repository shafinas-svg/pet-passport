import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import auth, passports, records
from .common import TTL, go, page
from .db import Base, ROOT, STATE, engine

key = STATE / "session_key"
if not key.exists():
    key.write_text(secrets.token_hex(32))
    key.chmod(0o600)


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    yield
    engine.dispose()


app = FastAPI(title="Лапки", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(SessionMiddleware, secret_key=key.read_text(), session_cookie="lapki",
                   max_age=TTL, same_site="lax")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
app.mount("/static", StaticFiles(directory=ROOT / "app/static"), name="static")
for router in (auth.router, passports.router, records.router):
    app.include_router(router)


@app.middleware("http")
async def local_headers(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if not length.isdecimal() or len(length) > 10 or int(length) > 300000:
        return JSONResponse({"error": "Запрос слишком большой. Лимит CSV — 256 КБ."}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(HTTPException)
async def access_error(request: Request, exc: HTTPException):
    status = exc.status_code
    messages = {401: "Войдите в аккаунт.", 403: "Нет доступа к этой странице.",
                404: "Страница или запись не найдена.", 409: "Обновите страницу и повторите действие."}
    message = messages.get(status, "Проверьте параметры запроса.")
    if status == 403 and exc.detail.startswith("Обновите"):
        message = exc.detail
    if "application/json" in request.headers.get("accept", ""):
        return JSONResponse({"error": message}, status_code=status)
    if status == 401:
        return go(request, "/login")
    return page(request, "error.html", status, code=status, message=message)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    return await access_error(request, HTTPException(400))


@app.get("/health")
def health():
    return {"service": "lapki", "ready": True}
