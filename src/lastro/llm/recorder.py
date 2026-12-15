import time
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.orm import Session

from lastro.llm.provider import LlmProvider, LlmResult
from lastro.models import LlmCall


def call_llm(session: Session, provider: LlmProvider, *, prompt: str, schema: type[BaseModel], purpose: str,
             prompt_version: str, document_id: UUID | None) -> LlmResult:
    """Chama o modelo e registra a chamada, com sucesso ou erro. O prompt não é gravado."""
    start = time.monotonic()
    try:
        result = provider.generate_json(prompt, schema)
    except Exception as e:
        session.add(LlmCall(document_id=document_id, purpose=purpose, model=getattr(provider, "model", "?"),
                            prompt_version=prompt_version, latency_ms=int((time.monotonic() - start) * 1000),
                            ok=False, error=f"{type(e).__name__}: {e}"[:500]))
        session.flush()
        raise
    session.add(LlmCall(document_id=document_id, purpose=purpose, model=result.model, prompt_version=prompt_version,
                        prompt_tokens=result.prompt_tokens, output_tokens=result.output_tokens,
                        latency_ms=result.latency_ms, ok=True))
    session.flush()
    return result


def get_provider(settings) -> LlmProvider:
    if settings.llm_provider == "fake":
        from lastro.llm.demo import demo_provider

        return demo_provider(settings.demo_gabarito) if settings.demo_gabarito else demo_provider()
    from lastro.llm.gemini import GeminiProvider

    return GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_model)
