"""The AI behind the staff: Claude through the Anthropic SDK, other providers through their OpenAI-compatible API."""

import asyncio
import json
import logging

import anthropic
import httpx

log = logging.getLogger(__name__)

# On a safety decline the API re-runs the request on a fallback model inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


# Between the part of a system prompt that stays the same for a while (the staff context) and the part that changes
# (time of day, the task, the data). The part before it is cached on its own, so every task shares it.
CACHE_SPLIT = "\n\n\x1ecache-split\x1e\n\n"


def system_blocks(system: str) -> list[dict]:
    """The system prompt as text blocks, with a cache breakpoint after the shared part and after the whole prompt
    (so a second message in the same chat reads the data and the task from the cache too)."""
    parts = [p for p in system.split(CACHE_SPLIT) if p.strip()]
    return [{"type": "text", "text": p, "cache_control": {"type": "ephemeral"}} for p in parts[:2]] + \
        [{"type": "text", "text": p} for p in parts[2:]]


INCOMPLETE = "The coach returned an incomplete answer, please try again."


class LLMError(RuntimeError):
    pass


class _Transient(LLMError):
    """A failure that's worth one more try: an empty or unreadable answer, a server error or a timeout."""

    def __init__(self, message: str, cut: bool = False):
        super().__init__(message)
        self.cut = cut  # the answer ran out of tokens: the next try gets more room


class LLM:
    MAX_ROOM = 21000  # above this the SDK only accepts streaming requests

    def __init__(self, api_key: str, model: str):
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model

    async def _create(self, system: str, messages: list[dict], effort: str, max_tokens: int,
                      output_format: dict | None = None):
        output_config: dict = {"effort": effort}
        if output_format:
            output_config["format"] = output_format
        kwargs = dict(
            model=self.model,
            max_tokens=max_tokens,
            system=system_blocks(system),
            messages=messages,
            output_config=output_config,
        )
        try:
            if self.model.startswith(("claude-opus-5", "claude-sonnet-5-5", "claude-fable-5")):
                resp = await self.client.beta.messages.create(betas=[FALLBACK_BETA], fallbacks="default", **kwargs)
            else:
                resp = await self.client.messages.create(**kwargs)
        except anthropic.AuthenticationError as e:
            raise LLMError("The Anthropic API key was rejected. Check it on the add-on Configuration tab.") from e
        except anthropic.RateLimitError as e:
            raise LLMError("Claude API rate limit reached, try again in a minute.") from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"Claude API error {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise LLMError("Could not reach the Claude API (network problem).") from e

        if resp.stop_reason == "refusal":
            raise LLMError("Claude declined this request.")
        if resp.stop_reason == "max_tokens":
            log.warning("Response hit max_tokens (%s)", max_tokens)
        u = resp.usage
        log.info("LLM usage: in=%s cache_write=%s cache_read=%s out=%s", u.input_tokens,
                 getattr(u, "cache_creation_input_tokens", 0), getattr(u, "cache_read_input_tokens", 0), u.output_tokens)
        return resp

    @staticmethod
    def _text(resp) -> str:
        return "".join(b.text for b in resp.content if b.type == "text").strip()

    async def text(self, system: str, messages: list[dict], effort: str = "medium", max_tokens: int = 8000) -> str:
        return self._text(await self._create(system, messages, effort, max_tokens))

    async def json(self, system: str, messages: list[dict], schema: dict, effort: str = "medium",
                   max_tokens: int = 16000) -> dict:
        for attempt in (1, 2):
            resp = await self._create(system, messages, effort, max_tokens, {"type": "json_schema", "schema": schema})
            try:
                return parse_object(self._text(resp))
            except LLMError as e:
                cut = resp.stop_reason == "max_tokens"
                log.warning("Unreadable answer (stop reason %s, attempt %s): %s", resp.stop_reason, attempt, e.__cause__ or e)
                if attempt == 2:
                    raise
                if cut:  # thinking counts towards the limit too
                    max_tokens = max(max_tokens, min(max_tokens * 2 + 4000, self.MAX_ROOM))


