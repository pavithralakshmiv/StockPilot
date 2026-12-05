
from fastapi import Header, HTTPException
from supabase import create_client, Client

from app.core.config import settings


supabase: Client = create_client(
    settings.supabase_url,
    settings.supabase_publishable_key
)


def verify_token(
    authorization: str | None = Header(default=None)
) -> str:
    """Verify the Supabase access token and return the authenticated user ID."""

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing bearer token"
        )

    token = authorization[7:].strip()

    try:
        response = supabase.auth.get_user(token)

        if not response.user:
            raise HTTPException(
                status_code=401,
                detail="Invalid or expired token"
            )

        return str(response.user.id)

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )
