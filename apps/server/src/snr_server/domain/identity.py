import ipaddress

def request_identity(request, settings):
    user = None if settings.local_dev else request.headers.get("x-snr-user")
    ip = None
    if settings.trust_forwarded_ip and not settings.local_dev:
        raw = request.headers.get("x-snr-forwarded-ip", "")
        try:
            addr = ipaddress.ip_address(raw.strip())
            networks = (ipaddress.ip_network("100.64.0.0/10"),
                        ipaddress.ip_network("fd7a:115c:a1e0::/48"))
            if any(addr in net for net in networks):
                ip = str(addr)
        except ValueError:
            pass
    return user, ip

def allowed_origin(request, settings):
    origin = request.headers.get("origin")
    if request.headers.get("sec-fetch-site") == "cross-site":
        return False
    if origin is None:
        return True
    if settings.local_dev:
        return origin in {"http://127.0.0.1:8080", "http://localhost:8080",
                          "http://127.0.0.1:8000", "http://localhost:8000"}
    return origin == settings.public_origin

