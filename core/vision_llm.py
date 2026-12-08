"""
Vision-LLM module — sends a receipt image to a vision-capable LLM and
parses the structured JSON reply.

Supports any OpenAI-compatible API (OpenAI, oxlo, together, etc.)
via configurable base_url and API key.

Includes Pydantic schema validation with automatic retry on failure.
"""

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from urllib.request import Request, urlopen
from urllib.error import URLError

from .input_handler import ImageInput
from .parser import Receipt, ReceiptItem
from .schemas import ReceiptSchema, receipt_to_schema


# ── Configuration ────────────────────────────────────────────────────────

@dataclass
class LLMConfig:
    """Provider-agnostic config for the vision LLM call."""

    # Endpoint
    base_url: str = field(
        default_factory=lambda: os.getenv("RASEED_LLM_BASE_URL", "https://api.openai.com/v1")
    )
    model: str = field(
        default_factory=lambda: os.getenv("RASEED_LLM_MODEL", "gpt-4o")
    )
    api_key: str = field(
        default_factory=lambda: os.getenv("RASEED_LLM_API_KEY", "")
    )

    # Request parameters
    temperature: float = 0.1
    max_tokens: int = 1024
    max_retries: int = 1  # retry once on schema validation failure


# ── The vision prompt ────────────────────────────────────────────────────

VISION_SYSTEM_PROMPT = """You are a receipt data extraction assistant. Your job is to read a receipt image and return the information as **valid JSON only**, with no additional text, markdown, or explanation.

Extract these fields from the receipt image:

1. **shop_name** — The store, restaurant, or business name at the top of the receipt.
2. **date** — The transaction date in YYYY-MM-DD format. If the day or month is ambiguous (e.g. "01/02/2024"), interpret it as DD/MM/YYYY.
3. **items** — An array of line items. Each item has:
   - `name`: the product or service name (string)
   - `quantity`: the number of units purchased (integer, default 1)
   - `line_total`: the total price for that line (float). This is the amount that appears on the receipt for that row, NOT the unit price.
4. **total** — The grand total at the bottom of the receipt (float).

Rules:
- If a quantity is not explicitly written (e.g. just "Milk 56.00"), assume quantity = 1 and line_total = 56.00.
- If a quantity is written (e.g. "2 x Eggs 24.00" or "2 Eggs 24.00"), line_total = 24.00 (the total for that line, not per unit).
- Convert all monetary values to numbers (remove currency symbols like Rs, ₹, $, etc.).
- If you cannot read a field clearly, use an empty string "" for text fields and 0.0 for numeric fields.
- Do NOT calculate or verify the total. Just read what is printed on the receipt.

Respond with ONLY this JSON structure (no markdown fences, no extra text):

{
  "shop_name": "...",
  "date": "YYYY-MM-DD",
  "items": [
    {"name": "...", "quantity": 1, "line_total": 0.0}
  ],
  "total": 0.0
}"""


# ── API call ─────────────────────────────────────────────────────────────

def _build_payload(image_input: ImageInput, config: LLMConfig, extra_text: str = "") -> dict:
    """Build the OpenAI-compatible chat completion payload."""
    b64 = image_input.encode_base64()
    data_uri = f"data:image/png;base64,{b64}"

    user_text = "Extract the receipt data as JSON." + extra_text

    return {
        "model": config.model,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
        "messages": [
            {
                "role": "system",
                "content": VISION_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": data_uri, "detail": "high"},
                    },
                    {
                        "type": "text",
                        "text": user_text,
                    },
                ],
            },
        ],
    }


def _call_llm(payload: dict, config: LLMConfig) -> str:
    """Send the payload to the LLM API and return the raw response text."""
    url = config.base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.api_key}",
    }
    data = json.dumps(payload).encode("utf-8")

    req = Request(url, data=data, headers=headers, method="POST")
    try:
        with urlopen(req, timeout=60) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except URLError as e:
        raise RuntimeError(f"LLM API request failed: {e}")
    except (json.JSONDecodeError, KeyError) as e:
        raise RuntimeError(f"LLM API returned invalid response: {e}")

    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"Unexpected LLM response structure: {e}")

    return content.strip()


# ── Response parsing ─────────────────────────────────────────────────────

def _extract_json_from_text(text: str) -> dict:
    """
    Extract a JSON object from the LLM's response text.
    Handles markdown code fences and stray text before/after the JSON.
    """
    # Try to find ```json ... ``` block
    match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if match:
        text = match.group(1).strip()

    # Try to find {...} top-level object
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        text = match.group(0)

    return json.loads(text)


def _llm_reply_to_receipt(reply_text: str) -> Receipt:
    """
    Convert the LLM's JSON reply string into a Receipt object.
    Validates and normalises all fields.
    """
    data = _extract_json_from_text(reply_text)

    shop_name = str(data.get("shop_name", "")).strip()
    date = str(data.get("date", "")).strip()
    total = float(data.get("total", 0.0))

    items: List[ReceiptItem] = []
    for raw in data.get("items", []):
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("name", "")).strip()
        qty = int(raw.get("quantity", 1))
        line_total = float(raw.get("line_total", 0.0))
        if name:
            items.append(ReceiptItem(name, qty, line_total))

    return Receipt(shop_name=shop_name, date=date, items=items, total=total)


# ── Public entry point ───────────────────────────────────────────────────

def extract_with_vision_llm(
    image_input: ImageInput,
    config: Optional[LLMConfig] = None,
) -> Receipt:
    """
    Extract receipt data from an image using a vision-capable LLM.

    The LLM reply is validated against the Pydantic ReceiptSchema.
    If validation fails, the request is retried once with a stronger
    instruction to produce valid JSON.  If it still fails, a
    RuntimeError is raised.

    Args:
        image_input: The loaded image (from Phase 1).
        config: LLM configuration (endpoint, model, API key).
                Falls back to env vars or defaults.

    Returns:
        A Receipt object with extracted fields.

    Raises:
        RuntimeError: If the API call fails or the response cannot be parsed.
    """
    if config is None:
        config = LLMConfig()

    if not config.api_key:
        raise RuntimeError(
            "No API key configured. Set RASEED_LLM_API_KEY env var or "
            "pass an LLMConfig with api_key set."
        )

    last_error: Optional[str] = None

    for attempt in range(1 + config.max_retries):
        if attempt > 0 and last_error:
            # Retry with a stronger instruction appended to the user message
            retry_hint = (
                "\n\nYour previous reply failed schema validation: "
                f"{last_error}. "
                "Return ONLY valid JSON matching the exact schema."
            )
            payload = _build_payload(image_input, config, extra_text=retry_hint)
        else:
            payload = _build_payload(image_input, config)

        reply = _call_llm(payload, config)
        receipt = _llm_reply_to_receipt(reply)

        # Validate against Pydantic schema
        try:
            schema = receipt_to_schema(receipt)
            # If we get here, it passed — return the parser Receipt
            return receipt
        except Exception as exc:
            last_error = str(exc)
            if attempt < config.max_retries:
                continue
            raise RuntimeError(
                f"LLM output failed Pydantic validation after {config.max_retries + 1} "
                f"attempt(s). Last error: {last_error}. Raw reply: {reply[:500]}"
            )

    return receipt  # unreachable, but keeps type-checker happy
