"""Thin wrapper around the Claude API."""

import json
import logging

import anthropic

log = logging.getLogger(__name__)

# On a safety decline the API re-runs the request on a fallback model inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMError(RuntimeError):
    pass


class LLM:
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
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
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
        log.info("LLM usage: in=%s cache_read=%s out=%s", u.input_tokens, getattr(u, "cache_read_input_tokens", 0), u.output_tokens)
        return resp

    @staticmethod
    def _text(resp) -> str:
        return "".join(b.text for b in resp.content if b.type == "text").strip()

    async def text(self, system: str, messages: list[dict], effort: str = "medium", max_tokens: int = 8000) -> str:
        return self._text(await self._create(system, messages, effort, max_tokens))

    async def json(self, system: str, messages: list[dict], schema: dict, effort: str = "medium",
                   max_tokens: int = 16000) -> dict:
        resp = await self._create(system, messages, effort, max_tokens, {"type": "json_schema", "schema": schema})
        try:
            return json.loads(self._text(resp))
        except json.JSONDecodeError as e:
            raise LLMError("The coach returned an incomplete answer, please try again.") from e
