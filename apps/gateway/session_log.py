"""JSONL session logger for the gateway.

Records every ``/v1/chat/completions`` request/response as a structured
JSON object per line.  Enables post-request analysis of actual inputs
and outputs during agentic sessions.

Configuration
-------------

All settings live in the application ``Settings`` object
(:py:class:`apps.gateway.core.config.Settings`):

* ``session_log_enabled`` (bool, default ``False``) — when ``False``
  the logger is a complete no-op with zero overhead on the request path.
* ``session_log_path`` (str, default ``"logs/sessions.jsonl"``) — path
  to the JSONL log file.  The parent directory is created automatically.

Usage
-----

.. code-block:: python

    from apps.gateway.session_log import SessionLoggerMiddleware

    app.add_middleware(SessionLoggerMiddleware)

The middleware reads context metadata from ``request.scope`` (populated
by the chat endpoint handler) and appends one JSON line per completed
request.  Write failures are silently dropped so they never affect the
response.

Record schema
-------------

Each line is one JSON object.  The ``context`` section summarises what the
repository-context stage assembled for the request:

* ``status`` — ``disabled``, ``assembled``, ``no_new_symbols``, ``empty``,
  ``degraded``.
* ``symbols_selected`` / ``symbols_new`` / ``symbols_suppressed`` — how many
  symbols were sent, how many were new to this conversation, and how many the
  delta tracker removed.
* ``estimated_tokens`` / ``max_tokens`` — the size of the injected context and
  the budget it was fitted into.
* ``primary_symbol`` — the symbol the context is organized around.
* ``empty_reason`` — on an ``empty`` record, which empty path the request took:
  ``non_task`` (a greeting or thanks, never ranked), ``client_bookkeeping_only``
  (the user channel carried text, and all of it was the client's own bookkeeping,
  so there was no task text to rank), or ``no_relevant_symbols`` (a real query
  that ranked to nothing).  Empty on every record that did not take the empty
  path, because then there is no reason to state.
* ``changed_files_signal`` — whether the working-tree signal was usable for this
  request: ``off`` (no change-aware source configured), ``ok`` (the source
  answered, including with a perfectly clean tree), or ``unavailable`` (the
  source raised, or the stage failed before it could be read).  A request that
  never assembled context still states the state that was read.
* ``changed_files_count`` — how many locally modified files the signal mapped
  onto indexed modules.  Zero in the ``off`` and ``unavailable`` states.
* ``changed_symbols_selected`` — how many of the symbols actually sent carry the
  working-tree bonus, after budget trimming and delta suppression.  This says
  how much of the context the bonus touched, not that it changed anything.
* ``changed_context_differs`` — whether the context that was sent differs from
  the same request composed without the bonus.  This is the measurement: the
  comparison covers the whole composed package, so a change of order counts even
  when the primary and the membership are identical.
* ``changed_primary_promoted`` — whether the bonus changed the primary symbol.
  The stage re-ranks the same request without the bonus and compares the two
  contexts, so this is a counterfactual, not a presence flag.
* ``changed_symbols_promoted`` — how many sent symbols are absent from that
  no-bonus context.  The bonus is a reorder inside one ranking pass, so a symbol
  can enter the sent set by fitting a budget the reorder changed; it is not
  because relationship expansion seeded from a different primary — the expansion
  seed is chosen before ranking and the bonus never changes it.
* ``changed_baseline_status`` — whether that comparison was made at all:
  ``none`` (nothing to compare — signal off, unavailable, or a clean tree),
  ``built`` (compared), ``skipped_no_bonus`` (no candidate received the bonus, so
  the two contexts are identical by construction), ``not_sampled`` (the bonus did
  fire and the comparison was deliberately not asked for, which is what an
  ordinary enabled request records now), or ``failed`` (the comparison was asked
  for and could not be built, which is an unmeasurable request, not an inert one).
  Only ``built`` and ``skipped_no_bonus`` make ``changed_context_differs``,
  ``changed_primary_promoted`` and ``changed_symbols_promoted`` readings; on a
  ``not_sampled`` or ``failed`` record those three are placeholders, and the
  status field is what says so.

Building the comparison context costs a second full context build, which on a
dirty tree roughly doubles this stage — measured on this repository's real index
of 328 modules with 8 changed, about 50 ms becomes about 105 ms, and roadmap B3
measured about 450 ms of a live request.  It is therefore made only when the
ranking pass gave the bonus to at least one candidate **and** the gateway was
started with ``APP_REPOSITORY_CONTEXT_CHANGED_FILES_COMPARISON_ENABLED=true``,
which is off by default: a normal request pays one build and states
``not_sampled``, while a diagnostic A/B run opts in and keeps the measured
counters.  The cost of a build that was made is reported as
``changed_baseline_ms`` on the request log line and deliberately never recorded
here; it is ``0`` on a request that was never compared.

* ``file_activity`` — one nested dict, the count-only companion of the fields above
  (roadmap C1): what the transcript this request carries says the agent read and
  changed, beside the files the gateway has been putting in front of it.  Its
  ``state`` is ``measured`` when the transcript held envelopes and a bound kept none
  of them out, ``partial`` when a bound kept some out - which makes every total a
  floor, not a count - ``none`` when the transcript showed the gateway nothing to
  recognize, which is what a client that sends no envelopes reports, and
  ``unavailable`` when the measurement could not run.  Its ``correlation`` answers a
  different question: whether the gateway could know if a touched file had already
  been supplied.  ``measured``, ``no_prior_context`` (a real zero: nothing was
  supplied earlier), ``tracker_miss`` (an evicted, restarted or rewritten
  conversation, where neither half of the correlation pair is claimed - and the mark
  is inherited by every later request in that conversation, so a gap does not heal
  into a measurement on the turn after it) and
  ``unavailable``.  A Cline client re-sends its whole transcript on every request, so
  every activity total is recomputed from that transcript each time rather than
  accumulated per request: the same transcript plus the same remembered context
  yields exactly the same dictionary, and nothing a repeat can inflate exists any
  more.  ``files_read`` and ``files_modified`` count only files whose own result
  line reported the operation succeeding - a failed write or a failed read is in
  ``modifications_not_modified``/``reads_failed``, never in a total - and
  ``files_touched`` is the union of those two.  ``read_attempts`` and
  ``modification_attempts`` count the files those headers named whatever the result
  said, and with the failed and unknown counters complete a partition of them.  Each
  outcome is decided per file by precedence, so a failure followed by a success on
  one file is a modified file and a success followed by a failure stays one.
  ``context_files_touched`` is how many touched files an *earlier* request had
  supplied, ``touched_without_context`` the rest, and ``changed_files_touched`` how
  many were also modified in the working tree.  ``paths_rejected`` counts the
  file-naming envelopes whose target the repository refused - one per envelope,
  never one per path, because a refused string may not be stored - and
  ``other_events`` counts the recognized envelopes that name no file.
  ``events_beyond_bound`` says how much of the transcript a bound kept out.  No key
  of this dict is ever a file path, so the question roadmap C1 asks - how often a
  supplied file is opened - can be answered from a real log without the log naming a
  single file it was asked about.

The changed-file fields are counts, two booleans, and two state tokens.  Changed
file paths, module names derived from them, symbol names, and Git output are
never recorded.

Model identity, client and stream outcome
-----------------------------------------

Six top-level fields say which model actually answered, who asked, and how the
stream ended:

* ``backend_model`` — the model name the gateway sent upstream, read from the
  resolved model definition (``backend_model``, falling back to its ``model``)
  exactly as ``ModelResolutionStage`` stores it, so it differs from ``model``
  whenever ``models_config`` maps the client alias to another served name.  It
  keeps this field's older fallback to the client alias when model resolution
  produced no definition, because then the alias is the only name the request
  has.
* ``provider`` — the provider name that definition bound, or ``null`` when model
  resolution did not run or failed.
* ``context_window`` — the context window in tokens from that same definition, or
  ``null`` under the same condition.
* ``served_model`` — the model name the backend reported for itself, read from the
  ``model`` field of the body this middleware already buffers (the first stream
  chunk carrying a non-empty one, on a stream).  ``null`` when the backend stated
  nothing, which is what separates "the backend did not answer that field" from
  "the backend served the name we asked for".
* ``client_user_agent`` — the request's ``User-Agent`` header truncated to 200
  characters, ``""`` when the client sent none.  Client software is a property of
  the request rather than of the pipeline, and the version string in that header
  is what makes a per-client reading possible at all.
* ``stream_outcome`` — how the stream ended as the endpoint's own wrapper saw it:
  ``stream_ok``, ``stream_client_disconnect`` (the generator was closed before it
  was exhausted), or ``stream_error`` (it raised).  ``null`` on a non-stream
  request, and on a stream whose wrapper never ran because the request failed
  before a stream was built.

The last two change what record-level ``status`` and ``error`` mean
(``context.status`` is a different field and still describes repository context):
``status`` is ``"error"`` when the HTTP status is 4xx/5xx, when the buffered body
carries a provider error event, or when ``stream_outcome`` is ``stream_error``.
An error event is what an upstream failure arriving mid-stream looks like — HTTP
200 is already committed by then, so the status line cannot carry it — and a
raised stream normally leaves no event behind, in which case ``error`` holds the
exception text the wrapper recorded instead.  ``error`` stays ``null`` when
neither the status line, nor the body, nor the wrapper reported a failure.

Client session correlation (``session``)
----------------------------------------

Present only when ``APP_SESSION_CORRELATION_ENABLED=true``, and absent - not
null, not empty - from every other record.  It carries one thing: an opaque
identifier the client stated for itself, arriving in the dedicated
``X-Cline-Session-ID`` request header, validated and recorded as sent by
:py:mod:`apps.gateway.session_correlation`.  Nothing in it is derived from the
transcript.  The top-level ``conversation_key`` is not this value; on the live
path it remains the legacy ``__new__`` sentinel because nothing populates
``session_conversation_key``.  The delta cache's internal content key is
separate and is not recorded here.

* ``schema`` - ``session-correlation-v1``, so a reader knows what the object
  promises without dating the log file.
* ``source`` - ``client`` when the client stated the session, ``absent`` when it
  stated nothing the gateway could record.  There is no third value, because
  there is nothing to infer.
* ``id`` - present only with ``source: "client"``: the validated value byte for
  byte, never hashed, never salted, never truncated or trimmed.  The absent form
  has no ``id`` key at all, so a refused value is not echoed back from the line
  that refused it.

Cline 3.0.74 does not yet transmit that header for the ``openai-compatible``
provider, so a gateway that enables this ahead of the client change records
``absent`` on every request, which is the honest state rather than a gap the
logger fills in by guessing.

History-shape summary (``history.shape``)
-----------------------------------------

Present only when ``APP_HISTORY_SHAPE_LOG_ENABLED=true``, and absent — not null,
not empty — from every other record.  It describes the inbound message list the
history cap would have consumed, taken before capping replaces anything and
whether or not capping is enabled, by
:py:func:`packages.pipeline.history_shape.summarize_history_shape`.  The counting is
the cap's own ``_message_token_count`` and the grouping is the cap's own
``_build_cap_groups``, at the ``chars_per_token`` resolved from this request's
model, so a budget simulated from this section later is a budget the real code
would have spent the same way.

* ``schema`` / ``status`` — ``history-shape-v2`` and ``measured``, or
  ``unavailable``, which is the only other shape this key can take: a summary
  that could not be built cannot fail the request, so it states that it did not
  run instead of stating a number as if it had.
* ``chars_per_token`` — the ratio every token figure here was estimated with.
* ``message_count`` / ``system_message_count`` / ``non_system_message_count`` —
  the list, and how much of it capping never counts against a budget.
* ``history_tokens`` — estimated tokens of all non-system messages.
* ``cap_eligible_tokens`` — the same, less the protected current turn: the
  figure ``cap_history`` compares a budget against.
* ``group_count`` / ``recorded_groups`` / ``omitted_groups`` — how many atomic
  groups the list carves into, how many the ordered detail carries, how many it
  does not.
* ``recorded_tokens`` / ``omitted_tokens`` / ``omitted_messages`` — what the bound
  left out of the list as a whole; these two partition the estimate of every
  message, system text included.  Every top-level total still describes the whole
  list; only the ordered detail is bounded.
* ``recorded_cap_eligible_tokens`` / ``omitted_cap_eligible_tokens`` — the same
  partition over the part a budget is actually measured against, and it is exact:
  the two sum to ``cap_eligible_tokens``.  This is also the figure the detail bound
  counts, because a system message and the protected turn cost a budget nothing and
  so must not be able to end the detail either.
* ``last_message_role`` / ``last_user_distance`` — the role of the newest
  message, and how far back the newest ``user`` message sits (``0`` is last).
  ``None`` means the list holds no ``user`` message at all, which is the field
  that says so: the protected position is then a fallback slot, and
  ``last_user_group`` can be a group with no user message in it.
* ``assistant_with_tool_calls`` / ``tool_result_count`` — messages carrying
  ``tool_calls``, and messages whose ``role`` is ``tool``.
* ``complete_tool_groups`` / ``orphan_tool_calls`` / ``orphan_tool_results`` —
  groups whose calls and results all pair inside the group, tool calls with no
  result anywhere in the list, and results with no call anywhere in the list.
  Ids are never stated, only whether they matched.
* ``groups`` — newest-first list of group summaries, bounded at 256 entries or until
  they carry 131,072 **cap-eligible** tokens (the largest budget the planned cap
  sweep simulates), whichever comes first.  Per group: ``ordinal`` (``0`` is newest),
  ``message_count``, ``tokens``, ``cap_eligible_tokens`` (what a budget is charged
  for this group - zero for a system group, and for the protected group only what
  its non-protected members are worth: the protected message itself is never
  charged, the rest of its group is), ``roles`` (count by
  role), ``has_system``, ``has_last_user`` (the group holds the position capping
  never drops - the name is legacy, and the position is a ``user`` message only when
  the list holds one), ``has_tool_calls``, ``has_tool_results``, ``pairing_complete``
  (nothing in
  the group dangles; a group with no tool traffic satisfies it trivially),
  ``orphan_tool_calls`` and ``orphan_tool_results``.  What capping keeps is the
  protected group plus a prefix of this order - the protected group whatever it
  costs, then newest-first until the first group that no longer fits - so this is
  what a "keep newest groups until the budget is exhausted" policy is simulated
  from, and ``detail_complete`` says whether the prefix was the whole
  list.
* ``last_user_group`` — the same group summary for the protected turn,
  reserved rather than bounded: it is stated whether or not the walk reached that
  ordinal, so a transcript with more than 256 newer groups cannot lose the one group
  capping is guaranteed to keep.  Reserved is not free - its
  ``cap_eligible_tokens`` are spent against the budget before any other group is
  considered, and if they alone exceed it the group is still kept whole and nothing
  else is.  It is ``null`` only when the list has nothing to
  protect - an all-assistant transcript, whose fallback slot is not an index at all
  and where capping therefore protects nothing - and it repeats the matching
  ``groups`` entry when the prefix already
  recorded it; it is not itself a member of ``groups``, which stays one contiguous
  newest-first prefix.  ``last_user_distance`` is the field that says whether the
  protected position was a real ``user`` message: ``None`` means it was not.

Schema history: v1 counted system and protected-turn tokens toward the 131,072-token
coverage floor, so a transcript whose current turn was itself larger than that floor
recorded one group - the protected turn - and omitted all cap-eligible history.  v2
counts eligible tokens only, states the eligible partition explicitly, and reserves the
protected turn's detail.  A reader tells the two apart from ``schema`` alone.

Nothing in this section is caller-authored text: no content, content preview,
reasoning text, tool name, tool argument, tool-call id, file path derived from a
message, or hash of any of them, and no raw message index — positions are a
group ordinal and a distance from the end.  It is also not ``history.
tokens_after``: that older field sums message content characters only, while
``history_tokens`` here sums what ``_message_token_count`` actually charges
(content, ``name``, ``reasoning_content``, tool-call names and arguments).  The
difference predates this field and is left unfixed.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from apps.gateway.core.config import get_settings
from apps.gateway.session_correlation import (
    SESSION_CORRELATION_SCOPE_KEY,
    session_record_field,
)
from packages.context.content import content_to_text
from packages.pipeline.file_activity import INERT_FILE_ACTIVITY
from packages.pipeline.stages.repository_context import INERT_PROMOTION

logger = logging.getLogger(__name__)


def _truncate(value: Any, max_length: int = 500) -> str:
    """Truncate a value to ``max_length`` characters.

    Args:
        value: The value to truncate.
        max_length: Maximum number of characters.

    Returns:
        The string value truncated to ``max_length`` characters.
    """
    if value is None:
        return ""
    text = str(value)
    if len(text) > max_length:
        return text[:max_length]
    return text


def _utc_timestamp() -> str:
    """Return the current UTC time in ISO-8601 with trailing Z."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _choice_content(choice: dict[str, Any]) -> str:
    """Extract assistant content from either full JSON or streaming chunks."""
    message = choice.get("message")
    if isinstance(message, dict):
        content = message.get("content", "")
        return content if isinstance(content, str) else ""

    delta = choice.get("delta")
    if isinstance(delta, dict):
        content = delta.get("content", "")
        return content if isinstance(content, str) else ""

    return ""


