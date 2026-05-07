#!/usr/bin/env python3
"""Reference event loop for cross-agent handoffs between managed agents.

REFERENCE ONLY — replace with your firm's workflow engine (Temporal, Airflow,
Guidewire event bus). This script shows the shape of the loop, not a
production implementation.

Security note: handoff requests are surfaced in the orchestrator's text output,
which is downstream of untrusted-document readers. An attacker who controls a
processed document could embed a literal handoff_request blob that, if echoed,
would be parsed here. This script mitigates by (a) hard-allowlisting
target_agent against the deployed slugs and (b) schema-validating the payload
before steering. In production, prefer emitting handoffs via a dedicated tool
call or a typed SSE event the model cannot produce by quoting document text.
"""
import json
import os
import re

ALLOWED_TARGETS = {
    "pitch-agent", "market-researcher", "earnings-reviewer", "meeting-prep-agent",
    "model-builder", "gl-reconciler", "kyc-screener",
    "valuation-reviewer", "month-end-closer", "statement-auditor",
}

PAYLOAD_KEYS = {"event", "context_ref"}
EVENT_MAX_LENGTH = 2000
CONTEXT_REF_MAX_LENGTH = 256
CONTEXT_REF_RE = re.compile(r"^[A-Za-z0-9 ._/:#-]+$")


def _iter_json_objects(text: str):
    decoder = json.JSONDecoder()
    start = 0
    while True:
        start = text.find("{", start)
        if start == -1:
            return
        try:
            obj, end = decoder.raw_decode(text[start:])
        except json.JSONDecodeError:
            start += 1
            continue
        yield obj
        start += max(end, 1)


def _valid_handoff_payload(payload: object) -> bool:
    if not isinstance(payload, dict):
        return False
    if set(payload) - PAYLOAD_KEYS:
        return False
    event = payload.get("event")
    if not isinstance(event, str) or len(event) > EVENT_MAX_LENGTH:
        return False
    if "context_ref" not in payload:
        return True
    context_ref = payload["context_ref"]
    return (
        isinstance(context_ref, str)
        and len(context_ref) <= CONTEXT_REF_MAX_LENGTH
        and bool(CONTEXT_REF_RE.fullmatch(context_ref))
    )


def extract_handoff(text: str) -> dict | None:
    for obj in _iter_json_objects(text):
        if not isinstance(obj, dict):
            continue
        if obj.get("type") != "handoff_request":
            continue
        target = obj.get("target_agent")
        payload = obj.get("payload")
        if target not in ALLOWED_TARGETS:
            continue
        if not _valid_handoff_payload(payload):
            continue
        return {"target_agent": target, "payload": payload}
    return None


def run(source_session_id: str, agent_ids: dict[str, str]) -> None:
    """agent_ids maps slug -> deployed CMA agent_id."""
    import anthropic

    client = anthropic.Anthropic()
    # /v1/agents is a preview endpoint; SDK type stubs don't cover it yet.
    with client.beta.agents.sessions.stream(session_id=source_session_id) as stream:  # type: ignore[attr-defined]
        for event in stream:
            if event.type != "message_delta" or not getattr(event, "text", None):
                continue
            handoff = extract_handoff(event.text)
            if not handoff:
                continue
            target_slug = handoff["target_agent"]
            target_id = agent_ids.get(target_slug)
            if not target_id:
                continue
            client.beta.agents.sessions.steer(  # type: ignore[attr-defined]
                agent_id=target_id,
                input=handoff["payload"]["event"],
            )


if __name__ == "__main__":
    run(
        source_session_id=os.environ["SOURCE_SESSION_ID"],
        agent_ids=json.loads(os.environ.get("AGENT_IDS", "{}")),
    )
