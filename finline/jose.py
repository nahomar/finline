"""Signed tokens (JWS / JWT) and public keys (JWK), the small part of the JOSE standards this service needs.

Used by the signed record a person keeps in their wallet (credentials.py) and by "Sign in with
Fayda" (esignet.py). Three signature kinds, each a widely used standard:

  EdDSA   Ed25519 keys. This service signs records with it: short keys, fast, no choices to get wrong.
  ES256   ECDSA on the P-256 curve. What most phone wallets use for their own keys.
  RS256   RSA. What Fayda's eSignet uses for its tokens, and what it expects from partners.

Every check that a token is genuine goes through verify(), which never trusts the token's own
header to pick the key: the caller passes the key it expects.
"""
from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature, encode_dss_signature


class JoseError(ValueError):
    """A token or key that cannot be trusted. The message says why."""


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def b64url_decode(text: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except (ValueError, TypeError) as exc:
        raise JoseError("Not valid base64url.") from exc


def _json(data: Any) -> bytes:
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode()


def _int_bytes(n: int, size: int | None = None) -> bytes:
    return n.to_bytes(size or (n.bit_length() + 7) // 8, "big")


# ---- keys ------------------------------------------------------------------------------
def public_jwk(key) -> dict:
    """The public half of a key, as a JWK (RFC 7517)."""
    pub = key.public_key() if hasattr(key, "public_key") else key
    if isinstance(pub, ed25519.Ed25519PublicKey):
        raw = pub.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        return {"kty": "OKP", "crv": "Ed25519", "x": b64url(raw)}
    if isinstance(pub, ec.EllipticCurvePublicKey):
        if not isinstance(pub.curve, ec.SECP256R1):
            raise JoseError("Only the P-256 curve is supported.")
        n = pub.public_numbers()
        return {"kty": "EC", "crv": "P-256", "x": b64url(_int_bytes(n.x, 32)), "y": b64url(_int_bytes(n.y, 32))}
    if isinstance(pub, rsa.RSAPublicKey):
        n = pub.public_numbers()
        return {"kty": "RSA", "n": b64url(_int_bytes(n.n)), "e": b64url(_int_bytes(n.e))}
    raise JoseError("Unsupported key type.")


def key_from_jwk(jwk: dict):
    """A public key from a JWK. Private parts, if present, are ignored."""
    try:
        kty = jwk["kty"]
        if kty == "OKP" and jwk.get("crv") == "Ed25519":
            return ed25519.Ed25519PublicKey.from_public_bytes(b64url_decode(jwk["x"]))
        if kty == "EC" and jwk.get("crv") == "P-256":
            x, y = (int.from_bytes(b64url_decode(jwk[k]), "big") for k in ("x", "y"))
            return ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key()
        if kty == "RSA":
            n, e = (int.from_bytes(b64url_decode(jwk[k]), "big") for k in ("n", "e"))
            if n.bit_length() < 2048:
                raise JoseError("RSA keys must be at least 2048 bits.")
            return rsa.RSAPublicNumbers(e, n).public_key()
    except JoseError:
        raise
    except (KeyError, ValueError, TypeError) as exc:
        raise JoseError(f"Bad key: {exc}") from exc
    raise JoseError("Unsupported key type or curve.")


def thumbprint(jwk: dict) -> str:
    """RFC 7638 thumbprint: a stable id for a public key."""
    members = {"OKP": ("crv", "kty", "x"), "EC": ("crv", "kty", "x", "y"), "RSA": ("e", "kty", "n")}[jwk["kty"]]
    return b64url(hashlib.sha256(_json({k: jwk[k] for k in members})).digest())


def alg_for(key) -> str:
    pub = key.public_key() if hasattr(key, "public_key") else key
    if isinstance(pub, ed25519.Ed25519PublicKey):
        return "EdDSA"
    if isinstance(pub, ec.EllipticCurvePublicKey):
        return "ES256"
    if isinstance(pub, rsa.RSAPublicKey):
        return "RS256"
    raise JoseError("Unsupported key type.")


def load_private_key(pem: bytes | str):
    """A private key as PEM, as a JWK (JSON), or as a JWK encoded in base64 on one line: the form Fayda's
    VeriFayda 2.0 guide gives partners and the test area publishes (section 2.3)."""
    data = pem.encode() if isinstance(pem, str) else pem
    text = data.strip()
    if text.startswith(b"-----BEGIN"):
        return serialization.load_pem_private_key(text, password=None)
    if not text.startswith(b"{"):
        import base64
        try:
            text = base64.b64decode(text + b"=" * (-len(text) % 4)).strip()
        except ValueError as exc:
            raise JoseError("The private key is neither PEM nor a base64 JWK.") from exc
    try:
        jwk = json.loads(text)
        if jwk.get("kty") != "RSA":
            raise JoseError("Only RSA private keys are read from a JWK.")
        n, e, d, p, q = (int.from_bytes(b64url_decode(jwk[k]), "big") for k in ("n", "e", "d", "p", "q"))
    except (KeyError, ValueError, TypeError) as exc:
        raise JoseError(f"Bad private JWK: {exc}") from exc
    if p * q != n:
        raise JoseError("Bad private JWK: p times q is not n.")
    # dp, dq and qi are shortcuts worked out from p, q and d. Work them out again rather than trust the file: the key
    # FaydaVerse's test area publishes (Test Client 1, read 30 November 2026) carries a qi that matches neither
    # convention, and the crypto library refuses an inconsistent key. The key itself (n, e, d, p, q) is sound.
    return rsa.RSAPrivateNumbers(p, q, d, rsa.rsa_crt_dmp1(d, p), rsa.rsa_crt_dmq1(d, q), rsa.rsa_crt_iqmp(p, q),
                                 rsa.RSAPublicNumbers(e, n)).private_key()


def jwe_decrypt(token: str, key) -> bytes:
    """Open a compact JWE (five parts) with our RSA private key: RSA-OAEP or RSA-OAEP-256 for the content key, then
    AES-GCM (A128GCM or A256GCM). VeriFayda 2 v1.8 encrypts user information this way for clients registered for it."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    try:
        h64, ek64, iv64, ct64, tag64 = token.strip().split(".")
        header = json.loads(b64url_decode(h64))
    except ValueError as exc:
        raise JoseError("Not a compact JWE.") from exc
    alg, enc = header.get("alg"), header.get("enc")
    hashes_for = {"RSA-OAEP": hashes.SHA1, "RSA-OAEP-256": hashes.SHA256}
    if alg not in hashes_for or enc not in ("A128GCM", "A256GCM"):
        raise JoseError(f"Unsupported encryption {alg} / {enc}.")
    h = hashes_for[alg]()
    try:
        cek = key.decrypt(b64url_decode(ek64), padding.OAEP(mgf=padding.MGF1(algorithm=h), algorithm=h, label=None))
        if len(cek) != {"A128GCM": 16, "A256GCM": 32}[enc]:
            raise JoseError("Wrong content key length.")
        return AESGCM(cek).decrypt(b64url_decode(iv64), b64url_decode(ct64) + b64url_decode(tag64), h64.encode("ascii"))
    except JoseError:
        raise
    except Exception as exc:   # wrong key, or the message was changed on the way
        raise JoseError("The encrypted answer could not be opened.") from exc


# ---- signing and checking ---------------------------------------------------------------
def _raw_sign(key, alg: str, data: bytes) -> bytes:
    if alg == "EdDSA":
        return key.sign(data)
    if alg == "ES256":
        r, s = decode_dss_signature(key.sign(data, ec.ECDSA(hashes.SHA256())))
        return _int_bytes(r, 32) + _int_bytes(s, 32)
    if alg == "RS256":
        return key.sign(data, padding.PKCS1v15(), hashes.SHA256())
    if alg == "PS256":
        return key.sign(data, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
    raise JoseError(f"Unsupported algorithm {alg}.")


def _raw_verify(pub, alg: str, sig: bytes, data: bytes) -> None:
    try:
        if alg == "EdDSA" and isinstance(pub, ed25519.Ed25519PublicKey):
            pub.verify(sig, data)
        elif alg == "ES256" and isinstance(pub, ec.EllipticCurvePublicKey):
            if len(sig) != 64:
                raise JoseError("Bad ES256 signature length.")
            pub.verify(encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")),
                       data, ec.ECDSA(hashes.SHA256()))
        elif alg == "RS256" and isinstance(pub, rsa.RSAPublicKey):
            pub.verify(sig, data, padding.PKCS1v15(), hashes.SHA256())
        elif alg == "PS256" and isinstance(pub, rsa.RSAPublicKey):
            # RSA-PSS (RFC 7518 3.5): what FaydaVerse's test area signs its ID tokens with (seen 30 November 2026),
            # although NIDP's guide says RS256. Salt length per the RFC: the hash length.
            pub.verify(sig, data, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
        else:
            raise JoseError(f"The algorithm {alg!r} does not match the key.")
    except InvalidSignature as exc:
        raise JoseError("The signature does not match.") from exc


def sign(payload: dict | bytes, key, header: dict | None = None) -> str:
    """A compact JWS. The algorithm follows from the key."""
    head = {"alg": alg_for(key), **(header or {})}   # a header may ask for PS256 with an RSA key
    body = payload if isinstance(payload, bytes) else _json(payload)
    signing_input = f"{b64url(_json(head))}.{b64url(body)}".encode()
    return signing_input.decode() + "." + b64url(_raw_sign(key, head["alg"], signing_input))


def parts(token: str) -> tuple[dict, bytes, bytes, bytes]:
    """(header, payload bytes, signature, signing input) of a compact JWS, without checking it."""
    pieces = token.split(".")
    if len(pieces) != 3:
        raise JoseError("Not a compact JWS.")
    try:
        header = json.loads(b64url_decode(pieces[0]))
    except ValueError as exc:
        raise JoseError("The header is not JSON.") from exc
    if not isinstance(header, dict):
        raise JoseError("The header is not an object.")
    return header, b64url_decode(pieces[1]), b64url_decode(pieces[2]), f"{pieces[0]}.{pieces[1]}".encode()


def verify(token: str, key, *, algs: tuple[str, ...] = ("EdDSA", "ES256", "RS256"), typ: str | None = None) -> tuple[dict, dict]:
    """Check a JWS against the key the caller expects. Returns (header, payload as JSON)."""
    header, body, sig, signing_input = parts(token)
    alg = header.get("alg")
    if alg not in algs:
        raise JoseError(f"The algorithm {alg!r} is not accepted here.")
    if typ is not None and header.get("typ") != typ:
        raise JoseError(f"Expected a token of type {typ!r}.")
    pub = key.public_key() if hasattr(key, "public_key") and not isinstance(key, dict) else key
    if isinstance(pub, dict):
        pub = key_from_jwk(pub)
    _raw_verify(pub, alg, sig, signing_input)
    try:
        payload = json.loads(body)
    except ValueError as exc:
        raise JoseError("The payload is not JSON.") from exc
    if not isinstance(payload, dict):
        raise JoseError("The payload is not an object.")
    return header, payload


def key_for_kid(jwks: dict, kid: str | None):
    """The key with this id from a JWKS. With no id, only a set holding exactly one key is accepted."""
    keys = [k for k in jwks.get("keys", []) if k.get("use", "sig") == "sig"]
    if kid is not None:
        keys = [k for k in keys if k.get("kid") == kid]
    if len(keys) != 1:
        raise JoseError("No single matching key in the key set.")
    return key_from_jwk(keys[0])
