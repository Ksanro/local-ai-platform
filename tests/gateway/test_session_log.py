"""Tests for the session logger middleware and analyzer."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from apps.gateway.api.chat import _surface_session_metadata, _wrap_stream_duration
from apps.gateway.core.config import Settings
from apps.gateway.session_log import SessionLogger, SessionLoggerMiddleware
from packages.pipeline.response import PipelineResponse
from packages.pipeline.result import PipelineStageResult
from packages.providers.models import ModelDefinition, ResolvedModel


def _make_settings(
    enabled: bool = False,
    path: str | None = None,
) -> Settings:
    """Create a Settings instance with session_log settings."""
    return Settings(
        session_log_enabled=enabled,
        session_log_path=path or "logs/sessions.jsonl",
    )


# ---------------------------------------------------------------------------
# Test: enabled logger writes records
# ---------------------------------------------------------------------------


def test_enabled_logger_writes_record(tmp_path: Path) -> None:
    """When session_log_enabled=True, a request to /v1/chat/completions
    writes one JSON line per request."""
    log_file = str(tmp_path / "sessions.jsonl")

    with patch("apps.gateway.session_log.get_settings") as mock_settings:
        mock_settings.return_value = _make_settings(enabled=True, path=log_file)

        # Create a scope with the data that a real FastAPI request would have.
        scope_data = {
            "type": "http",
            "path": "/v1/chat/completions",
            "request_id": "test-req-001",
            "request_data": {
                "model": "qwen36",
                "stream": False,
                "messages": [{"role": "user", "content": "Hello"}],
            },
            "session_intent": "DEFAULT",
            "session_context_status": "assembled",
            "session_symbols_selected": 5,
            "session_symbols_new": 2,
            "session_symbols_suppressed": 3,
            "session_estimated_tokens": 1000,
            "session_context_max_tokens": 4096,
            "session_primary_symbol": "test.symbol",
            "session_planning_user_message_count": 1,
            "session_planning_last_user_message": "Hello",
            "session_planning_matched_keyword": "",
            "session_backend_model": "unsloth/qwen36",
            "session_conversation_key": "__new__",
        }

        received_messages: list[dict] = []

        async def mock_receive():
            return {"type": "http.request", "body": b'{}'}

        async def mock_send(message: dict) -> None:
            received_messages.append(message)

        async def inner_app(scope, receive, send):
            if scope["type"] == "http":
                # Simulate a successful response.
                await send({
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [],
                })
                await send({
                    "type": "http.response.body",
                    "body": b'{"choices":[{"message":{"role":"assistant","content":"ok"}}]}',
                })

        middleware = SessionLoggerMiddleware(inner_app)
        import asyncio
        asyncio.run(middleware(scope_data, mock_receive, mock_send))

    # Check the log file.
    assert log_file
    lines = Path(log_file).read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])

    assert record["request_id"] == "test-req-001"
    assert record["status"] == "ok"
    assert record["model"] == "qwen36"
    assert record["stream"] is False
    assert record["n_messages"] == 1
    assert record["last_user_message"] == "Hello"
    assert record["intent"] == "DEFAULT"
    assert record["planning"]["user_message_count"] == 1
    assert record["planning"]["last_user_message"] == "Hello"
    assert record["planning"]["matched_keyword"] == ""
    assert record["context"]["status"] == "assembled"
    assert record["context"]["symbols_selected"] == 5
    assert record["context"]["estimated_tokens"] == 1000
    assert record["context"]["max_tokens"] == 4096
    assert record["answer_preview"] == "ok"


# ---------------------------------------------------------------------------
# Test: disabled logger writes nothing
# ---------------------------------------------------------------------------


def test_disabled_logger_no_op(tmp_path: Path) -> None:
    """When session_log_enabled=False, the middleware is a no-op and
    the log file is never created."""
    log_file = str(tmp_path / "sessions.jsonl")

    with patch("apps.gateway.session_log.get_settings") as mock_settings:
        mock_settings.return_value = _make_settings(enabled=False, path=log_file)

        received_messages: list[dict] = []

        async def mock_receive():
            return {"type": "http.request", "body": b'{}'}

        async def mock_send(message: dict) -> None:
            received_messages.append(message)

        async def inner_app(scope, receive, send):
            if scope["type"] == "http":
                await send({
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [],
                })
                await send({
                    "type": "http.response.body",
                    "body": b'{"choices":[{"message":{"role":"assistant","content":"ok"}}]}',
                })

        middleware = SessionLoggerMiddleware(inner_app)
        import asyncio
        scope = {
            "type": "http",
            "path": "/v1/chat/completions",
            "request_id": "test-req-002",
        }
        asyncio.run(middleware(scope, mock_receive, mock_send))

    # Log file should NOT exist.
    assert not Path(log_file).exists(), "Log file should not be created when disabled."


# ---------------------------------------------------------------------------
# Test: write failure does not break the response
# ---------------------------------------------------------------------------


def test_write_failure_does_not_break_response(tmp_path: Path) -> None:
    """When the log file write fails, the middleware catches the exception,
    logs a warning, and returns the response unaffected."""
    # Create a read-only file and use it as the log path.
    log_file = str(tmp_path / "readonly.jsonl")
    Path(log_file).write_bytes(b"")
    import os
    os.chmod(log_file, 0o444)  # read-only

    response_sent = False

    async def inner_app(scope: dict, receive: Any, send: Any) -> None:
        nonlocal response_sent
        if scope["type"] == "http":
            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [],
            })
            await send({
                "type": "http.response.body",
                "body": b'{"choices":[{"message":{"role":"assistant","content":"ok"}}]}',
            })
        response_sent = True

    with patch("apps.gateway.session_log.get_settings") as mock_settings:
        mock_settings.return_value = _make_settings(enabled=True, path=log_file)

        middleware = SessionLoggerMiddleware(inner_app)

        async def mock_receive() -> dict:
            return {"type": "http.request", "body": b'{}'}

        async def mock_send(message: dict) -> None:
            pass  # Not used by middleware

        scope = {
            "type": "http",
            "path": "/v1/chat/completions",
            "request_id": "test-req-003",
        }
        # This should NOT raise — the middleware handles all failures gracefully.
        asyncio.run(middleware(scope, mock_receive, mock_send))

    # The inner app was called (response was sent) despite write failure.
    assert response_sent


# ---------------------------------------------------------------------------
# Test: non-chat endpoints are skipped
# ---------------------------------------------------------------------------


def test_non_chat_endpoints_skipped(tmp_path: Path) -> None:
    """Requests to /health are not logged."""
    log_file = str(tmp_path / "sessions.jsonl")

    with patch("apps.gateway.session_log.get_settings") as mock_settings:
        mock_settings.return_value = _make_settings(enabled=True, path=log_file)

        received_messages: list[dict] = []

        async def mock_receive():
            return {"type": "http.request", "body": b'{}'}

        async def mock_send(message: dict) -> None:
            received_messages.append(message)

        async def inner_app(scope, receive, send):
            if scope["type"] == "http":
                await send({
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [],
                })
                await send({
                    "type": "http.response.body",
                    "body": b'{"status":"ok"}',
                })

        middleware = SessionLoggerMiddleware(inner_app)
        import asyncio
        scope = {
            "type": "http",
            "path": "/health",
            "request_id": "test-req-004",
        }
        asyncio.run(middleware(scope, mock_receive, mock_send))

    # Log file should not exist (no requests logged).
    assert not Path(log_file).exists()


# ---------------------------------------------------------------------------
# Test: answer_preview and last_user_message truncation
# ---------------------------------------------------------------------------


def test_truncation_to_500_chars(tmp_path: Path) -> None:
    """answer_preview and last_user_message are truncated to 500 characters."""
    log_file = str(tmp_path / "sessions.jsonl")

    long_text = "x" * 1000  # 1000 chars, should be truncated to 500
    with patch("apps.gateway.session_log.get_settings") as mock_settings:
        mock_settings.return_value = _make_settings(enabled=True, path=log_file)

        received_messages: list[dict] = []

        async def mock_receive():
            return {"type": "http.request", "body": b'{}'}

        async def mock_send(message: dict) -> None:
            received_messages.append(message)

        async def inner_app(scope, receive, send):
            if scope["type"] == "http":
                await send({
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [],
                })
                await send({
                    "type": "http.response.body",
                    # Simulate a response body with answer > 500 chars
                    "body": (
                        b'{"choices":[{"message":{"role":"assistant","content":"'
                        + long_text.encode()
                        + b'"}}]}'
                    ),
                })

        middleware = SessionLoggerMiddleware(inner_app)
        import asyncio
        scope = {
            "type": "http",
            "path": "/v1/chat/completions",
            "request_id": "test-req-005",
            "request_data": {
                "model": "qwen36",
                "stream": False,
                "messages": [{"role": "user", "content": long_text}],
            },
            "session_intent": "EXPLAIN",
            "session_context_status": "assembled",
            "session_symbols_selected": 10,
            "session_symbols_new": 3,
            "session_symbols_suppressed": 7,
            "session_estimated_tokens": 2000,
            "session_primary_symbol": "test.symbol",
            "session_backend_model": "unsloth/qwen36",
        }
        asyncio.run(middleware(scope, mock_receive, mock_send))

    lines = Path(log_file).read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])

    assert len(record["last_user_message"]) <= 500
    assert len(record["answer_preview"]) <= 500


# ---------------------------------------------------------------------------
# Test: streaming request with null usage
# ---------------------------------------------------------------------------


def test_streaming_null_usage(tmp_path: Path) -> None:
    """Streaming responses with no usage data log null values, not fabricated ones."""
    log_file = str(tmp_path / "sessions.jsonl")

    with patch("apps.gateway.session_log.get_settings") as mock_settings:
        mock_settings.return_value = _make_settings(enabled=True, path=log_file)

        received_messages: list[dict] = []

        async def mock_receive():
            return {"type": "http.request", "body": b'{}'}

        async def mock_send(message: dict) -> None:
            received_messages.append(message)

        async def inner_app(scope, receive, send):
            if scope["type"] == "http":
                await send({
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [],
                })
                # Simulate a streaming response without usage.
                await send({
                    "type": "http.response.body",
                    "body": b'{"choices":[{"delta":{"content":"partial"}}]}\ndata: [DONE]',
                })

        middleware = SessionLoggerMiddleware(inner_app)
        import asyncio
        scope = {
            "type": "http",
            "path": "/v1/chat/completions",
            "request_id": "test-req-006",
            "request_data": {
                "model": "qwen36",
                "stream": True,
                "messages": [{"role": "user", "content": "Hello"}],
            },
            "session_intent": "DEFAULT",
            "session_context_status": "disabled",
            "session_symbols_selected": 0,
            "session_symbols_new": 0,
            "session_symbols_suppressed": 0,
            "session_estimated_tokens": 0,
            "session_primary_symbol": "",
        }
        asyncio.run(middleware(scope, mock_receive, mock_send))

    lines = Path(log_file).read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])

    assert record["stream"] is True
    assert record["usage"]["prompt_tokens"] is None
    assert record["usage"]["completion_tokens"] is None


def _record_for_body(
    tmp_path: Path,
    body: bytes,
    *,
    stream: bool,
    scope_extra: dict[str, Any] | None = None,
    headers: list[tuple[bytes, bytes]] | None = None,
    status: int = 200,
) -> list[dict[str, Any]]:
    """Run the middleware over one response body and return the records written."""
    log_file = tmp_path / "sessions.jsonl"

    async def mock_receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"{}"}

    async def mock_send(message: dict[str, Any]) -> None:
        return None

    async def inner_app(scope: dict[str, Any], receive: Any, send: Any) -> None:
        await send({"type": "http.response.start", "status": status, "headers": []})
        await send({"type": "http.response.body", "body": body})

    scope = {
        "type": "http",
        "path": "/v1/chat/completions",
        "request_id": "test-req-null-usage",
        "headers": headers if headers is not None else [],
        "request_data": {
            "model": "qwen36",
            "stream": stream,
            "messages": [{"role": "user", "content": "Hello"}],
        },
        "session_intent": "DEFAULT",
        "session_context_status": "disabled",
    }
    scope.update(scope_extra or {})
    with patch("apps.gateway.session_log.get_settings") as mock_settings:
        mock_settings.return_value = _make_settings(enabled=True, path=str(log_file))
        asyncio.run(SessionLoggerMiddleware(inner_app)(scope, mock_receive, mock_send))

    if not log_file.exists():
        return []
    return [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]


def test_streaming_null_usage_chunks_do_not_drop_the_record(tmp_path: Path) -> None:
    """``"usage": null`` on intermediate chunks is skipped, not a crash.

    OpenAI-compatible servers asked for usage send ``"usage": null`` on every
    chunk before the last.  Calling ``.get`` on that null used to raise
    ``AttributeError``, which the outer handler caught by dropping the whole
    session record.  The final usage object must still be read, and a null
    after it must not erase it.
    """
    body = (
        b'data: {"choices":[{"delta":{"content":"a"}}],"usage":null}\n'
        b'data: {"choices":[],"usage":{"prompt_tokens":11,"completion_tokens":7}}\n'
        b'data: {"choices":[{"delta":{}}],"usage":null}\n'
        b"data: [DONE]\n"
    )

    records = _record_for_body(tmp_path, body, stream=True)

    assert len(records) == 1
    assert records[0]["usage"] == {"prompt_tokens": 11, "completion_tokens": 7}


def test_streaming_only_null_usage_logs_null_counts(tmp_path: Path) -> None:
    """A stream whose every chunk says ``"usage": null`` still writes its record."""
    body = b'data: {"choices":[{"delta":{"content":"a"}}],"usage":null}\ndata: [DONE]\n'

    records = _record_for_body(tmp_path, body, stream=True)

    assert len(records) == 1
    assert records[0]["usage"] == {"prompt_tokens": None, "completion_tokens": None}


def test_non_streaming_null_usage_logs_null_counts(tmp_path: Path) -> None:
    """A non-streaming body with ``"usage": null`` writes a record with null counts."""
    body = b'{"choices":[{"message":{"content":"hi"}}],"usage":null}'

    records = _record_for_body(tmp_path, body, stream=False)

    assert len(records) == 1
    assert records[0]["usage"] == {"prompt_tokens": None, "completion_tokens": None}


# ---------------------------------------------------------------------------
# Test: concurrent writes
# ---------------------------------------------------------------------------


def test_concurrent_writes(tmp_path: Path) -> None:
    """Two threads writing concurrently produce two valid JSON lines."""
    log_file = str(tmp_path / "concurrent.jsonl")

    logger = SessionLogger(log_file)

    def _write(i: int) -> None:
        record = {
            "timestamp": "2026-07-25T10:00:00.000Z",
            "request_id": f"req-{i}",
            "conversation_key": "__new__",
            "model": "qwen36",
            "backend_model": "test",
            "stream": False,
            "n_messages": 1,
            "last_user_message": f"message {i}",
            "context": {"status": "disabled"},
            "intent": "DEFAULT",
            "usage": {"prompt_tokens": 100, "completion_tokens": 50},
            "timing": {"total_ms": 1000.0, "ttft_ms": None},
            "status": "ok",
            "error": None,
            "answer_preview": f"answer {i}",
        }
        logger.write(record)

    import threading

    threads = [threading.Thread(target=_write, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    lines = Path(log_file).read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 4

    # Each line must be valid JSON.
    for line in lines:
        record = json.loads(line)
        assert "request_id" in record


# ---------------------------------------------------------------------------
# Test: the file_activity section of a record
# ---------------------------------------------------------------------------


def _run_one_turn(scope_data: dict[str, Any]) -> None:
    """Drive the session logger middleware over one synthetic chat request."""

    async def mock_receive():
        return {"type": "http.request", "body": b"{}"}

    async def mock_send(message: dict) -> None:
        pass

    async def inner_app(scope, receive, send):
        if scope["type"] == "http":
            await send({"type": "http.response.start", "status": 200, "headers": []})
            body = b'{"choices":[{"message":{"role":"assistant","content":"ok"}}]}'
            await send({"type": "http.response.body", "body": body})

    middleware = SessionLoggerMiddleware(inner_app)
    asyncio.run(middleware(scope_data, mock_receive, mock_send))


def test_record_carries_file_activity_as_counts_and_nothing_else(
    tmp_path: Path,
) -> None:
    """What a session record holds of a conversation's file activity is the documented
    keys at integer values, and no file path - not in the section, not in the line.  A
    request that never reached the tracker is written with every key present and the
    state that says so, rather than as a record missing a section."""
    from packages.pipeline.file_activity import (
        INERT_FILE_ACTIVITY,
        sanitize_file_activity,
    )

    log_file = str(tmp_path / "sessions.jsonl")

    # The stage's payload plus what a client could smuggle in: file names under known
    # keys and whole extra keys.  The endpoint maps it with the one function that owns
    # the boundary, which is what the middleware then writes.
    leaked = {
        "state": "measured",
        "correlation": "measured",
        "files_read": 3,
        "files_modified": 1,
        "files_touched": 4,
        "read_attempts": 4,
        "modification_attempts": 2,
        "context_files_touched": 2,
        "touched_without_context": 2,
        "changed_files_touched": 1,
        "paths_rejected": 0,
        "other_events": 2,
        "events_beyond_bound": 0,
        "files": ["packages/pipeline/chat_service.py", "apps/gateway/api/chat.py"],
        "last_file": "packages/pipeline/secret.py",
    }

    def scope_for(request_id: str, **extra: Any) -> dict[str, Any]:
        scope: dict[str, Any] = {
            "type": "http",
            "path": "/v1/chat/completions",
            "request_id": request_id,
            "request_data": {
                "model": "qwen36",
                "stream": False,
                "messages": [{"role": "user", "content": "Hello"}],
            },
            "session_context_status": "assembled",
            "session_conversation_key": "__new__",
        }
        scope.update(extra)
        return scope

    with patch("apps.gateway.session_log.get_settings") as mock_settings:
        mock_settings.return_value = _make_settings(enabled=True, path=log_file)
        _run_one_turn(
            scope_for(
                "test-req-activity",
                session_file_activity=sanitize_file_activity(leaked),
            )
        )
        _run_one_turn(scope_for("test-req-inert"))

    lines = Path(log_file).read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    measured, inert = (json.loads(line)["context"]["file_activity"] for line in lines)

    assert sorted(measured) == sorted(INERT_FILE_ACTIVITY)
    assert measured["state"] == "measured"
    assert measured["correlation"] == "measured"
    assert measured["files_read"] == 3
    assert measured["context_files_touched"] == 2
    assert measured["changed_files_touched"] == 1
    # Every counter is an integer, and the only strings are the two state tokens.
    assert all(
        isinstance(value, int)
        for key, value in measured.items()
        if key not in ("state", "correlation")
    )
    assert "files" not in measured
    assert "last_file" not in measured
    # The strongest statement: the written line itself never mentions a file.
    assert "chat_service.py" not in lines[0]
    assert "secret.py" not in lines[0]
    assert inert == INERT_FILE_ACTIVITY


# ---------------------------------------------------------------------------
# Test: analyzer produces correct counts
# ---------------------------------------------------------------------------


def test_analyzer_fixture_counts() -> None:
    """The analyzer parses the fixture log and produces correct counts.

    The fixture has:
    - 10 records total
    - 1 error, 9 ok
    - Intents: EXPLAIN=2, DEBUG=2, DEFAULT=2, SEARCH=1, REFACTOR=1, IMPLEMENT=1, TEST=1
    - Context: assembled=8, disabled=2
    - Conversation abc12345: 3 turns
    - Conversation def67890: 2 turns
    """
    from scripts.analyze_sessions import _load_records

    fixture_path = "tests/fixtures/session_log_fixture.jsonl"

    records = _load_records(fixture_path)
    assert len(records) == 10

    # ok/error split
    ok_count = sum(1 for r in records if r["status"] == "ok")
    error_count = sum(1 for r in records if r["status"] == "error")
    assert ok_count == 9
    assert error_count == 1

    # Intent distribution
    intents: dict[str, int] = {}
    for r in records:
        intent = r["intent"]
        intents[intent] = intents.get(intent, 0) + 1

    assert intents["EXPLAIN"] == 2
    assert intents["DEBUG"] == 2
    assert intents["DEFAULT"] == 2
    assert intents["SEARCH"] == 1
    assert intents["REFACTOR"] == 1
    assert intents["IMPLEMENT"] == 1
    assert intents["TEST"] == 1

    # Context status distribution
    context_statuses: dict[str, int] = {}
    for r in records:
        status = r["context"]["status"]
        context_statuses[status] = context_statuses.get(status, 0) + 1

    assert context_statuses["assembled"] == 8
    assert context_statuses["disabled"] == 2

    # Timing
    latencies = [
        r["timing"]["total_ms"]
        for r in records
        if r["timing"]["total_ms"] is not None
    ]
    assert len(latencies) == 10
    assert min(latencies) == 200
    assert max(latencies) == 8000

    # Prompt tokens
    tokens = [
        r["usage"]["prompt_tokens"]
        for r in records
        if r["usage"]["prompt_tokens"] is not None
    ]
    assert len(tokens) == 10
    assert min(tokens) == 529
    assert max(tokens) == 6029

    # Conversations
    conversations: dict[str, list] = {}
    for r in records:
        key = r["conversation_key"]
        conversations.setdefault(key, []).append(r)

    assert len(conversations) == 3  # abc12345, def67890, __new__
    assert len(conversations["abc12345"]) == 3
    assert len(conversations["def67890"]) == 2
    assert len(conversations["__new__"]) == 5


# ---------------------------------------------------------------------------
# Test: analyzer output format
# ---------------------------------------------------------------------------


def test_analyzer_output_format(capsys: pytest.CaptureFixture[str]) -> None:
    """The analyzer prints a formatted report with expected sections."""
    from scripts.analyze_sessions import _load_records
    from scripts.analyze_sessions import analyze as _analyze

    fixture_path = "tests/fixtures/session_log_fixture.jsonl"
    records = _load_records(fixture_path)
    _analyze(records)

    captured = capsys.readouterr()
    output = captured.out

    assert "SESSION LOG ANALYSIS" in output
    assert "Total requests:  10" in output
    assert "INTENT DISTRIBUTION" in output
    assert "CONTEXT STATUS DISTRIBUTION" in output
    assert "LATENCY" in output
    assert "PROMPT TOKENS" in output
    assert "DELTA INJECTION" in output
    assert "5 SLOWEST REQUESTS" in output
    assert "ERROR REQUESTS" in output
    assert "END OF REPORT" in output


# ---------------------------------------------------------------------------
# Model identity, client identity and stream outcome
# ---------------------------------------------------------------------------

#: The client-facing alias, which stays stable while the served checkpoint moves.
ALIAS = "qwen38-27b"
#: The name actually served behind that alias, which is what ``backend_model``
#: exists to record and ``model`` cannot.
SERVED = "qwen3.8-flash-next"


class _FakeRequest:
    """The slice of a request the endpoint's surfacing helpers read."""

    def __init__(self, scope: dict[str, Any]) -> None:
        """Hold a mutable scope and no headers."""
        self.scope = scope
        self.headers: dict[str, str] = {}


