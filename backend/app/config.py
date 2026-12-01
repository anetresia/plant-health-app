from ipaddress import ip_address
import os
from urllib.parse import urlsplit

LOCAL_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")
REQUIRED_PRODUCTION = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD",
                       "GEMINI_API_KEY", "JWT_SECRET", "CORS_ORIGINS")


def production_mode():
    mode = os.getenv("APP_ENV", "development").strip().lower()
    if mode not in {"development", "test", "production"}:
        raise RuntimeError("APP_ENV must be development, test, or production.")
    return mode == "production"


def is_loopback(host):
    if host.lower().rstrip(".") == "localhost":
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def cors_origins():
    production = production_mode()
    raw = os.getenv("CORS_ORIGINS")
    origins = [value.strip().rstrip("/") for value in raw.split(",") if value.strip()] if raw is not None else []
    if not origins:
        if production:
            raise RuntimeError("CORS_ORIGINS must contain explicit HTTPS origins in production.")
        return list(LOCAL_ORIGINS)
    for origin in origins:
        try:
            parsed = urlsplit(origin)
            allowed = (
                parsed.scheme in ({"https"} if production else {"http", "https"})
                and parsed.hostname and parsed.username is None and parsed.password is None
                and not parsed.path and not parsed.query and not parsed.fragment
                and not any(char.isspace() for char in origin)
                and "*" not in origin and "\\" not in origin
                and (parsed.port is None or parsed.port > 0)
                and (not production or not is_loopback(parsed.hostname))
            )
        except ValueError:
            allowed = False
        if not allowed:
            raise RuntimeError("CORS_ORIGINS must contain explicit origins without paths or wildcards.")
    return list(dict.fromkeys(origins))


def registration_enabled():
    value = os.getenv("ALLOW_SIGNUPS", "false" if production_mode() else "true").strip().lower()
    if value not in {"true", "false"}:
        raise RuntimeError("ALLOW_SIGNUPS must be true or false.")
    return value == "true"


def database_port():
    try:
        port = int(os.getenv("DB_PORT", "3306"))
    except ValueError:
        raise RuntimeError("DB_PORT must be a valid TCP port.") from None
    if not 1 <= port <= 65535:
        raise RuntimeError("DB_PORT must be a valid TCP port.")
    return port


def validate_environment():
    registration_enabled()
    if not production_mode():
        return
    missing = [key for key in REQUIRED_PRODUCTION if not os.getenv(key, "").strip()]
    if missing:
        raise RuntimeError("Missing production settings: " + ", ".join(missing))
    placeholders = [key for key in REQUIRED_PRODUCTION
                    if os.environ[key].strip().lower().startswith(("replace_with_", "your_mysql_"))]
    if placeholders:
        raise RuntimeError("Replace production placeholders: " + ", ".join(placeholders))
    if len(os.environ["JWT_SECRET"].strip().encode()) < 32:
        raise RuntimeError("JWT_SECRET must be at least 32 bytes in production.")
    database_port()
    cors_origins()