def _extract_answer_preview(response_body: list[bytes], max_length: int = 500) -> str:
    """Extract a preview from non-streaming JSON or streaming SSE chunks."""
    preview_parts: list[str] = []

    try:
        body_str = b"".join(response_body).decode("utf-8")
    except UnicodeDecodeError:
        return ""

    for line in body_str.split("\n"):
        line = line.strip()
        if not line:
            continue

        if line.startswith("data: "):
            data_str = line[6:]
            if data_str == "[DONE]":
                continue
            try:
                parsed = json.loads(data_str)
            except json.JSONDecodeError:
                continue
        elif line.startswith("data:"):
            data_str = line[5:].strip()
            if data_str == "[DONE]":
                continue
            try:
                parsed = json.loads(data_str)
            except json.JSONDecodeError:
                continue
        else:
            try:
                parsed = json.loads(line)
            except json.JSONDecodeError:
                continue

        choices = parsed.get("choices", [])
        if not choices:
            continue

        content = _choice_content(choices[0])
        if content:
            preview_parts.append(content)

        if not line.startswith("data:"):
            break

        if sum(len(part) for part in preview_parts) >= max_length:
            break

    return _truncate("".join(preview_parts), max_length)


def _header_text(value: Any) -> str:
    """Decode one ASGI header name or value to text.

    Args:
        value: The raw name or value, bytes on a real ASGI scope.

    Returns:
        The decoded text.
    """
    if isinstance(value, bytes):
        return value.decode("latin-1")
    return str(value)