def _resolved(backend_model: str | None = SERVED) -> ResolvedModel:
    """A resolution result in the live routing shape: an alias mapped elsewhere."""
    return ResolvedModel(
        definition=ModelDefinition(
            model=ALIAS,
            backend_model=backend_model,
            provider="openai",
            base_url="http://192.168.0.152:18300/v1",
            context_window=262144,
        ),
        provider=object(),  # type: ignore[arg-type]
    )


def _surfaced(stage_results: dict[str, PipelineStageResult]) -> dict[str, Any]:
    """Run the endpoint's surfacing helper over stage results, return the scope."""
    scope: dict[str, Any] = {"type": "http", "request_id": "identity-req-1"}
    response = PipelineResponse(data={"choices": []}, stage_results=stage_results)
    _surface_session_metadata(_FakeRequest(scope), AsyncMock(), response)  # type: ignore[arg-type]
    return scope


def test_backend_model_is_the_resolved_name_not_the_client_alias() -> None:
    """Where ``models_config`` maps the alias to another served name, the scope key
    must carry that name.

    The provider stage hands back the backend's response body and never a
    ``backend_model`` key, so the older read left the key unset and the logger fell
    back to the alias - recording the name the field exists to distinguish.  The
    resolution stage's data is the ``ResolvedModel``, which is where the read now
    comes from.
    """
    scope = _surfaced(
        {
            "model_resolution": PipelineStageResult(
                stage_name="model_resolution", success=True, data=_resolved()
            ),
            "provider": PipelineStageResult(
                stage_name="provider",
                success=True,
                data={"choices": [{"message": {"content": "ok"}}]},
            ),
        }
    )

    assert scope["session_backend_model"] == SERVED
    assert scope["session_backend_model"] != ALIAS
    assert scope["session_provider"] == "openai"
    assert scope["session_context_window"] == 262144


