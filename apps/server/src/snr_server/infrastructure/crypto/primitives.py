"""Versioned prototype primitives. No custom implementation of AES/HKDF/HMAC."""
import base64
import hashlib
import hmac
import secrets
import re
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PROFILE = "SNR-HLS-GCM-1"
MAX_UNITS = 1 << 14
HEX_ID = re.compile(r"[0-9a-f]{32}")

def b64(value):
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")

def unb64(value, length):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Invalid encoded value")
    data = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    if len(data) != length or b64(data) != value:
        raise ValueError("Invalid encoded length")
    return data

def new_id():
    return secrets.token_hex(16)

def transcript(purpose, origin, device, challenge, server_nonce, client_nonce):
    if purpose not in ("enroll", "auth"):
        raise ValueError("Invalid purpose")
    if not HEX_ID.fullmatch(device) or not HEX_ID.fullmatch(challenge):
        raise ValueError("Invalid identifier")
    unb64(server_nonce, 32)
    unb64(client_nonce, 32)
    if "|" in origin or not origin.isascii():
        raise ValueError("Invalid origin")
    return "|".join((PROFILE, purpose, origin, device, challenge, server_nonce, client_nonce)).encode("ascii")

def derive(master, context, purpose):
    if len(master) != 32 or purpose not in ("client-proof", "server-proof", "media", "media-request"):
        raise ValueError("Invalid key context")
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=hashlib.sha256(context).digest(),
                info=(PROFILE+"|"+purpose).encode("ascii")).derive(master)

def proof(master, context, purpose, binding=b""):
    return b64(hmac.digest(derive(master, context, purpose), context+b"|"+binding, "sha256"))

def matches(expected, supplied):
    try:
        return hmac.compare_digest(unb64(expected,32),unb64(supplied,32))
    except (ValueError, TypeError):
        return False

def request_proof(key, aad):
    return b64(hmac.digest(key, aad, "sha256"))

def media_aad(session, path, request_id):
    if not HEX_ID.fullmatch(request_id):
        raise ValueError("Invalid media request ID")
    return ("|".join((PROFILE,"media",session,path,request_id))).encode("ascii")

def encrypt(key, counter, plaintext, aad):
    if not 0 <= counter < MAX_UNITS:
        raise ValueError("Nonce budget exhausted")
    nonce = counter.to_bytes(12, "big")
    return nonce + AESGCM(key).encrypt(nonce, plaintext, aad)

def decrypt(key, envelope, aad):
    if len(envelope) < 28:
        raise ValueError("Invalid envelope")
    return AESGCM(key).decrypt(envelope[:12],envelope[12:],aad)
