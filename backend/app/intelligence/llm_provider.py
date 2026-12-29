from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from pydantic import BaseModel


class LLMMessage(BaseModel):
    role: str  # system, user, assistant
    content: str


class LLMResponse(BaseModel):
    content: str
    model: str
    provider: str
    tokens_used: Optional[int] = None


class LLMProvider(ABC):
    """Abstract base class for LLM providers"""
    
    @abstractmethod
    async def chat_completion(
        self,
        messages: List[LLMMessage],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        pass
    
    @abstractmethod
    def is_configured(self) -> bool:
        pass


class DeterministicFallbackProvider(LLMProvider):
    """Fallback provider that uses deterministic logic instead of LLM"""
    
    def is_configured(self) -> bool:
        return True
    
    async def chat_completion(
        self,
        messages: List[LLMMessage],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        # Extract the last user message
        user_message = ""
        for msg in reversed(messages):
            if msg.role == "user":
                user_message = msg.content
                break
        
        # Simple keyword-based responses
        user_lower = user_message.lower()
        
        if "what am i missing" in user_lower or "missing" in user_lower:
            return LLMResponse(
                content="Based on your records, please check your upcoming deadlines, pending tasks, and incomplete document requirements. Use the Timeline and Attention views to see what needs attention.",
                model="deterministic",
                provider="fallback"
            )
        elif "how much" in user_lower and "spend" in user_lower:
            return LLMResponse(
                content="I can help you check your expenses. Please use the Finance section to view your spending breakdown by category and time period.",
                model="deterministic",
                provider="fallback"
            )
        elif "warranty" in user_lower or "expire" in user_lower:
            return LLMResponse(
                content="Check your Assets and Warranty sections to see which warranties are expiring soon. Set up reminders for proactive warranty claims.",
                model="deterministic",
                provider="fallback"
            )
        elif "document" in user_lower or "certificate" in user_lower:
            return LLMResponse(
                content="Use the Documents section to search for your files. You can search by name, type, or content using the search bar.",
                model="deterministic",
                provider="fallback"
            )
        else:
            return LLMResponse(
                content="I'm currently running in deterministic mode. For full AI assistance, please configure an LLM provider. I can help you search your records, check your timeline, and manage your documents.",
                model="deterministic",
                provider="fallback"
            )


class OllamaProvider(LLMProvider):
    """Ollama provider for local LLM inference"""
    
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama2"):
        self.base_url = base_url
        self.model = model
    
    def is_configured(self) -> bool:
        import httpx
        try:
            with httpx.Client(timeout=2.0) as client:
                response = client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                names = {entry.get("name") for entry in response.json().get("models", [])
                         if isinstance(entry, dict)}
                return self.model in names or (":" not in self.model and f"{self.model}:latest" in names)
        except (httpx.HTTPError, ValueError, AttributeError, TypeError):
            return False
    
    async def chat_completion(
        self,
        messages: List[LLMMessage],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        import httpx
        
        # Convert messages to Ollama format
        ollama_messages = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": ollama_messages,
                    "stream": False,
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens or 2048,
                    }
                },
                timeout=60.0
            )
            response.raise_for_status()
            data = response.json()
            
            return LLMResponse(
                content=data.get("message", {}).get("content", ""),
                model=self.model,
                provider="ollama",
                tokens_used=data.get("eval_count", 0) + data.get("prompt_eval_count", 0)
            )


class OpenAIProvider(LLMProvider):
    """OpenAI provider for cloud LLM"""
    
    def __init__(self, api_key: str, model: str = "gpt-3.5-turbo"):
        self.api_key = api_key
        self.model = model
    
    def is_configured(self) -> bool:
        return bool(self.api_key)
    
    async def chat_completion(
        self,
        messages: List[LLMMessage],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        import httpx
        
        openai_messages = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": openai_messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens or 2048,
                },
                timeout=60.0
            )
            response.raise_for_status()
            data = response.json()
            
            return LLMResponse(
                content=data["choices"][0]["message"]["content"],
                model=self.model,
                provider="openai",
                tokens_used=data["usage"]["total_tokens"]
            )


class LLMProviderFactory:
    """Factory for creating LLM providers"""
    
    @staticmethod
    def create_provider(provider_type: str, config: Dict[str, Any]) -> LLMProvider:
        if provider_type == "ollama":
            return OllamaProvider(
                base_url=config.get("base_url", "http://localhost:11434"),
                model=config.get("model", "llama2")
            )
        elif provider_type == "openai":
            return OpenAIProvider(
                api_key=config.get("api_key", ""),
                model=config.get("model", "gpt-3.5-turbo")
            )
        else:
            return DeterministicFallbackProvider()
    
    @staticmethod
    def get_default_provider() -> LLMProvider:
        """Get a working provider, trying options in order"""
        # Try Ollama first (local)
        import os
        ollama = OllamaProvider(model=os.getenv("LIFEFLOW_OLLAMA_MODEL") or "llama2")
        if ollama.is_configured():
            return ollama
        
        # Try OpenAI if configured
        from app.config import settings
        if hasattr(settings, 'openai_api_key') and settings.openai_api_key:
            return OpenAIProvider(api_key=settings.openai_api_key)
        
        # Fallback to deterministic
        return DeterministicFallbackProvider()