def test_an_unmapped_definition_falls_back_to_its_own_model_name() -> None:
    """``backend_model`` omitted means ``model`` is sent upstream, and the record
    says the same thing the stage stores on ``context.backend_model``."""
    scope = _surfaced(
        {
            "model_resolution": PipelineStageResult(
                stage_name="model_resolution", success=True, data=_resolved(None)
            ),
        }
    )

    assert scope["session_backend_model"] == ALIAS
    assert scope["session_provider"] == "openai"


def test_a_failed_model_resolution_records_no_identity_it_does_not_have() -> None:
    """A stage that failed has no definition to read, so provider and window are
    stated null rather than guessed from the request."""
    scope = _surfaced(
        {
            "model_resolution": PipelineStageResult(
                stage_name="model_resolution",
                success=False,
                error="Unknown model: nope",
            ),
        }
    )

    assert scope["session_provider"] is None
    assert scope["session_context_window"] is None
    assert "session_backend_model" not in scope


def test_record_carries_the_resolved_identity(tmp_path: Path) -> None:
    """The three keys reach the line as top-level fields beside ``model``."""
    records = _record_for_body(
        tmp_path,
        b'{"choices":[{"message":{"role":"assistant","content":"ok"}}]}',
        stream=False,
        scope_extra={
            "session_backend_model": SERVED,
            "session_provider": "openai",
            "session_context_window": 262144,
        },
    )

    assert len(records) == 1
    assert records[0]["model"] == "qwen36"
    assert records[0]["backend_model"] == SERVED
    assert records[0]["provider"] == "openai"
    assert records[0]["context_window"] == 262144