def _header_value(scope: dict[str, Any], name: str) -> str:
    """Read one request header straight from the raw ASGI scope headers.

    Args:
        scope: The ASGI scope.
        name: The lower-cased header name to look for; ASGI header names are
            already lower-cased, this only guards the comparison.

    Returns:
        The header value, or ``""`` when the request carried no such header.
    """
    for key, value in scope.get("headers") or []:
        if _header_text(key).lower() == name:
            return _header_text(value)
    return ""


def _iter_body_payloads(response_body: list[bytes]) -> Iterator[dict[str, Any]]:
    """Yield each JSON object the response body carries, oldest first.

    Covers both shapes the gateway forwards: an SSE stream of ``data:`` lines,
    where ``[DONE]`` and unparseable lines are skipped, and a single
    non-streaming JSON document, after which the scan stops because there is
    nothing else in it.

    Args:
        response_body: Raw response body bytes as they were sent.

    Yields:
        Each parsed JSON object found in the body.
    """
    try:
        body_str = b"".join(response_body).decode("utf-8")
    except UnicodeDecodeError:
        return

    for line in body_str.split("\n"):
        line = line.strip()
        if not line:
            continue
        is_data_line = line.startswith("data:")
        candidate = line[5:].strip() if is_data_line else line
        if candidate == "[DONE]":
            continue
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if not isinstance(parsed, dict):
            continue
        yield parsed
        if not is_data_line:
            return


