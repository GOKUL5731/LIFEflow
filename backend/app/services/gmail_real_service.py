import httpx
from typing import Any, List, Optional
from datetime import datetime

from app.auth.google_oauth import is_token_expired, refresh_access_token, GoogleOAuthNotConfigured
from app.config import settings

GMAIL_API_URL = "https://www.googleapis.com/gmail/v1/users"


class GmailService:
    """Real Gmail API integration"""
    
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
    
    async def list_messages(
        self,
        query: str = "",
        max_results: int = 50,
        page_token: Optional[str] = None
    ) -> dict[str, Any]:
        """List Gmail messages"""
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            
            params = {
                "maxResults": max_results,
                "q": query,
            }
            if page_token:
                params["pageToken"] = page_token
            
            response = await client.get(
                f"{GMAIL_API_URL}/me/messages",
                headers=headers,
                params=params,
            )
            response.raise_for_status()
            return response.json()
    
    async def get_message(self, message_id: str) -> dict[str, Any]:
        """Get full message with metadata"""
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            
            response = await client.get(
                f"{GMAIL_API_URL}/me/messages/{message_id}",
                headers=headers,
                params={"format": "full"},
            )
            response.raise_for_status()
            return response.json()
    
    async def get_message_body(self, message_id: str) -> str:
        """Extract message body text"""
        message = await self.get_message(message_id)
        
        # Try to get body from payload
        payload = message.get("payload", {})
        parts = payload.get("parts", [])
        
        if not parts:
            # Single part message
            body_data = payload.get("body", {})
            if body_data.get("data"):
                import base64
                return base64.urlsafe_b64decode(body_data["data"]).decode("utf-8", errors="ignore")
        
        # Multi-part message - get text/plain part
        text_body = ""
        for part in parts:
            mime_type = part.get("mimeType", "")
            if "text/plain" in mime_type:
                body_data = part.get("body", {})
                if body_data.get("data"):
                    import base64
                    text_body = base64.urlsafe_b64decode(body_data["data"]).decode("utf-8", errors="ignore")
                    break
        
        return text_body
    
    async def get_attachments(self, message_id: str) -> List[dict[str, Any]]:
        """Get message attachments"""
        message = await self.get_message(message_id)
        attachments = []
        
        payload = message.get("payload", {})
        parts = payload.get("parts", [])
        
        def extract_parts(part_list):
            for part in part_list:
                if part.get("filename"):
                    attachments.append({
                        "filename": part["filename"],
                        "attachment_id": part.get("body", {}).get("attachmentId"),
                        "size": part.get("body", {}).get("size"),
                        "mime_type": part.get("mimeType"),
                    })
                if part.get("parts"):
                    extract_parts(part["parts"])
        
        extract_parts(parts)
        return attachments
    
    async def get_attachment(self, message_id: str, attachment_id: str) -> bytes:
        """Download attachment"""
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            
            response = await client.get(
                f"{GMAIL_API_URL}/me/messages/{message_id}/attachments/{attachment_id}",
                headers=headers,
            )
            response.raise_for_status()
            return response.content
