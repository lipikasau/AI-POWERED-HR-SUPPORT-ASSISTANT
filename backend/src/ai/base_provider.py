from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class AIResponse:
    """Standardized response returned by every AI provider implementation."""

    answer: str
    intent: str = "general_hr_query"
    confidence: float = 0.0
    sources: list[dict] = field(default_factory=list)
    needs_escalation: bool = False
    suggested_category: str = "Other"
    provider_name: str = "mock"
    provider_label: str = "Mock AI Provider (Demo)"
    is_mock: bool = True
    session_id: str | None = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "answer": self.answer,
            "intent": self.intent,
            "confidence": round(float(self.confidence), 3),
            "sources": self.sources,
            "needs_escalation": bool(self.needs_escalation),
            "suggested_category": self.suggested_category,
            "provider_name": self.provider_name,
            "provider_label": self.provider_label,
            "is_mock": bool(self.is_mock),
            "session_id": self.session_id,
            "metadata": self.metadata,
        }


class AIProviderError(Exception):
    """Raised when a live AI provider encounters a configuration or API error."""


class AIProvider(ABC):
    """Abstract base class for HR Support Assistant AI providers."""

    provider_name: str = "base"
    provider_label: str = "Base AI Provider"
    is_mock: bool = False

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if all required credentials/settings are present."""

    @abstractmethod
    def generate_response(
        self,
        message: str,
        retrieved_chunks: list[dict],
        conversation_history: list[dict] | None = None,
        session_id: str | None = None,
    ) -> AIResponse:
        """Generate an HR assistant response using retrieved context."""

    def close_session(self, session_id: str | None) -> None:
        """Optional hook to clean up remote provider sessions."""
        return None
