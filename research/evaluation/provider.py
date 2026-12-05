"""Fixed-host Claude Messages client. It has no model-selected tools or destinations."""

import http.client
import json
import os
import ssl


class ProviderError(RuntimeError):
    pass


def post(path, body, key):
    conn = http.client.HTTPSConnection(
        "api.anthropic.com", timeout=60, context=ssl.create_default_context()
    )
    try:
        conn.request(
            "POST",
            path,
            json.dumps(body).encode(),
            headers={
                "Content-Type": "application/json",
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
            },
        )
        response = conn.getresponse()
        if response.status != 200:
            raise ProviderError(f"Provider HTTP {response.status}; no automatic retry")
        raw = response.read(512_001)
        if len(raw) > 512_000:
            raise ProviderError("Provider reply exceeded the record limit")
        try:
            return json.loads(raw)
        except (ValueError, RecursionError):
            raise ProviderError("Malformed provider JSON") from None
    finally:
        conn.close()


def cost(rate, inputs, outputs):
    return round((rate["input"] * inputs + rate["output"] * outputs) / 1_000_000, 8)


def complete(model, system, messages, protocol, rate, checkpoint):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key or not key.isascii() or not key.isprintable():
        raise ProviderError("ANTHROPIC_API_KEY is absent or invalid")
    params = {"model": model, "system": system, "messages": messages}
    tokens = post("/v1/messages/count_tokens", params, key)["input_tokens"]
    # Leave a small margin for the difference between estimated and billed input.
    if (
        type(tokens) is not int
        or not 0 <= tokens <= protocol["max_input_tokens_per_call"] - 256
    ):
        raise ProviderError("Input exceeds the protocol limit")
    checkpoint(
        {
            "phase": "inference_dispatched",
            "counted_input_tokens": tokens,
            "charge_unknown": True,
        }
    )
    result = post(
        "/v1/messages",
        {
            **params,
            "service_tier": "standard_only",
            "max_tokens": protocol["max_output_tokens_per_call"],
        },
        key,
    )
    usage = result["usage"]
    inputs, outputs = usage["input_tokens"], usage["output_tokens"]
    record = {
        "phase": "inference_returned",
        "counted_input_tokens": tokens,
        "usage": usage,
        "returned_model": result["model"],
        "message_id": result["id"],
        "stop_reason": result["stop_reason"],
        "charge_unknown": True,
        "estimated_list_cost_usd": None,
    }
    checkpoint(record)
    if (
        any(type(n) is not int or n < 0 for n in (inputs, outputs))
        or result["model"] != model
        or usage.get("cache_creation_input_tokens", 0)
        or usage.get("cache_read_input_tokens", 0)
        or usage.get("service_tier", "standard") not in (None, "standard")
    ):
        raise ProviderError(
            "Unexpected billing dimensions; retain original usage for reconciliation"
        )
    record.update(
        charge_unknown=False, estimated_list_cost_usd=cost(rate, inputs, outputs)
    )
    checkpoint(record)
    if (
        inputs > protocol["max_input_tokens_per_call"]
        or outputs > protocol["max_output_tokens_per_call"]
    ):
        raise ProviderError(
            "Reported usage exceeds the protocol allocation; stopping trial"
        )
    if result["stop_reason"] != "end_turn":
        raise ProviderError("Model identity or completion reason differs from protocol")
    return "".join(
        block["text"] for block in result["content"] if block["type"] == "text"
    )
