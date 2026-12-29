"""The OpenAI-compatible providers (Mistral, OpenAI, Gemini), against a fake server."""

import asyncio
import json

import httpx
import pytest

from coach.llm import LLM, LLMError, OpenAICompatibleLLM, make_llm

@pytest.fixture
def no_wait(monkeypatch):
    async def at_once(seconds):
        pass
    monkeypatch.setattr("coach.llm.asyncio.sleep", at_once)


SCHEMA = {"type": "object", "properties": {"reply": {"type": "string"}}, "required": ["reply"]}


def fake(provider, handler):
    llm = OpenAICompatibleLLM(provider, "key-123", "some-model")
    llm.client = httpx.AsyncClient(base_url=llm.spec["base_url"], transport=httpx.MockTransport(handler),
                                   headers=llm.client.headers)
    return llm


def answer(content, finish="stop"):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}, "finish_reason": finish}],
                                     "usage": {"prompt_tokens": 10, "completion_tokens": 5}})


@pytest.mark.parametrize("provider,url,max_field,reasoning", [
    ("openai", "https://api.openai.com/v1/chat/completions", "max_completion_tokens", True),
    ("gemini", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "max_tokens", True),
    ("mistral", "https://api.mistral.ai/v1/chat/completions", "max_tokens", False),
])
def test_json_request(provider, url, max_field, reasoning):
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return answer('{"reply": "hoi"}')

    out = asyncio.run(fake(provider, handler).json(
        "You are the coach.", [{"role": "user", "content": [{"type": "text", "text": "Hi"}, {"type": "text", "text": "there"}]}],
        SCHEMA, effort="high", max_tokens=4000))
    body = seen["body"]
    assert out == {"reply": "hoi"}
    assert seen["url"] == url and seen["auth"] == "Bearer key-123"
    assert body["messages"] == [{"role": "system", "content": "You are the coach."},
                                {"role": "user", "content": "Hi\n\nthere"}]
    assert body["response_format"]["type"] == "json_schema" and body["response_format"]["json_schema"]["schema"] == SCHEMA
    assert body[max_field] == (20000 if reasoning else 20000 if provider == "mistral" else 4000)
    assert ("reasoning_effort" in body) == reasoning


def test_schema_refused_falls_back_to_json_mode():
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        if body["response_format"]["type"] == "json_schema":
            return httpx.Response(400, json={"error": "unsupported keyword"})
        return answer('```json\n{"reply": "ok"}\n```')

    assert asyncio.run(fake("mistral", handler).json("sys", [{"role": "user", "content": "x"}], SCHEMA)) == {"reply": "ok"}
    assert calls[1]["response_format"] == {"type": "json_object"} and "JSON schema" in calls[1]["messages"][0]["content"]


@pytest.mark.parametrize("status,text", [(401, "API key was rejected"), (429, "rate limit"), (404, "doesn't know the model"),
                                         (500, "API error 500")])
def test_errors(status, text):
    llm = fake("gemini", lambda r: httpx.Response(status, text="nope"))
    with pytest.raises(LLMError, match=text):
        asyncio.run(llm.text("sys", [{"role": "user", "content": "x"}]))


def test_make_llm():
    assert isinstance(make_llm("anthropic", "k", "claude-opus-5-5"), LLM)
    assert isinstance(make_llm("mistral", "k", "mistral-large"), OpenAICompatibleLLM)


def test_empty_answer_is_retried_once(monkeypatch):
    async def no_wait(seconds):
        pass
    monkeypatch.setattr("coach.llm.asyncio.sleep", no_wait)
    replies = [answer(""), answer("hoi")]
    assert asyncio.run(fake("mistral", lambda r: replies.pop(0)).text("sys", [{"role": "user", "content": "x"}])) == "hoi"

    calls = []
    llm = fake("mistral", lambda r: calls.append(1) or answer(None))
    with pytest.raises(LLMError, match="empty answer"):
        asyncio.run(llm.text("sys", [{"role": "user", "content": "x"}]))
    assert len(calls) == 2


