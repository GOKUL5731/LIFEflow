import secrets
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import settings


GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"

# OAuth scopes
SCOPE_OPENID = "openid email profile"
SCOPE_DRIVE_READONLY = "https://www.googleapis.com/auth/drive.readonly"
SCOPE_DRIVE_FILE = "https://www.googleapis.com/auth/drive.file"
SCOPE_DRIVE_FULL = "https://www.googleapis.com/auth/drive"
SCOPE_GMAIL_READONLY = "https://www.googleapis.com/auth/gmail.readonly"
SCOPE_PHOTOS_READONLY = "https://www.googleapis.com/auth/photoslibrary.readonly"


class GoogleOAuthNotConfigured(RuntimeError):
    pass


def google_oauth_configured() -> bool:
    return bool(settings.google_client_id and settings.google_client_secret)


def build_google_auth_url(
    redirect_uri: str,
    state: str,
    scopes: list[str],
    prompt: str = "consent",
    access_type: str = "offline"
) -> str:
    if not google_oauth_configured():
        raise GoogleOAuthNotConfigured("Google OAuth is not configured.")
    
    query = urlencode({
        "client_id": settings.google_client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "access_type": access_type,
        "prompt": prompt,
        "state": state,
    })
    return f"{GOOGLE_AUTH_URL}?{query}"


def build_identity_auth_url(redirect_uri: str, state: str) -> str:
    """Build auth URL for Google identity (openid, email, profile)"""
    return build_google_auth_url(
        redirect_uri,
        state,
        [SCOPE_OPENID],
        prompt="consent"
    )


def build_drive_auth_url(redirect_uri: str, state: str) -> str:
    """Build auth URL for Google Drive management across authorized My Drive files."""
    return build_google_auth_url(
        redirect_uri,
        state,
        [SCOPE_OPENID, SCOPE_DRIVE_FULL],
        prompt="consent"
    )


def build_gmail_auth_url(redirect_uri: str, state: str) -> str:
    """Build auth URL for Gmail (read-only)"""
    return build_google_auth_url(
        redirect_uri,
        state,
        [SCOPE_OPENID, SCOPE_GMAIL_READONLY],
        prompt="consent"
    )


def build_photos_auth_url(redirect_uri: str, state: str) -> str:
    """Build auth URL for Google Photos (read-only)"""
    return build_google_auth_url(
        redirect_uri,
        state,
        [SCOPE_OPENID, SCOPE_PHOTOS_READONLY],
        prompt="consent"
    )


def build_full_auth_url(redirect_uri: str, state: str) -> str:
    """Build auth URL for all services"""
    return build_google_auth_url(
        redirect_uri,
        state,
        [SCOPE_OPENID, SCOPE_DRIVE_FULL, SCOPE_GMAIL_READONLY, SCOPE_PHOTOS_READONLY],
        prompt="consent"
    )


async def exchange_code_for_tokens(code: str, redirect_uri: str) -> dict[str, Any]:
    if not google_oauth_configured():
        raise GoogleOAuthNotConfigured("Google OAuth is not configured.")
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        response.raise_for_status()
        return response.json()


async def refresh_access_token(refresh_token: str) -> dict[str, Any]:
    if not google_oauth_configured():
        raise GoogleOAuthNotConfigured("Google OAuth is not configured.")
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        response.raise_for_status()
        return response.json()


async def get_user_info(access_token: str) -> dict[str, Any]:
    async with httpx.AsyncClient() as client:
        response = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        return response.json()


def generate_oauth_state() -> str:
    return secrets.token_urlsafe(32)


def is_token_expired(expires_in: int, issued_at: datetime) -> bool:
    expiry_time = issued_at + timedelta(seconds=expires_in)
    return datetime.utcnow() >= expiry_time - timedelta(minutes=5)


async def exchange_code_for_tokens(code: str, redirect_uri: str) -> dict[str, Any]:
    if not google_oauth_configured():
        raise GoogleOAuthNotConfigured("Google OAuth is not configured.")
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        response.raise_for_status()
        return response.json()


async def refresh_access_token(refresh_token: str) -> dict[str, Any]:
    if not google_oauth_configured():
        raise GoogleOAuthNotConfigured("Google OAuth is not configured.")
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        response.raise_for_status()
        return response.json()


async def get_user_info(access_token: str) -> dict[str, Any]:
    async with httpx.AsyncClient() as client:
        response = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        return response.json()


def generate_oauth_state() -> str:
    return secrets.token_urlsafe(32)


def is_token_expired(expires_in: int, issued_at: datetime) -> bool:
    expiry_time = issued_at + timedelta(seconds=expires_in)
    return datetime.utcnow() >= expiry_time - timedelta(minutes=5)