def test_record_states_null_identity_when_nothing_resolved(tmp_path: Path) -> None:
    """The older alias fallback for ``backend_model`` is kept, and the two new
    fields - which have no alias to fall back to - are null."""
    records = _record_for_body(
        tmp_path,
        b'{"choices":[{"message":{"role":"assistant","content":"ok"}}]}',
        stream=False,
    )

    assert records[0]["backend_model"] == "qwen36"
    assert records[0]["provider"] is None
    assert records[0]["context_window"] is None


def test_served_model_is_read_from_a_non_stream_body(tmp_path: Path) -> None:
    """The name the backend reported for itself is its own statement, distinct from
    both the alias and the name the gateway forwarded."""
    body = json.dumps(
        {
            "id": "cmpl-1",
            "model": SERVED,
            "choices": [{"message": {"role": "assistant", "content": "ok"}}],
        }
    ).encode()

    records = _record_for_body(tmp_path, body, stream=False)

    assert records[0]["served_model"] == SERVED
    assert records[0]["backend_model"] == "qwen36"
    assert records[0]["model"] == "qwen36"


def test_served_model_is_the_first_stream_chunk_that_names_one(tmp_path: Path) -> None:
    """OpenAI-compatible servers leave ``model`` empty on some chunks; the first
    non-empty one wins, and a later one does not overwrite it."""
    body = (
        b'data: {"id":"1","model":"","choices":[{"delta":{"content":"a"}}]}\n'
        b'data: {"id":"2","model":"qwen3.8-flash-next","choices":[{"delta":{"content":"b"}}]}\n'
        b'data: {"id":"3","model":"some-other-checkpoint","choices":[{"delta":{"content":"c"}}]}\n'
        b"data: [DONE]\n"
    )

    records = _record_for_body(tmp_path, body, stream=True)

    assert records[0]["served_model"] == SERVED


