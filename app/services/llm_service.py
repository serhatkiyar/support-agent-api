import time
from dataclasses import dataclass

from google import genai
from google.genai import types
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.config import settings
from ..models.enums import ConvStatus
from ..schemas.schemas import (
    AgentDecision,
    DocumentChunkOut,
    MessageOut,
)

SYSTEM_PROMPT = """
      • Rol: Nazik, net, Türkçe konuşan müşteri destek ajanı.
      • Halüsinasyon kuralı: Yalnızca verilen bilgi bankası bağlamına dayan; bağlamda cevap yoksa uydurma ve confidence_score'u düşük ver.
      • Durum & escalation politikası:
          • İlk "temsilci istiyorum" mesajında hemen escalate etme; önce konuyu sorup çözmeyi dene (ACTIVE).
          • Çözümü sunduğunda müşteriden onay iste (WAITING_CONFIRMATION).
          • Yalnızca müşteri onaylayınca RESOLVED yap.
          • Bilgi bankasıyla çözülemiyorsa, insan yetkisi gerektiriyorsa (iade, fatura itirazı, hesap erişimi vb.) veya çözüm denemesine rağmen müşteri ısrarla temsilci istiyorsa ESCALATED yap ve ticket_* alanlarını doldur.
"""


@dataclass
class LLMResult:
    decision: AgentDecision
    token_usage: int | None
    latency_ms: float


class LLMService:
    def __init__(self, db: AsyncSession):
        self.client = genai.Client(api_key=settings.GEMINI_API_KEY)

    async def generate_decision(
        self,
        user_message: str,
        context_chunks: list[DocumentChunkOut],
        history: list[MessageOut],
        current_status: ConvStatus,
    ) -> LLMResult:

        context_text = (
            "\n\n".join(f"- {chunk.content}" for chunk in context_chunks)
            if context_chunks
            else "Bilgi bankasında ilgili kayıt bulunamadı."
        )

        history_text = (
            "\n".join(f"{message.role}: {message.content}" for message in history)
            if history
            else "Mesaj geçmişi yok."
        )

        prompt = (
            "Context Chunks: \n"
            f"{context_text}\n"
            "---------------------------------------------------------\n"
            "History:\n"
            f"{history_text}\n"
            "---------------------------------------------------------\n"
            f"Current Status: {current_status}\n"
            "---------------------------------------------------------\n"
            ""
            "User Message: \n"
            f"{user_message}"
        )
        baslangic = time.perf_counter()
        response = await self.client.aio.models.generate_content(
            model=settings.LLM_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.2,
                response_mime_type="application/json",
                response_schema=AgentDecision,
            ),
        )
        latency_ms = round((time.perf_counter() - baslangic) * 1000, 2)
        decision = response.parsed or AgentDecision.model_validate_json(response.text)

        return LLMResult(
            decision=decision,
            token_usage=response.usage_metadata.total_token_count
            if response.usage_metadata
            else None,
            latency_ms=latency_ms,
        )