class OpenAICompatibleLLM:
    """Mistral, OpenAI and Gemini through their OpenAI-compatible chat completions endpoint."""

    def __init__(self, provider: str, api_key: str, model: str):
        from .models import PROVIDERS
        self.spec = PROVIDERS[provider]
        self.name = self.spec["label"]
        self.model = model
        self.client = httpx.AsyncClient(base_url=self.spec["base_url"], timeout=httpx.Timeout(600, connect=20),
                                        headers={"Authorization": f"Bearer {api_key}"})

    @staticmethod
    def _flatten(content) -> str:
        if isinstance(content, str):
            return content
        return "\n\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")

    async def _complete(self, system: str, messages: list[dict], effort: str, max_tokens: int,
                        response_format: dict | None = None) -> str:
        # Mistral in particular now and then answers with nothing, with half a JSON object or with a passing server
        # error: try once more.
        for attempt in (1, 2):
            try:
                return await self._complete_once(system, messages, effort, max_tokens, response_format)
            except _Transient as e:
                if attempt == 2:
                    raise LLMError(str(e)) from e
                if e.cut:  # double the whole room, thinking included
                    max_tokens = max_tokens * 2 + self.spec.get("thinking_headroom", 0)
                log.warning("%s (trying once more%s)", e, ", with more room" if e.cut else "")
                await asyncio.sleep(2)

    async def _complete_once(self, system: str, messages: list[dict], effort: str, max_tokens: int,
                             response_format: dict | None = None) -> str:
        body: dict = {
            "model": self.model,
            "messages": [{"role": "system", "content": system.replace(CACHE_SPLIT, "\n\n")}]
                        + [{"role": m["role"], "content": self._flatten(m["content"])} for m in messages],
        }
        if self.spec["reasoning"]:
            body["reasoning_effort"] = effort
            max_tokens += 16000  # thinking tokens count towards the limit
        else:
            max_tokens += self.spec.get("thinking_headroom", 0)
        body[self.spec["max_tokens_field"]] = max_tokens
        if response_format:
            body["response_format"] = response_format
        try:
            r = await self.client.post("/chat/completions", json=body)
        except httpx.TimeoutException as e:
            raise _Transient(f"{self.name} took too long to answer, please try again.") from e
        except httpx.HTTPError as e:
            raise LLMError(f"Could not reach {self.name} (network problem).") from e
        if r.status_code in (401, 403):
            raise LLMError(f"The {self.name} API key was rejected. Check it on the add-on Configuration tab.")
        if r.status_code == 429:
            raise LLMError(f"{self.name} rate limit or quota reached, try again later.")
        if r.status_code == 404:
            raise LLMError(f"{self.name} doesn't know the model {self.model}.")
        if r.status_code >= 500:
            raise _Transient(f"{self.name} API error {r.status_code}: {r.text[:300]}")
        if r.status_code >= 400:
            raise LLMError(f"{self.name} API error {r.status_code}: {r.text[:300]}")
        data = r.json()
        choice = (data.get("choices") or [{}])[0]
        if choice.get("finish_reason") == "length":
            log.warning("Response hit the token limit (%s)", max_tokens)
        u = data.get("usage") or {}
        log.info("LLM usage (%s): in=%s out=%s", self.model, u.get("prompt_tokens"), u.get("completion_tokens"))
        content = (choice.get("message") or {}).get("content")
        if isinstance(content, list):
            content = self._flatten(content)
        if not content:
            raise _Transient(f"{self.name} returned an empty answer, please try again.",
                             cut=choice.get("finish_reason") == "length")
        if response_format:
            try:
                parse_object(content)
            except LLMError as e:
                log.warning("Unreadable answer (finish reason %s, %s characters): %s", choice.get("finish_reason"),
                            len(content), e.__cause__ or e)
                raise _Transient(INCOMPLETE, cut=choice.get("finish_reason") == "length") from e
        return content.strip()

    async def text(self, system: str, messages: list[dict], effort: str = "medium", max_tokens: int = 8000) -> str:
        return await self._complete(system, messages, effort, max_tokens)

    async def json(self, system: str, messages: list[dict], schema: dict, effort: str = "medium",
                   max_tokens: int = 16000) -> dict:
        fmt = {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema, "strict": False}}
        try:
            text = await self._complete(system, messages, effort, max_tokens, fmt)
        except LLMError as e:
            if "API error 400" not in str(e) and "empty answer" not in str(e) and str(e) != INCOMPLETE:
                raise
            # Some models don't accept every schema keyword, or now and then answer a schema with nothing or with
            # something unreadable: ask for plain JSON with the schema in the prompt.
            log.warning("Structured output failed (%s); asking for plain JSON instead", e)
            hint = ("\n\nAnswer with only a JSON object that matches this JSON schema, no other text:\n"
                    + json.dumps(schema))
            text = await self._complete(system + hint, messages, effort, max_tokens, {"type": "json_object"})
        return parse_object(text)


def parse_object(text: str) -> dict:
    """The JSON object in an answer. Small slips are forgiven: a real line break inside a text, words around the object.
    Anything else is an LLMError, without the text itself (it's about the athlete, and this ends up in the log)."""
    text = _strip_fence(text)
    try:
        return _as_object(json.loads(text, strict=False))
    except json.JSONDecodeError as e:
        start = text.find("{")
        if start >= 0:
            try:
                return _as_object(json.JSONDecoder(strict=False).raw_decode(text, start)[0])
            except json.JSONDecodeError:
                pass
        raise LLMError(INCOMPLETE) from e


def _as_object(value) -> dict:
    """The answer as the JSON object the schema asks for. Mistral now and then wraps it in a list ([{...}]): unwrap
    that, instead of failing later on result["reply"] with 'list indices must be integers or slices, not str'."""
    if isinstance(value, list) and value and isinstance(value[0], dict):
        value = value[0]
    if not isinstance(value, dict):
        raise LLMError(INCOMPLETE)
    return value


def _strip_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text.strip()


def make_llm(provider: str, api_key: str, model: str):
    if provider == "anthropic":
        return LLM(api_key, model)
    return OpenAICompatibleLLM(provider, api_key, model)