def _served_model(response_body: list[bytes]) -> str | None:
    """The model name the backend reported for itself, if it reported one.

    OpenAI-compatible backends echo the checkpoint they actually served in the
    ``model`` field of the JSON body or of each stream chunk - which is not
    necessarily the name the gateway asked for, since a client alias is kept
    stable while the served checkpoint changes.  The first payload carrying a
    non-empty value wins.

    Args:
        response_body: Raw response body bytes as they were sent.

    Returns:
        The reported model name, or ``None`` when no payload carried one.
    """
    for payload in _iter_body_payloads(response_body):
        served = payload.get("model")
        if isinstance(served, str) and served:
            return served
    return None


def _error_event(response_body: list[bytes]) -> str | None:
    """The first provider error event carried in the response body.

    Both providers turn an upstream failure that arrives inside a stream into a
    ``data: {"error": {...}}`` event yielded after HTTP 200 was already sent, so
    the status line alone cannot be where an error is read from.

    Args:
        response_body: Raw response body bytes as they were sent.

    Returns:
        The error text truncated to 500 characters, or ``None`` when the body
        held no error event.
    """
    for payload in _iter_body_payloads(response_body):
        error_value = payload.get("error")
        if error_value is not None:
            return _truncate(error_value, 500)
    return None


class SessionLogger:
    """Append-only JSONL logger.

    Creates the parent directory if absent.  Flushes after each write
    so a crash does not lose the tail.  Thread-safe via a lock.

    Attributes:
        path: Path to the JSONL file.
        _lock: Thread lock for safe concurrent writes.
        _file: Open file handle in append mode.
    """

    def __init__(self, path: str) -> None:
        """Initialize the session logger.

        Creates the parent directory if absent and opens the file in
        append mode.

        Args:
            path: Path to the JSONL log file.
        """
        self._path = path
        self._lock = threading.Lock()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._file = open(path, "a", encoding="utf-8")  # noqa: SIM115

    def write(self, record: dict[str, Any]) -> None:
        """Append a single JSON record to the log file.

        Flushes after each write.  The caller must NOT hold ``_lock`` —
        this method acquires it internally.

        Args:
            record: The session record to write.
        """
        line = json.dumps(record, default=str) + "\n"
        with self._lock:
            self._file.write(line)
            self._file.flush()

    def close(self) -> None:
        """Close the log file handle."""
        if self._file is not None and not self._file.closed:
            self._file.close()

    def __del__(self) -> None:
        """Ensure the file handle is closed on garbage collection."""
        try:
            self.close()
        except Exception:
            pass


