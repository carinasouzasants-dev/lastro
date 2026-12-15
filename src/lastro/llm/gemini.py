import time
from collections.abc import Callable

import httpx2
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from lastro.llm.provider import LlmBadOutput, LlmNotConfigured, LlmResult, LlmUnavailable

RETRY_WAITS = (1, 2, 4)
_TRANSIENT_CODES = {408, 429, 500, 502, 503, 504}
_NETWORK = (httpx2.HTTPError, OSError, TimeoutError)


class GeminiProvider:
    def __init__(self, api_key: str | None, model: str, client=None,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.api_key = api_key
        self.model = model
        self._client = client
        self._sleep = sleep

    def _get_client(self):
        if not self.api_key:
            raise LlmNotConfigured("A chave do Gemini não está configurada.")
        if self._client is None:
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def generate_json(self, prompt: str, schema: type[BaseModel]) -> LlmResult:
        client = self._get_client()
        config = types.GenerateContentConfig(response_mime_type="application/json",
                                             response_json_schema=schema.model_json_schema(), temperature=0)
        last: Exception | None = None
        for attempt in range(len(RETRY_WAITS) + 1):
            if attempt:
                self._sleep(RETRY_WAITS[attempt - 1])
            start = time.monotonic()
            try:
                response = client.models.generate_content(model=self.model, contents=prompt, config=config)
            except errors.APIError as e:
                if e.code in _TRANSIENT_CODES:
                    last = e
                    continue
                raise LlmBadOutput(f"Gemini recusou o pedido ({e.code}).") from e
            except _NETWORK as e:
                last = e
                continue
            latency = int((time.monotonic() - start) * 1000)
            try:
                data = schema.model_validate_json(response.text or "").model_dump(mode="json")
            except ValidationError as e:
                raise LlmBadOutput("O modelo devolveu uma resposta fora do formato.") from e
            usage = getattr(response, "usage_metadata", None)
            return LlmResult(data=data, model=self.model,
                             prompt_tokens=getattr(usage, "prompt_token_count", None),
                             output_tokens=getattr(usage, "candidates_token_count", None), latency_ms=latency)
        raise LlmUnavailable(f"Gemini indisponível: {last}") from last