def test_served_model_is_null_when_the_backend_names_nothing(tmp_path: Path) -> None:
    """A backend that answers without the field leaves the record null rather than
    restating what the gateway asked for, which is the difference this field
    measures."""
    records = _record_for_body(
        tmp_path,
        b'{"choices":[{"message":{"role":"assistant","content":"ok"}}]}',
        stream=False,
    )

    assert records[0]["served_model"] is None


def test_client_user_agent_is_recorded_and_truncated(tmp_path: Path) -> None:
    """The client's own name is a property of the request, bounded at 200 characters
    rather than at the 500 used for message previews."""
    long_agent = "claude-code/1.9.0 " + "x" * 300

    records = _record_for_body(
        tmp_path,
        b'{"choices":[{"message":{"role":"assistant","content":"ok"}}]}',
        stream=False,
        headers=[(b"user-agent", long_agent.encode())],
    )

    assert records[0]["client_user_agent"] == long_agent[:200]
    assert len(records[0]["client_user_agent"]) == 200


def test_client_user_agent_is_empty_when_the_client_sends_none(tmp_path: Path) -> None:
    """Absent means empty, so the field is always readable and never a gap."""
    records = _record_for_body(
        tmp_path,
        b'{"choices":[{"message":{"role":"assistant","content":"ok"}}]}',
        stream=False,
        headers=[],
    )

    assert records[0]["client_user_agent"] == ""


