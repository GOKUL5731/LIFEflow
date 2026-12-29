import httpx
from datetime import datetime
from typing import Any

from app.auth.google_oauth import (
    exchange_code_for_tokens,
    get_user_info,
    GoogleOAuthNotConfigured,
    is_token_expired,
    refresh_access_token,
)


PHOTOS_API_URL = "https://photoslibrary.googleapis.com/v1"


class PhotosNotConfigured(RuntimeError):
    pass


class PhotosService:
    PHOTOS_READONLY_SCOPE = "https://www.googleapis.com/auth/photoslibrary.readonly"
    
    def __init__(self, token_data: dict[str, Any] | None = None):
        self.token_data = token_data
        self._access_token = None
        if token_data:
            self._access_token = token_data.get("access_token")
    
    async def _refresh_if_needed(self) -> None:
        if not self.token_data:
            raise PhotosNotConfigured("No token data available.")
        
        if "expires_at" in self.token_data:
            expires_at = self.token_data["expires_at"]
            if datetime.fromisoformat(expires_at) < datetime.utcnow():
                if "refresh_token" in self.token_data:
                    new_tokens = await refresh_access_token(self.token_data["refresh_token"])
                    self.token_data.update(new_tokens)
                    self._access_token = new_tokens.get("access_token")
    
    async def _get_headers(self) -> dict[str, str]:
        await self._refresh_if_needed()
        return {"Authorization": f"Bearer {self._access_token}"}
    
    async def list_albums(self, page_size: int = 20) -> list[dict[str, Any]]:
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            response = await client.get(
                f"{PHOTOS_API_URL}/albums",
                headers=headers,
                params={"pageSize": page_size},
            )
            response.raise_for_status()
            data = response.json()
            return data.get("albums", [])
    
    async def list_media_items(self, page_size: int = 25) -> list[dict[str, Any]]:
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            response = await client.get(
                f"{PHOTOS_API_URL}/mediaItems",
                headers=headers,
                params={"pageSize": page_size},
            )
            response.raise_for_status()
            data = response.json()
            return data.get("mediaItems", [])
    
    async def get_media_item(self, media_item_id: str) -> dict[str, Any]:
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            response = await client.get(
                f"{PHOTOS_API_URL}/mediaItems/{media_item_id}",
                headers=headers,
            )
            response.raise_for_status()
            return response.json()
    
    async def download_media_item(self, base_url: str) -> bytes:
        async with httpx.AsyncClient() as client:
            response = await client.get(base_url)
            response.raise_for_status()
            return response.content
    
    async def search_media(self, query: str = "", page_size: int = 25) -> list[dict[str, Any]]:
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            body = {"pageSize": page_size}
            if query:
                body["filters"] = {"contentFilter": {"includedContentCategories": [query]}}
            
            response = await client.post(
                f"{PHOTOS_API_URL}/mediaItems:search",
                headers=headers,
                json=body,
            )
            response.raise_for_status()
            data = response.json()
            return data.get("mediaItems", [])
