"""Access tokens are signed; refresh tokens are random and stored only as hashes."""

import base64
import hashlib
import hmac
import secrets
import time
import uuid

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
    load_pem_private_key,
)


def generate_private_key() -> bytes:
    key = Ed25519PrivateKey.generate()
    return key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())


class RandomSecrets:
    """Every secret has at least 120 random bits, so a fast hash is enough to store it."""

    def __init__(self, webhook_key: bytes, pin_key: bytes) -> None:
        self._webhook_key, self._pin_key = webhook_key, pin_key

    def refresh_token(self) -> str:
        return secrets.token_urlsafe(32)

    def recovery_code(self) -> str:
        """Five groups of five letters and digits, without the ones that look alike."""
        letters = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
        return "-".join("".join(secrets.choice(letters) for _ in range(5)) for _ in range(5))

    def pin(self, account_id: uuid.UUID, pin: str) -> str:
        mac = hmac.new(self._pin_key, account_id.bytes + pin.encode(), hashlib.sha256)
        return mac.hexdigest()

    def api_key(self) -> str:
        return "kp_sandbox_" + secrets.token_urlsafe(32)

    def reference(self, prefix: str) -> str:
        return f"{prefix}_{secrets.token_hex(12)}"

    def digest(self, secret: str) -> bytes:
        return hashlib.sha256(secret.encode()).digest()

    def webhook_secret(self, webhook_id: uuid.UUID) -> str:
        """Derived from one key, so the database never holds a secret it could leak."""
        mac = hmac.new(self._webhook_key, webhook_id.bytes, hashlib.sha256)
        return "whsec_" + base64.urlsafe_b64encode(mac.digest()).rstrip(b"=").decode()


class Signer:
    def __init__(self, pem: bytes, issuer: str, audience: str, lifetime: int) -> None:
        key = load_pem_private_key(pem, password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise ValueError("the signing key must be Ed25519")
        self._private = key
        self._public = key.public_key()
        raw = self._public.public_bytes(Encoding.Raw, PublicFormat.Raw)
        self._x = base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
        self.key_id = hashlib.sha256(raw).hexdigest()[:16]
        self._issuer, self._audience, self.lifetime = issuer, audience, lifetime

    def issue(self, account_id: uuid.UUID, session_id: uuid.UUID) -> str:
        now = int(time.time())
        claims = {
            "iss": self._issuer,
            "aud": self._audience,
            "sub": str(account_id),
            "sid": str(session_id),
            "iat": now,
            "exp": now + self.lifetime,
            "jti": uuid.uuid4().hex,
        }
        return jwt.encode(claims, self._private, algorithm="EdDSA", headers={"kid": self.key_id})

    def read(self, token: str) -> tuple[uuid.UUID, uuid.UUID] | None:
        try:
            data = jwt.decode(
                token,
                self._public,
                algorithms=["EdDSA"],  # fixed here, never taken from the token
                issuer=self._issuer,
                audience=self._audience,
                options={"require": ["exp", "iat", "sub", "sid"]},
            )
            return uuid.UUID(data["sub"]), uuid.UUID(data["sid"])
        except (jwt.PyJWTError, ValueError, TypeError, AttributeError):
            return None

    def jwks(self) -> dict:
        key = {"kty": "OKP", "crv": "Ed25519", "use": "sig", "alg": "EdDSA"}
        return {"keys": [{**key, "kid": self.key_id, "x": self._x}]}
