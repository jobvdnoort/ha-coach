"""AI providers and which model each level uses. Prices in USD per 1M tokens (input / output), checked December 2026."""

LEVELS = ["recommended", "most capable", "cheaper", "cheapest"]

PROVIDERS: dict[str, dict] = {
    "anthropic": {
        "label": "Anthropic (Claude)",
        "models": {
            "recommended": ("claude-opus-5-5", 4.00, 20.00),
            "most capable": ("claude-fable-5-2", 8.00, 40.00),
            "cheaper": ("claude-sonnet-5-5", 2.00, 10.00),
            "cheapest": ("claude-haiku-5-5", 0.10, 0.50),
        },
    },
    "openai": {
        "label": "OpenAI (GPT)",
        "base_url": "https://api.openai.com/v1",
        "reasoning": True,
        "max_tokens_field": "max_completion_tokens",
        "models": {
            "recommended": ("gpt-6.2-sol", 2.00, 10.00),
            "most capable": ("gpt-6.2-astra", 8.00, 40.00),
            "cheaper": ("gpt-6.1-terra", 1.00, 5.00),
            "cheapest": ("gpt-6-luna", 0.10, 0.50),
        },
    },
    "gemini": {
        "label": "Google (Gemini)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "reasoning": True,
        "max_tokens_field": "max_tokens",
        "models": {
            "recommended": ("gemini-4-neon", 3.00, 15.00),
            "most capable": ("gemini-4-carbon", 4.00, 20.00),
            "cheaper": ("gemini-4-hydrogen", 1.50, 7.50),
            "cheapest": ("gemini-3.5-flash-lite", 0.30, 2.50),
        },
    },
    "mistral": {
        "label": "Mistral",
        "base_url": "https://api.mistral.ai/v1",
        "reasoning": False,
        # Mistral's large model may think before it answers, without a reasoning_effort setting. Thinking counts
        # towards the limit: without room for it, a short answer comes back empty. Unused tokens cost nothing.
        "thinking_headroom": 16000,
        "max_tokens_field": "max_tokens",
        "models": {
            "recommended": ("mistral-large-latest", 0.70, 2.10),
            "most capable": ("mistral-large-latest", 0.70, 2.10),
            "cheaper": ("mistral-small-latest", 0.15, 0.60),
            "cheapest": ("mistral-small-latest", 0.15, 0.60),
        },
    },
}

# Model IDs of 0.10/0.11, when the model was picked from a list of Claude models.
CLAUDE_MODEL_LEVEL = {model: level for level, (model, *_) in PROVIDERS["anthropic"]["models"].items()}


def model_for(provider: str, level: str, own_model: str = "") -> str:
    if own_model.strip():
        return own_model.strip()
    models = PROVIDERS.get(provider, PROVIDERS["anthropic"])["models"]
    return models.get(level, models["recommended"])[0]
