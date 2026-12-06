
"""Verify Supabase Auth access tokens (HS256 shared secret or asymmetric JWKS)."""

import logging

import jwt
from jwt import PyJWKClient

from .common import ApiError
from .config import get_settings

log = logging.getLogger("stockpilot.auth")

_jwks = None


def _jwks_client():
    global _jwks

    settings = get_settings()

    if _jwks is None:
        if not settings.supabase_url:
            raise ApiError(
                500,
                "server_misconfigured",
                "SUPABASE_URL is not configured on the server.",
            )

        _jwks = PyJWKClient(
            f"{settings.supabase_url}/auth/v1/.well-known/jwks.json",
            cache_keys=True,
        )

    return _jwks


def decode_token(token: str) -> dict:
    settings = get_settings()

    try:
        # Identify the token signing algorithm.
        algorithm = jwt.get_unverified_header(token).get("alg")

        if algorithm == "HS256":
            if not settings.jwt_secret:
                raise ApiError(
                    500,
                    "server_misconfigured",
                    "SUPABASE_JWT_SECRET is not configured on the server.",
                )

            return jwt.decode(
                token,
                settings.jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
                leeway=60,
            )

        # Verify tokens signed using Supabase asymmetric signing keys.
        signing_key = _jwks_client().get_signing_key_from_jwt(token).key

        return jwt.decode(
            token,
            signing_key,
            algorithms=[algorithm],
            audience="authenticated",
            leeway=60,
        )

    except jwt.ExpiredSignatureError:
        raise ApiError(
            401,
            "token_expired",
            "Your session has expired. Please sign in again.",
        )

    except jwt.ImmatureSignatureError:
        log.warning("Token issued in the future beyond allowed clock tolerance.")
        raise ApiError(
            401,
            "token_not_yet_valid",
            "Authentication token is not yet valid. Check system clock synchronization.",
        )

    except jwt.PyJWTError as error:
        log.warning("Token rejected: %s", type(error).__name__)
        raise ApiError(
            401,
            "token_invalid",
            "Invalid authentication token.",
        )
