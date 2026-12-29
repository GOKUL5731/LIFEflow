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


GMAIL_API_URL = "https://www.googleapis.com/gmail/v1/users"


class GmailNotConfigured(RuntimeError):
    pass


class GmailService:
    GMAIL_READONLY_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
    
    def __init__(self, token_data: dict[str, Any] | None = None):
        self.token_data = token_data
        self._access_token = None
        if token_data:
            self._access_token = token_data.get("access_token")
    
    async def _refresh_if_needed(self) -> None:
        if not self.token_data:
            raise GmailNotConfigured("No token data available.")
        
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
    
    async def list_messages(self, user_id: str = "me", max_results: int = 10, query: str = "") -> list[dict[str, Any]]:
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            params = {"maxResults": max_results}
            if query:
                params["q"] = query
            
            response = await client.get(
                f"{GMAIL_API_URL}/{user_id}/messages",
                headers=headers,
                params=params,
            )
            response.raise_for_status()
            data = response.json()
            return data.get("messages", [])
    
    async def get_message(self, message_id: str, user_id: str = "me") -> dict[str, Any]:
        async with httpx.AsyncClient() as client:
            headers = await self._get_headers()
            response = await client.get(
                f"{GMAIL_API_URL}/{user_id}/messages/{message_id}",
                headers=headers,
            )
            response.raise_for_status()
            return response.json()
    
    async def get_message_content(self, message_id: str, user_id: str = "me") -> dict[str, str]:
        message = await self.get_message(message_id, user_id)
        
        subject = ""
        body = ""
        
        for header in message.get("payload", {}).get("headers", []):
            if header["name"].lower() == "subject":
                subject = header["value"]
        
        payload = message.get("payload", {})
        
        if "parts" in payload:
            for part in payload["parts"]:
                if part.get("mimeType") == "text/plain":
                    data = part.get("body", {}).get("data", "")
                    if data:
                        import base64
                        body = base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")
                        break
        else:
            data = payload.get("body", {}).get("data", "")
            if data:
                import base64
                body = base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")
        
        return {
            "id": message["id"],
            "thread_id": message.get("threadId", ""),
            "subject": subject,
            "body": body,
            "date": message.get("internalDate"),
        }
    
    async def search_important_emails(self, user_id: str = "me", days: int = 7) -> list[dict[str, str]]:
        query = f"newer_than:{days}d"
        messages = await self.list_messages(user_id, max_results=50, query=query)
        
        contents = []
        for msg in messages[:20]:
            try:
                content = await self.get_message_content(msg["id"], user_id)
                contents.append(content)
            except Exception:
                continue
        
        return contents
