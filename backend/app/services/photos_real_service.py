import httpx
from typing import Any, List, Optional
from datetime import datetime

from app.auth.google_oauth import is_token_expired, refresh_access_token, GoogleOAuthNotConfigured
from app.config import settings

PHOTOS_API_URL = "https://photoslibrary.googleapis.com/v1"


class PhotosService:
    """Real Google Photos Library API integration"""
    
    def __init__(self, token_data: dict[str, Any]):
        self.token_data = token_data
        self._access_token = token_data.get("access_token")
    
    async def _refresh_if_needed(self):
        if is_token_expired(
            self.token_data.get("expires_in", 3600),
            datetime.fromisoformat(self.token_data.get("issued_at", datetime.utcnow().isoformat()))
        ):
            if "refresh_token" in self.token_data:
                new_tokens = await refresh_access_token(self.token_data["refresh_token"])
                self.token_data.update(new_tokens)
                self._access_token = new_tokens.get("access_token")
    
    async def _get_headers(self) -> dict[str, str]:
        await self._refresh_if_needed()
        return {"Authorization": f"Bearer {self._access_token}"}
    
    async def list_media_items(
        self,
        page_size: int = 100,
        page_token: Optional[str] = None
    ) -> dict[str, Any]:
        """List media items"""
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            
            body = {
                "pageSize": page_size,
            }
            if page_token:
                body["pageToken"] = page_token
            
            response = await client.post(
                f"{PHOTOS_API_URL}/mediaItems:search",
                headers=headers,
                json=body,
            )
            response.raise_for_status()
            return response.json()
    
    async def get_media_item(self, media_item_id: str) -> dict[str, Any]:
        """Get media item details"""
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            
            response = await client.get(
                f"{PHOTOS_API_URL}/mediaItems/{media_item_id}",
                headers=headers,
            )
            response.raise_for_status()
            return response.json()
    
    async def download_media(self, base_url: str) -> bytes:
        """Download media item"""
        async with httpx.AsyncClient() as client:
            response = await client.get(base_url)
            response.raise_for_status()
            return response.content
    
    async def get_albums(self, page_size: int = 50, page_token: Optional[str] = None) -> dict[str, Any]:
        """List albums"""
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            
            params = {
                "pageSize": page_size,
            }
            if page_token:
                params["pageToken"] = page_token
            
            response = await client.get(
                f"{PHOTOS_API_URL}/albums",
                headers=headers,
                params=params,
            )
            response.raise_for_status()
            return response.json()