class SessionLoggerMiddleware:
    """ASGI middleware that logs completed ``/v1/chat/completions`` requests.

    Reads context metadata from ``request.scope`` (populated by the
    chat endpoint handler) and appends one JSON line per completed
    request.  Write failures are silently dropped so they never affect
    the response.

    Only logs requests to ``/v1/chat/completions`` — skips
    ``/health``, ``/version``, ``/v1/models``.
    """

    def __init__(self, app: Any) -> None:
        """Initialize the middleware.

        Args:
            app: The ASGI application.
        """
        self._app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        """Process the request and log the response.

        Args:
            scope: The ASGI scope.
            receive: The ASGI receive callable.
            send: The ASGI send callable.
        """
        settings = get_settings()
        if not settings.session_log_enabled:
            await self._app(scope, receive, send)
            return

        # Only log /v1/chat/completions requests.
        path = scope.get("path", "")
        if path != "/v1/chat/completions":
            await self._app(scope, receive, send)
            return

        response_body: list[bytes] = []
        response_status: int = 0
        logger_instance: SessionLogger | None = None

        try:
            # Capture timing start.
            start_time = time.perf_counter()

            async def _send(message: dict[str, Any]) -> None:
                nonlocal response_status
                if message["type"] == "http.response.start":
                    response_status = message.get("status", response_status)
                elif message["type"] == "http.response.body":
                    body = message.get("body", b"")
                    if body:
                        response_body.append(body)
                # ALWAYS forward the event downstream, or the client never
                # receives the response.
                await send(message)

            # Call the next app in the chain.
            try:
                await self._app(scope, receive, _send)
            finally:
                # Read metadata from request.scope (populated by chat.py).
                # Built in a finalizer rather than after the call, because a stream
                # whose generator raised propagates out of that call — and this
                # record is the only place that outcome is ever written down.
                record = self._build_record(
                    scope,
                    start_time,
                    response_status,
                    response_body,
                )

                logger_instance = SessionLogger(settings.session_log_path)

                try:
                    logger_instance.write(record)
                except Exception:
                    logger.warning(
                        "session_log write failed",
                        exc_info=True,
                    )
                    # Drop the record — never affect the response.
        except Exception:
            logger.warning(
                "session_log middleware failed",
                exc_info=True,
            )
        finally:
            if logger_instance is not None:
                logger_instance.close()

    @staticmethod
    def _build_record(
        scope: dict[str, Any],
        start_time: float,
        response_status: int,
        response_body: list[bytes],
    ) -> dict[str, Any]:
        """Build a session log record from the request/response metadata.

        Args:
            scope: The ASGI scope.
            start_time: perf_counter timestamp before the request.
            response_status: HTTP response status code.
            response_body: Raw response body bytes.

        Returns:
            A session log record dict.
        """
        # --- basic fields ---
        request_id = scope.get("request_id", "")
        now = _utc_timestamp()

        # Request body from scope (populated by FastAPI).
        request_data = scope.get("request_data", {})

        model = request_data.get("model", "")
        stream = request_data.get("stream", False)

        messages = request_data.get("messages", [])
        n_messages = len(messages)

        # Last user message.
        last_user_message = ""
        for msg in reversed(messages):
            if isinstance(msg, dict) and msg.get("role") == "user":
                last_user_message = _truncate(
                    content_to_text(msg.get("content", "")),
                    500,
                )
                break

        # Conversation key.
        conversation_key = scope.get("session_conversation_key", "__new__")

        # --- context metadata (from RepositoryContextStage) ---
        context = {
            "status": scope.get("session_context_status", "disabled"),
            "symbols_selected": scope.get("session_symbols_selected", 0),
            "symbols_new": scope.get("session_symbols_new", 0),
            "symbols_suppressed": scope.get("session_symbols_suppressed", 0),
            "estimated_tokens": scope.get("session_estimated_tokens", 0),
            "max_tokens": scope.get("session_context_max_tokens", 0),
            "primary_symbol": scope.get("session_primary_symbol", ""),
            # Why an "empty" record is empty, and "" on every other path.  The
            # stage states it on the result it returns; see the schema above.
            "empty_reason": scope.get("session_context_empty_reason", ""),
            # Count-only view of change-aware ranking: whether the working-tree
            # bonus changed the context that was sent, measured against the same
            # request re-ranked without the bonus.  Changed file paths are never
            # recorded, and the defaults come from the stage's own inert values
            # so a record can never lack a field the stage can emit.
            **{
                key: scope.get(f"session_{key}", default)
                for key, default in INERT_PROMOTION.items()
            },
            # The conversation's own file activity, nested in one dict rather than
            # spread across this section beside the promotion fields (roadmap C1).  The
            # endpoint already sanitized it, so a request that never reached the tracker
            # states the unavailable shape rather than lacking keys the analyzer reads.
            "file_activity": scope.get("session_file_activity", INERT_FILE_ACTIVITY),
        }

        # Intent from PlanningStage.
        intent = scope.get("session_intent", "DEFAULT")
        planning = {
            "user_message_count": scope.get("session_planning_user_message_count", 0),
            "last_user_message": _truncate(
                scope.get("session_planning_last_user_message", ""),
                500,
            ),
            "matched_keyword": scope.get("session_planning_matched_keyword", ""),
        }
        if override := scope.get("session_planning_context_intent_override", ""):
            planning["context_intent_override"] = override
        if ignored := scope.get("session_planning_context_intent_ignored", ""):
            planning["context_intent_ignored"] = ignored

        # Backend model, and the rest of the identity the resolution stage read.
        # ``backend_model`` keeps its older fallback to the client alias: a request
        # whose resolution produced no definition has no other name to state.  A
        # provider and a context window have no alias to fall back to, so they
        # state null instead.
        backend_model = scope.get("session_backend_model", model)
        scope_provider = scope.get("session_provider")
        provider = scope_provider if isinstance(scope_provider, str) and scope_provider else None
        scope_context_window = scope.get("session_context_window")
        context_window = (
            scope_context_window
            if isinstance(scope_context_window, int) and not isinstance(scope_context_window, bool)
            else None
        )
        # The name the backend gave the model it actually served, and the client's
        # own self-reported name (bounded shorter than a message preview: a
        # User-Agent is never the text under analysis).
        served_model = _served_model(response_body)
        client_user_agent = _truncate(_header_value(scope, "user-agent"), 200)

        # --- usage (from provider response) ---
        usage: dict[str, Any] = {"prompt_tokens": None, "completion_tokens": None}
        if response_body:
            try:
                body_str = b"".join(response_body).decode("utf-8")
                # For streaming responses, the last data line contains usage.
                # For non-streaming, it's the full JSON.
                for line in body_str.split("\n"):
                    line = line.strip()
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str != "[DONE]":
                            try:
                                chunk = json.loads(data_str)
                                # OpenAI-compatible servers may send
                                # ``"usage": null`` on every chunk before the
                                # last; skip it rather than raise, which would
                                # drop the whole record, and never let it
                                # overwrite a usage object already read.
                                chunk_usage = (
                                    chunk.get("usage") if isinstance(chunk, dict) else None
                                )
                                if isinstance(chunk_usage, dict):
                                    usage = {
                                        "prompt_tokens": chunk_usage.get("prompt_tokens"),
                                        "completion_tokens": chunk_usage.get(
                                            "completion_tokens"
                                        ),
                                    }
                            except (json.JSONDecodeError, KeyError):
                                pass
                    elif line and not line.startswith("data:"):
                        # Try parsing as direct JSON (non-streaming).
                        try:
                            parsed = json.loads(line)
                            parsed_usage = (
                                parsed.get("usage") if isinstance(parsed, dict) else None
                            )
                            if isinstance(parsed_usage, dict):
                                usage = {
                                    "prompt_tokens": parsed_usage.get("prompt_tokens"),
                                    "completion_tokens": parsed_usage.get("completion_tokens"),
                                }
                                break
                        except json.JSONDecodeError:
                            pass
            except UnicodeDecodeError:
                pass

        # --- timing ---
        total_ms = round((time.perf_counter() - start_time) * 1000, 1)
        ttft_ms = scope.get("session_ttft_ms")
        if ttft_ms is not None:
            ttft_ms = round(ttft_ms, 1)

        # Timing breakdown from stage durations.
        stage_durations_ms = scope.get("session_stage_durations_ms", {})
        pipeline_ms = scope.get("session_pipeline_ms")
        provider_wait_ms = scope.get("session_provider_wait_ms")

        # --- history capping metadata ---
        history_cap_enabled = scope.get("session_history_cap_enabled", False)
        history_cap_applied = scope.get("session_history_cap_applied", False)
        history_cap_budget = scope.get("session_history_cap_budget", 0)
        history_dropped_count = scope.get("session_history_dropped_count", 0)
        history_tokens_after = scope.get("session_history_tokens_after", 0)
        history_section = {
            "cap_enabled": bool(history_cap_enabled),
            "cap_applied": bool(history_cap_applied),
            "budget": history_cap_budget if history_cap_budget is not None else 0,
            "dropped_count": history_dropped_count if history_dropped_count is not None else 0,
            "tokens_after": history_tokens_after if history_tokens_after is not None else 0,
        }
        # The opt-in history-shape summary, nested beside the cap fields it
        # describes rather than replacing any of them.  Absent - not null, not
        # empty - when the knob is off or the pipeline never reached the point
        # it measures, so a default-off record keeps the exact shape it had
        # before this field existed.
        history_shape = scope.get("session_history_shape")
        if isinstance(history_shape, dict):
            history_section["shape"] = history_shape

        # Build the stages sub-dict with the expected keys.
        _known_stages = [
            "model_resolution_ms",
            "planning_ms",
            "repository_context_ms",
            "workflow_ms",
            "provider_ms",
        ]
        stages_breakdown: dict[str, float] = {}
        for key in _known_stages:
            val = stage_durations_ms.get(key)
            if val is not None:
                stages_breakdown[key] = round(float(val), 1)
        # Capture any extra stages not in the known list.
        for key, val in stage_durations_ms.items():
            if key not in stages_breakdown:
                stages_breakdown[key] = round(float(val), 1)

        # --- status and error ---
        # An error is read from the buffered body as well as from the status line.
        # Both providers forward an upstream failure that arrives inside a stream as
        # a ``data: {"error": ...}`` event, and HTTP 200 has already been committed
        # by the time it is sent, so the status line cannot carry it.  A stream
        # whose generator raised instead usually leaves no event behind at all, so
        # the outcome the endpoint's own wrapper wrote is the third place a failure
        # can be recorded.
        error = _error_event(response_body)
        status = "ok" if response_status < 400 else "error"
        if error is not None:
            status = "error"
        scope_stream_outcome = scope.get("session_stream_outcome") if stream else None
        stream_outcome = (
            scope_stream_outcome
            if isinstance(scope_stream_outcome, str) and scope_stream_outcome
            else None
        )
        if stream_outcome == "stream_error":
            status = "error"
            if error is None:
                error = _truncate(scope.get("session_stream_error"), 500) or None

        # --- answer preview ---
        answer_preview = ""
        if response_body and status == "ok":
            answer_preview = _extract_answer_preview(response_body)

        record: dict[str, Any] = {
            "timestamp": now,
            "request_id": request_id,
            "conversation_key": conversation_key,
            "model": model,
            "backend_model": backend_model,
            "provider": provider,
            "context_window": context_window,
            "served_model": served_model,
            "client_user_agent": client_user_agent,
            "stream": stream,
            "stream_outcome": stream_outcome,
            "n_messages": n_messages,
            "last_user_message": last_user_message,
            "context": context,
            "intent": intent,
            "planning": planning,
            "usage": usage,
            "timing": {
                "total_ms": total_ms,
                "ttft_ms": ttft_ms,
                "pipeline_ms": pipeline_ms,
                "provider_wait_ms": provider_wait_ms,
                "stages": stages_breakdown,
            },
            "history": history_section,
            "status": status,
            "error": error,
            "answer_preview": answer_preview,
        }

        # --- explicit client session correlation ---
        # Written onto the scope by the chat endpoint before the pipeline ran, so
        # it is present on a success, a stream and an error after endpoint entry
        # alike, and absent from every record of a gateway that never enabled the
        # feature.  What gets serialized is rebuilt by ``session_record_field``
        # rather than passed through: only ``schema``, ``source`` and a
        # re-validated ``id`` can reach the line, and an invalid raw value never
        # can.  There is no fallback here - no conversation key, no transcript
        # digest, no gateway-minted substitute stands in for a client that said
        # nothing.
        session_field = session_record_field(scope.get(SESSION_CORRELATION_SCOPE_KEY))
        if session_field is not None:
            record["session"] = session_field

        return record
