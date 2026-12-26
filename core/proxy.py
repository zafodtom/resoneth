"""Resolve a single explicitly trusted reverse proxy without trusting client IP headers."""
import ipaddress
import re
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse


def trusted_proxy_ips(value):
    """Only literal socket-peer addresses; no networks, names or wildcard."""
    if not value.strip():
        return frozenset()
    try:
        if "%" in value:
            raise ValueError("Scoped proxy addresses are not supported")
        return frozenset(ipaddress.ip_address(part.strip()) for part in value.split(","))
    except ValueError as exc:
        raise ValueError("RESONETH_TRUSTED_PROXY_IPS requires comma-separated literal IP addresses") from exc


def authority_parts(authority):
    """Return canonical hostname and optional port, or None for invalid Host."""
    if not re.fullmatch(r"(?:[A-Za-z0-9._-]+|\[[0-9A-Fa-f:.]+\])(?::[0-9]+)?", authority):
        return None
    try:
        url = urlsplit("//" + authority)
        host, port = url.hostname, url.port
        if not host or port == 0:
            return None
        if authority.startswith("["):
            host = str(ipaddress.IPv6Address(host))
        return host, port
    except ValueError:
        return None


def public_origins(value):
    """Exact HTTPS origins for shared-peer TLS termination, not proxy trust."""
    result = set()
    if not value.strip():
        return frozenset()
    for part in value.split(","):
        part = part.strip()
        authority = authority_parts(part[8:]) if part.startswith("https://") else None
        if authority is None:
            raise ValueError("RESONETH_ALLOWED_ORIGINS requires exact HTTPS origins")
        result.add((authority[0], authority[1] or 443))
    return frozenset(result)


def origin_allowed(scope, allowed_origins=frozenset()):
    headers = Headers(scope=scope)
    origins = headers.getlist("origin")
    if not origins:
        return True  # Native clients and navigation without Origin.
    if len(origins) != 1:
        return False
    scheme = {"ws": "http", "wss": "https"}.get(scope["scheme"], scope["scheme"])
    host = authority_parts(headers.get("host", ""))
    prefix = scheme + "://"
    if scheme not in ("http", "https") or host is None:
        return False
    # Shared Docker peers cannot authenticate forwarded headers. Permit only
    # an explicitly configured HTTPS browser origin matching the actual Host.
    # This does not change the ASGI scheme, Host, peer or authentication.
    if scheme == "http" and origins[0].startswith("https://"):
        external = authority_parts(origins[0][8:])
        if external is not None:
            identity = (external[0], external[1] or 443)
            if identity in allowed_origins and identity == (host[0], host[1] or 443):
                return True
    if not origins[0].startswith(prefix):
        return False
    origin = authority_parts(origins[0][len(prefix):])
    default = 443 if scheme == "https" else 80
    return origin is not None and (origin[0], origin[1] or default) == (host[0], host[1] or default)


class TrustedProxyMiddleware:
    """Uvicorn must preserve the socket peer (proxy_headers=False).

    Only a trusted, single-hop proxy may replace scheme/authority. It must
    overwrite both forwarded headers, never append client-controlled values.
    """
    def __init__(self, app, trusted_ips):
        self.app = app
        self.trusted_ips = trusted_ips

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        hosts = headers.getlist("host")
        if len(hosts) != 1 or authority_parts(hosts[0]) is None:
            return await self.reject(scope, receive, send)
        peer = scope.get("client")
        try:
            trusted = bool(peer and ipaddress.ip_address(peer[0]) in self.trusted_ips)
        except ValueError:
            trusted = False
        if trusted:
            proto = headers.getlist("x-forwarded-proto")
            host = headers.getlist("x-forwarded-host")
            if (proto and (len(proto) != 1 or proto[0] not in ("http", "https"))) or (
                host and (len(host) != 1 or authority_parts(host[0]) is None)
            ):
                return await self.reject(scope, receive, send)
            scope = dict(scope)
            if proto:
                scheme = proto[0]
                scope["scheme"] = ("wss" if scheme == "https" else "ws") if scope["type"] == "websocket" else scheme
            if host:
                scope["headers"] = [(k, v) for k, v in scope["headers"] if k.lower() != b"host"]
                scope["headers"].append((b"host", host[0].encode("ascii")))
        return await self.app(scope, receive, send)

    @staticmethod
    async def reject(scope, receive, send):
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
        else:
            await JSONResponse({"detail": "Invalid host or proxy headers"}, 400)(scope, receive, send)