def test_a_200_stream_carrying_an_error_event_is_logged_as_an_error(
    tmp_path: Path,
) -> None:
    """An upstream failure inside a stream is a ``data: {"error": ...}`` event sent
    after HTTP 200 was already committed.

    Both providers do exactly this - ``OpenAIProvider`` catches ``HTTPStatusError``
    and any other exception inside its event generator and yields an error event -
    so the status line says nothing about it and the record used to read ``ok`` with
    a null error.
    """
    body = (
        b'data: {"model":"qwen3.8-flash-next","choices":[{"delta":{"content":"par"}}]}\n'
        b'data: {"error":{"message":"Stream runtime error: CUDA out of memory",'
        b'"type":"server_error","code":500}}\n'
        b"data: [DONE]\n"
    )

    records = _record_for_body(tmp_path, body, stream=True)

    assert len(records) == 1
    record = records[0]
    assert record["status"] == "error"
    assert "CUDA out of memory" in record["error"]
    # The stream completed, so the endpoint's wrapper has no outcome to state.
    assert record["stream_outcome"] is None
    assert record["answer_preview"] == ""


def test_an_error_event_on_a_non_stream_body_is_logged_as_an_error(
    tmp_path: Path,
) -> None:
    """The rule is about the body, not about the transport: whatever the status
    line, an error event is an error."""
    records = _record_for_body(
        tmp_path,
        b'{"error":{"message":"this model is overloaded","type":"server_error"}}',
        stream=False,
    )

    assert records[0]["status"] == "error"
    assert records[0]["error"] is not None
    assert "overloaded" in records[0]["error"]


