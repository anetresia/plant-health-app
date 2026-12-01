from fastapi import HTTPException
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

MAX_BODY_BYTES = 6 * 1024 * 1024
MAX_ACCOUNT_BODY_BYTES = 8 * 1024


class RequestBodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope["path"].rstrip("/")
        limit = MAX_ACCOUNT_BODY_BYTES if path in {"/persons", "/persons/login"} else MAX_BODY_BYTES
        length = Headers(scope=scope).get("content-length")
        if length is not None:
            if not length.isascii() or not length.isdecimal() or len(length) > 20:
                await JSONResponse({"detail": "Invalid Content-Length."}, status_code=400)(scope, receive, send)
                return
            if int(length) > limit:
                await JSONResponse({"detail": "Request body too large."}, status_code=413)(scope, receive, send)
                return

        received = 0

        async def bounded_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise HTTPException(413, "Request body too large.")
            return message

        await self.app(scope, bounded_receive, send)