def test_an_answer_cut_off_by_thinking_gets_more_room(monkeypatch):
    """Mistral's large model thinks first: with too little room the answer comes back empty (finish_reason length)."""
    async def no_wait(seconds):
        pass
    monkeypatch.setattr("coach.llm.asyncio.sleep", no_wait)
    limits = []

    def handler(request):
        limits.append(json.loads(request.content)["max_tokens"])
        return answer("", "length") if len(limits) == 1 else answer("hoi")
    assert asyncio.run(fake("mistral", handler).text("sys", [{"role": "user", "content": "x"}], max_tokens=1000)) == "hoi"
    assert limits == [17000, 34000]


def test_system_prompt_is_cached_in_two_parts():
    from coach.llm import CACHE_SPLIT, system_blocks
    blocks = system_blocks("staff context" + CACHE_SPLIT + "Now: 10:00\n\nchat task with data")
    assert [b["text"] for b in blocks] == ["staff context", "Now: 10:00\n\nchat task with data"]
    assert all(b["cache_control"] == {"type": "ephemeral"} for b in blocks)
    assert system_blocks("a short system prompt") == [
        {"type": "text", "text": "a short system prompt", "cache_control": {"type": "ephemeral"}}]


def test_answer_wrapped_in_a_list_is_unwrapped():
    """Mistral now and then wraps the object in a list; that crashed the chat with 'list indices must be integers'."""
    llm = fake("mistral", lambda r: answer('[{"reply": "hoi"}]'))
    assert asyncio.run(llm.json("sys", [{"role": "user", "content": "x"}], SCHEMA)) == {"reply": "hoi"}


def test_answer_that_is_no_object_is_a_clear_error(no_wait):
    llm = fake("mistral", lambda r: answer('["hoi"]'))
    with pytest.raises(LLMError, match="incomplete answer"):
        asyncio.run(llm.json("sys", [{"role": "user", "content": "x"}], SCHEMA))


HALF = '{"reply": "Lekker gelopen, en nu'


def test_half_an_answer_is_asked_again_with_more_room(no_wait):
    """This reached the athlete as 'The coach returned an incomplete answer' the first time it happened."""
    limits = []

    def handler(request):
        limits.append(json.loads(request.content)["max_tokens"])
        return answer(HALF, "length") if len(limits) == 1 else answer('{"reply": "hoi"}')
    assert asyncio.run(fake("mistral", handler).json("sys", [{"role": "user", "content": "x"}], SCHEMA, max_tokens=1000)) \
        == {"reply": "hoi"}
    assert limits == [17000, 34000]


def test_an_unreadable_answer_falls_back_to_plain_json(no_wait, caplog):
    formats = []

    def handler(request):
        formats.append(json.loads(request.content)["response_format"]["type"])
        return answer(HALF) if formats[-1] == "json_schema" else answer('{"reply": "hoi"}')
    assert asyncio.run(fake("mistral", handler).json("sys", [{"role": "user", "content": "x"}], SCHEMA)) == {"reply": "hoi"}
    assert formats == ["json_schema", "json_schema", "json_object"]
    assert "Unreadable answer" in caplog.text and "Lekker" not in caplog.text  # what was said stays out of the log


@pytest.mark.parametrize("text", ['{"reply": "een\ntwee"}', 'Here it is:\n{"reply": "een\\ntwee"}\nDone.',
                                  '```json\n{"reply": "een\\ntwee"}\n```'])
def test_small_slips_in_the_json_are_forgiven(text):
    calls = []
    llm = fake("mistral", lambda r: calls.append(1) or answer(text))
    assert asyncio.run(llm.json("sys", [{"role": "user", "content": "x"}], SCHEMA)) == {"reply": "een\ntwee"} and len(calls) == 1


def test_claude_gets_a_second_try_too():
    from types import SimpleNamespace as NS
    llm, rooms = LLM("key", "claude-haiku-5-5"), []

    async def create(system, messages, effort, max_tokens, output_format=None):
        rooms.append(max_tokens)
        text, stop = (HALF, "max_tokens") if len(rooms) == 1 else ('{"reply": "hoi"}', "end_turn")
        return NS(content=[NS(type="text", text=text)], stop_reason=stop)
    llm._create = create
    assert asyncio.run(llm.json("sys", [], SCHEMA, max_tokens=8000)) == {"reply": "hoi"} and rooms == [8000, 20000]
    rooms.clear()
    asyncio.run(llm.json("sys", [], SCHEMA, max_tokens=20000))
    assert rooms == [20000, LLM.MAX_ROOM]