def _record_for_stream(
    tmp_path: Path,
    events: list[bytes],
    *,
    raises: Exception | None = None,
) -> dict[str, Any]:
    """Log one streamed response drained through the endpoint's stream wrapper.

    The wrapper is what decides the outcome, so driving it - rather than planting
    the scope key the middleware reads - is what makes the recorded ``status`` a
    reading of the real end-of-stream path.

    Args:
        tmp_path: Where to write the JSONL file.
        events: The SSE chunks the provider generator yields.
        raises: An exception the generator raises after those chunks, standing in
            for a backend that dies mid-stream without sending an error event.

    Returns:
        The single record written.
    """
    log_file = tmp_path / "sessions.jsonl"

    async def provider_generator():
        for event in events:
            yield event
        if raises is not None:
            raise raises

    async def inner_app(scope: dict[str, Any], receive: Any, send: Any) -> None:
        await send({"type": "http.response.start", "status": 200, "headers": []})
        wrapped = _wrap_stream_duration(
            provider_generator(),
            "openai",
            ALIAS,
            time.perf_counter(),
            "test-req-stream",
            _FakeRequest(scope),  # type: ignore[arg-type]
        )
        async for event in wrapped:
            await send({"type": "http.response.body", "body": event})

    async def mock_receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"{}"}

    async def mock_send(message: dict[str, Any]) -> None:
        return None

    scope: dict[str, Any] = {
        "type": "http",
        "path": "/v1/chat/completions",
        "request_id": "test-req-stream",
        "headers": [],
        "request_data": {
            "model": ALIAS,
            "stream": True,
            "messages": [{"role": "user", "content": "Hello"}],
        },
        "session_intent": "DEFAULT",
        "session_context_status": "disabled",
    }

    with patch("apps.gateway.session_log.get_settings") as mock_settings:
        mock_settings.return_value = _make_settings(enabled=True, path=str(log_file))
        asyncio.run(SessionLoggerMiddleware(inner_app)(scope, mock_receive, mock_send))

    lines = log_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1, "a stream that failed mid-body still has to be recorded"
    return json.loads(lines[0])


