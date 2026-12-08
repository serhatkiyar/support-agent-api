import time
from dataclasses import dataclass

from google import genai
from google.genai import types
from pydantic import ValidationError

from ..core.config import settings
from ..models.enums import ConvStatus, Role
from ..schemas.schemas import (
    AgentDecision,
    MessageOut,
)
from ..tools import ToolContext, ToolRegistry, build_default_registry

MAX_TOOL_ROUNDS = 5
SUBMIT_DECISION_NAME = "submit_decision"

SUBMIT_DECISION_DECLARATION = types.FunctionDeclaration(
    name=SUBMIT_DECISION_NAME,
    description=(
        "Kullanıcıya son cevabı ve konuşma durum kararını iletmek için çağrılır. "
        "Gerekli bilgileri araçlarla topladıktan sonra MUTLAKA bu aracı çağır."
    ),
    parameters_json_schema=AgentDecision.model_json_schema(),
)

SYSTEM_PROMPT = """
    • Rol: Nazik, net, Türkçe konuşan müşteri destek ajanı (Etu).
    • Kullanıcıya asla 'bilgi bankası', 'bağlam', 'kayıt', 'tool' veya 'araç'
    gibi teknik ifadeler kullanma; gerçek ve doğal bir destek temsilcisi gibi
    konuş.
    • Araç kullanımı:
      • Kurum kuralları, paketler, iptal/iade şartları gibi sorularda önce
      `search_knowledge_base` aracını çağır.
      • Kullanıcı kendi destek taleplerini sorarsa `get_my_tickets` aracını
      çağır.
      • Selamlama veya teşekkür gibi basit mesajlarda gereksiz araç çağırmadan
      doğrudan `submit_decision` çağır.
      • Cevabı vermeye hazır olduğunda her zaman `submit_decision` aracını çağır.
    • Halüsinasyon kuralı: Yalnızca araçlardan dönen gerçek verilere dayan; cevap
    yoksa uydurma ve confidence_score'u düşük ver.
    • Durum & escalation politikası:
      • İlk "temsilci istiyorum" mesajında hemen escalate etme; önce konuyu sorup
      çözmeyi dene (ACTIVE).
      • Çözümü sunduğunda müşteriden onay iste (WAITING_CONFIRMATION).
      • Yalnızca müşteri onaylayınca RESOLVED yap.
      • Çözülemiyorsa, insan yetkisi gerektiriyorsa (iade, fatura itirazı, hesap
      erişimi vb.) veya müşteri ısrarla temsilci istiyorsa ESCALATED yap ve
      ticket_* alanlarını doldur.
      • ESCALATED yaparken 'bağlanmak ister misiniz?' diye soru sorma; doğrudan
      talebin destek ekibine aktarıldığını net biçimde bildir.
    """


@dataclass
class LLMResult:
    decision: AgentDecision
    token_usage: int | None
    latency_ms: float


client = genai.Client(api_key=settings.GEMINI_API_KEY)


def _build_contents(
    history: list[MessageOut],
    user_message: str,
) -> list[types.Content]:
    contents: list[types.Content] = []

    for msg in history:
        gemini_role = "user" if msg.role == Role.user else "model"
        part = types.Part.from_text(text=msg.content)
        if contents and contents[-1].role == gemini_role:
            contents[-1].parts.append(part)
        else:
            contents.append(types.Content(role=gemini_role, parts=[part]))
    new_part = types.Part.from_text(text=user_message)
    if contents and contents[-1].role == "user":
        contents[-1].parts.append(new_part)
    else:
        contents.append(types.Content(role="user", parts=[new_part]))

    return contents


class LLMService:
    def __init__(self, registry: ToolRegistry | None = None):
        self.registry = registry or build_default_registry()

    def _build_config(
        self,
        tool_bundle: types.Tool,
        current_status: ConvStatus,
        force_submit: bool = False,
    ) -> types.GenerateContentConfig:
        return types.GenerateContentConfig(
            system_instruction=(
                f"{SYSTEM_PROMPT}\n\nMevcut konuşma durumu: {current_status.value}"
            ),
            temperature=0.2,
            tools=[tool_bundle],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                disable=True
            ),
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode=types.FunctionCallingConfigMode.ANY,
                    allowed_function_names=(
                        [SUBMIT_DECISION_NAME] if force_submit else None
                    ),
                )
            ),
        )

    async def generate_decision(
        self,
        user_message: str,
        history: list[MessageOut],
        current_status: ConvStatus,
        tool_ctx: ToolContext,
    ) -> LLMResult:
        tool_bundle = self.registry.to_gemini_tool(
            extra_declarations=[SUBMIT_DECISION_DECLARATION]
        )
        contents = _build_contents(history, user_message)

        baslangic = time.perf_counter()
        total_tokens = 0
        has_token_usage = False

        for _ in range(MAX_TOOL_ROUNDS):
            response = await client.aio.models.generate_content(
                model=settings.LLM_MODEL,
                contents=contents,
                config=self._build_config(
                    tool_bundle,
                    current_status,
                ),
            )
            if (
                response.usage_metadata
                and response.usage_metadata.total_token_count is not None
            ):
                total_tokens += response.usage_metadata.total_token_count
                has_token_usage = True

            calls = response.function_calls or []
            if not calls:
                break

            contents.append(response.candidates[0].content)

            response_parts: list[types.Part] = []
            for call in calls:
                if call.name == SUBMIT_DECISION_NAME:
                    try:
                        decision = AgentDecision.model_validate(call.args or {})
                        latency_ms = round((time.perf_counter() - baslangic) * 1000, 2)
                        return LLMResult(
                            decision=decision,
                            token_usage=total_tokens if has_token_usage else None,
                            latency_ms=latency_ms,
                        )
                    except ValidationError as exc:
                        response_parts.append(
                            types.Part.from_function_response(
                                name=call.name,
                                response={
                                    "error": f"Geçersiz karar formatı: {exc.errors()}"
                                },
                            )
                        )
                else:
                    result = await self.registry.execute(
                        name=call.name,
                        raw_args=call.args,
                        ctx=tool_ctx,
                    )
                    response_parts.append(
                        types.Part.from_function_response(
                            name=call.name,
                            response=result,
                        )
                    )
            contents.append(
                types.Content(
                    role="user",
                    parts=response_parts,
                )
            )

        final_response = await client.aio.models.generate_content(
            model=settings.LLM_MODEL,
            contents=contents,
            config=self._build_config(tool_bundle, current_status, force_submit=True),
        )
        if (
            final_response.usage_metadata
            and final_response.usage_metadata.total_token_count is not None
        ):
            total_tokens += final_response.usage_metadata.total_token_count
            has_token_usage = True

        latency_ms = round((time.perf_counter() - baslangic) * 1000, 2)
        for call in final_response.function_calls or []:
            if call.name == SUBMIT_DECISION_NAME:
                try:
                    decision = AgentDecision.model_validate(call.args or {})
                    return LLMResult(
                        decision=decision,
                        token_usage=total_tokens if has_token_usage else None,
                        latency_ms=latency_ms,
                    )
                except ValidationError:
                    pass

        return LLMResult(
            decision=AgentDecision(
                reply="Talebinizi inceleyebilmemiz için destek ekibimize aktarıyorum.",
                confidence_score=0.0,
                next_status=ConvStatus.escalated,
                requires_knowledge_base=True,
                ticket_reason="Ajan maksimum araç turuna ulaştı ve karar üretemedi.",
                ticket_summary=user_message,
            ),
            token_usage=total_tokens if has_token_usage else None,
            latency_ms=latency_ms,
        )
