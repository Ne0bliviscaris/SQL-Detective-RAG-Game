from typing import Any

# Deepinfra
GEMMA_4__26B: dict[str, Any] = {
    "model": "google/gemma-4-26B-A4B-it",
    "temperature": 0.0,
    "max_retries": 2,
    "max_tokens": 4096,  # output token limit
}

# Ollama
QWEN_3_5__2B: dict[str, Any] = {
    "model": "qwen3.5:2b",
    "temperature": 0.0,
    "max_retries": 2,
    "max_tokens": 2048,
    "extra_body": {"options": {"num_ctx": 8192}},
}

# Ollama
DEEPSEEK_R1__1_5B: dict[str, Any] = {
    "model": "deepseek-r1:1.5b",
    "temperature": 0.0,
    "max_retries": 2,
    "max_tokens": 2048,  # output token limit
    "extra_body": {"options": {"num_ctx": 8192}},
}