def test_a_stream_that_raised_is_recorded_as_an_error(tmp_path: Path) -> None:
    """A generator that raises leaves nothing in the body and propagates out of the
    application call.

    The record used to be skipped entirely on that path - the middleware built it
    only after a clean return - so the failure left no trace at all.  The outcome and
    the exception text travel on the scope, and the record is built in a finalizer.
    """
    record = _record_for_stream(
        tmp_path,
        [b'data: {"choices":[{"delta":{"content":"a"}}]}\n\n'],
        raises=RuntimeError("upstream connection reset"),
    )

    assert record["stream"] is True
    assert record["stream_outcome"] == "stream_error"
    assert record["status"] == "error"
    assert record["error"] == "upstream connection reset"


def test_a_stream_drained_to_completion_is_recorded_as_ok(tmp_path: Path) -> None:
    """The success path still reads ok, with a null error and a stated outcome."""
    record = _record_for_stream(
        tmp_path,
        [
            b'data: {"model":"qwen3.8-flash-next","choices":[{"delta":{"content":"a"}}]}\n\n',
            b"data: [DONE]\n\n",
        ],
    )

    assert record["stream_outcome"] == "stream_ok"
    assert record["status"] == "ok"
    assert record["error"] is None
    assert record["served_model"] == SERVED


def test_stream_outcome_is_null_for_a_non_stream_request(tmp_path: Path) -> None:
    """A key left over from some other path cannot make a JSON request look like a
    stream."""
    records = _record_for_body(
        tmp_path,
        b'{"choices":[{"message":{"role":"assistant","content":"ok"}}]}',
        stream=False,
        scope_extra={"session_stream_outcome": "stream_ok"},
    )

    assert records[0]["stream_outcome"] is None
    assert records[0]["status"] == "ok"


def test_a_closed_stream_records_a_client_disconnect() -> None:
    """Closing the generator before exhaustion is what a disconnect looks like from
    the server side, and is a different outcome from a failure."""
    scope: dict[str, Any] = {}

    async def provider_generator():
        yield b'data: {"choices":[{"delta":{"content":"a"}}]}\n\n'
        yield b'data: {"choices":[{"delta":{"content":"b"}}]}\n\n'

    async def drive() -> None:
        wrapped = _wrap_stream_duration(
            provider_generator(),
            "openai",
            ALIAS,
            time.perf_counter(),
            "test-req-disconnect",
            _FakeRequest(scope),  # type: ignore[arg-type]
        )
        await anext(wrapped)
        await wrapped.aclose()

    asyncio.run(drive())

    assert scope["session_stream_outcome"] == "stream_client_disconnect"
    assert "session_stream_error" not in scope
