"""M1+M2: local forwarding proxy on 127.0.0.1:8888.

M1: forwards plain-HTTP requests to their real destination.
M2: accepts CONNECT, establishes a raw TCP tunnel, and relays bytes
both ways so HTTPS can pass through. The tunnel is never decrypted:
no TLS interception, no MITM. Only tunnel metadata is logged (see
db.py) - destination, timing, byte counts, result - never payload
content, headers, keys, or bodies.

M3: the trace ID above is carried across two agents (A -> proxy
-> B -> proxy -> upstream) with no change to M1/M2 behaviour; both
legs log under the same trace_id, distinguished by dest/endpoint.
M4: allowlist + rate limit. Only destinations on the configurable
allowlist (default: local test hosts 127.0.0.1 / localhost / ::1)
are forwarded. Anything else is blocked at the proxy (HTTP 403,
CONNECT tunnel never opened) and logged outcome=blocked,
reason=not_allowlisted. More than RATE_LIMIT requests to one
destination inside RATE_WINDOW_SECONDS gets 429, is logged
outcome=rate_limited, reason=rate_limited, and is never forwarded;
after the window passes, requests pass again. Blocked and
rate-limited attempts still log trace, destination, method, status,
and latency, with zero forwarded bytes. No TLS decryption (as M2).

Trace ID: an incoming X-Trace-Id is forwarded with CR/LF stripped;
a line break would split the answer, and real ids never hold one;
if absent one is generated, added to the upstream request, and returned
to the client in the X-Trace-Id response header.

Never logged: Authorization / API-key headers and request/response
bodies. Token counts are recorded only when the upstream JSON response
itself reports `usage`; cost is never invented (stays 0.0).

Steer Pause one Run: a human pauses one Run by trace_id. The pause is
journaled first (outcome paused, verdict unknown), then that Run's live
tunnel is cut and its later traffic is refused. Other Runs are not
touched. A retry without a fresh Verify is blocked and journaled;
after a fresh Verify the retry is allowed and journaled. Pause rows
are metadata only and always cost $0.00.

Steer Redirect one Run: a human moves one Run to a new allowlisted
loopback destination by trace_id. The redirect is journaled first
(outcome redirected, verdict unknown), then the Run's live tunnel is
cut and later traffic for that trace_id goes to the new destination.
Other Runs keep their routes. A redirect to a non-allowlisted name is
refused and journaled, and the Run stays where it was: never back to
the old destination, never forward to the refused one. A retry on the
new destination without a fresh Verify is blocked and journaled; after
a fresh Verify it is allowed and journaled. Redirect rows are metadata
only and always cost $0.00.

Steer Red button: a human stops all Runs at once. Every known Run gets
a stop row first (outcome stopped, verdict unknown), then every live
tunnel is cut. No Run keeps working, paused or flowing. After the
button, any traffic without a fresh human approval plus Verify is
refused and journaled: no fail-open to new Runs, and old Runs never
restart on their own. A fresh approval plus Verify lets a new Run
through; old Runs stay stopped. The journal is only added to, never
deleted. Stop rows are metadata only and always cost $0.00.
"""

from __future__ import annotations

import argparse
import array
from collections import Counter
import contextlib
import ctypes
import datetime
import http.client
import importlib.util
import ipaddress
import json
import math
import os
import select
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from types import FunctionType, MappingProxyType
import uuid
import weakref
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import overload
from urllib.parse import urlparse

import meter as meter_module
import db as db_module

# M4 policy defaults (configurable via serve()/CLI).
DEFAULT_ALLOWLIST = ("127.0.0.1", "localhost", "::1")
RATE_LIMIT = 100  # max forwarded requests per destination ...
RATE_WINDOW_SECONDS = 10.0  # ... inside this sliding window
RELAY_IDLE_TIMEOUT_SECONDS = 30.0  # tunnel silence before relay gives up
# Pytest re-run (Verify read profile, restored Dec 8, 2026; ledger D3):
# one fixed command, pytest only, no argv from the claim. A suite can
# take minutes; the bound is in code, never in the claim.
PYTEST_RERUN_TIMEOUT_SECONDS = 300.0


def _timeout_words(seconds) -> str:
    """Plain words for a tunnel the cutoff closed, with the seconds."""
    return f"closed after {float(seconds):g}s silent"


MAX_REQUEST_BODY_BYTES = 10 * 1024 * 1024  # bigger request bodies get a plain-words 413, never silent truncation
MAX_REQUEST_LINE_BYTES = 8192  # longer request lines get a plain-words 400
MAX_HEADER_BYTES = 65536  # more header bytes total get a plain-words 400
RELAY_CHUNK_BYTES = 65536  # stream step both ways: headers first, then body in chunks
MAX_BUFFERED_RESPONSE_BYTES = (
    1024 * 1024
)  # up to this many body bytes are read whole (row logged first); past it, or with no length, the body streams and its row lands when the stream ends

HOP_BY_HOP = {
    "connection",
    "keep-alive",
    "proxy-connection",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}


def _parse_port(text: str, authority: str) -> int:
    """Port number or ValueError; the caller answers 400."""
    port = int(text)
    if not 0 < port < 65536:
        raise ValueError(f"bad port in {authority!r}")
    return port


@overload
def _split_authority(authority: str, default_port: int) -> tuple[str, int]: ...


@overload
def _split_authority(authority: str, default_port: None) -> tuple[str, int | None]: ...


def _split_authority(authority: str, default_port: int | None) -> tuple[str, int | None]:
    """Split host[:port]; bracketed [v6]:port keeps brackets off the host.

    A bare IPv6 address (more than one colon, no brackets) is the host
    with no port. Raises ValueError on a bad or missing port.
    """
    text = authority.strip()
    if text.startswith("["):
        end = text.find("]")
        if end == -1:
            raise ValueError(f"bad authority {authority!r}")
        host = text[1:end]
        rest = text[end + 1 :]
        if not rest:
            return host, default_port
        if not rest.startswith(":"):
            raise ValueError(f"bad authority {authority!r}")
        return host, _parse_port(rest[1:], authority)
    if text.count(":") > 1:
        return text, default_port
    host, sep, port = text.rpartition(":")
    if not sep:
        return text, default_port
    return host, _parse_port(port, authority)


def _dotted_numbers_value(text: str) -> int | None:
    """inet_aton-style value for 1-4 numeric parts, else None.

    Parts may be decimal, 0x hex, or 0-prefixed octal, so 0x7f.0.0.1,
    0177.0.0.1, 127.1, and 2130706433 all reduce to 127.0.0.1.
    Non-numeric text returns None and is treated as a hostname.
    """
    parts = text.split(".")
    if not 1 <= len(parts) <= 4:
        return None
    nums = []
    for part in parts:
        if not part:
            return None
        try:
            if part.lower().startswith("0x"):
                nums.append(int(part, 16))
            elif len(part) > 1 and part.startswith("0") and part.isdigit():
                nums.append(int(part, 8))
            elif part.isdigit():
                nums.append(int(part, 10))
            else:
                return None
        except ValueError:
            return None
    width = {1: 32, 2: 24, 3: 16, 4: 8}[len(nums)]
    if any(n > 255 for n in nums[:-1]) or nums[-1] >= (1 << width):
        return None
    value = 0
    for num, shift in zip(nums, (24, 16, 8)[: len(nums) - 1] + (0,)):
        value |= num << shift
    return value


def _format_label(host: str, port: int | None) -> str:
    """host:port for log rows; brackets back on a bare IPv6 host."""
    if port is None:
        return host
    if ":" in host and not host.startswith("["):
        return f"[{host}]:{port}"
    return f"{host}:{port}"


def _clean_trace_id(value: str | None) -> str:
    """One safe trace id: the incoming value with CR/LF stripped.

    A request header can carry a line break, which would split the
    answer when Iris repeats it in X-Trace-Id. Strip those at the
    door: real ids never hold one. Clean once here and every send
    site below is covered.
    """
    return (value or str(uuid.uuid4())).replace("\r", "").replace("\n", "")


def _normalize_host(text: str) -> str:
    """One canonical spelling per host, for allowlist matching only.

    Lowercase, no brackets, no trailing dot; every numeric IP form
    (hex/octal/short/decimal, IPv4-mapped IPv6) reduced to the plain
    address. Names that are not IPs compare as plain lowercase text,
    so "localhost" never equals 127.0.0.1: no DNS is consulted.
    """
    cleaned = text.strip().lower()
    if len(cleaned) > 1 and cleaned.endswith("."):
        cleaned = cleaned[:-1]
    if cleaned.startswith("[") and cleaned.endswith("]"):
        cleaned = cleaned[1:-1]
    try:
        addr = ipaddress.ip_address(cleaned)
    except ValueError:
        addr = None
    if addr is not None:
        mapped = getattr(addr, "ipv4_mapped", None)
        return str(mapped) if mapped is not None else str(addr)
    value = _dotted_numbers_value(cleaned)
    if value is not None:
        try:
            return str(ipaddress.IPv4Address(value))
        except ValueError:
            pass
    return cleaned


_NEVER_PORT = object()  # allowlist entry port that matches nothing


class _BodyTooBig(Exception):
    """Request body past MAX_REQUEST_BODY_BYTES; the caller answers 413."""


class _BadFraming(Exception):
    """Request framing the proxy refuses; the caller answers 400."""


def _usage_input_tokens(body: bytes, content_type: str) -> int:
    """Tokens only if the API response itself reports usage; else 0."""
    if "json" not in (content_type or "").lower():
        return 0
    try:
        payload = json.loads(body.decode("utf-8", errors="strict"))
    except Exception:
        return 0
    usage = payload.get("usage") if isinstance(payload, dict) else None
    if not isinstance(usage, dict):
        return 0
    for key in ("input_tokens", "prompt_tokens"):
        value = usage.get(key)
        if isinstance(value, int):
            return value
    return 0


def _retry_reason(attempt: int) -> str:
    """Retry marker for a log row: 'retry' unless this is attempt 1."""
    return "retry" if attempt > 1 else ""


class _ClaimCaptureError(TypeError):
    """Raised when a claim value cannot be captured into an owned copy."""


_EXACT_IMMUTABLE_SCALARS = (bool, int, float, str, bytes)
_CTYPES_SIMPLE_CDATA = getattr(ctypes, "_SimpleCData", ())
_CTYPES_BUFFER_BASES = (ctypes.Array, ctypes.Structure, ctypes.Union) + (
    (_CTYPES_SIMPLE_CDATA,) if isinstance(_CTYPES_SIMPLE_CDATA, type) else ()
)
_FROZEN_LIST_TAG = object()
_FROZEN_TUPLE_TAG = object()
_NAN_KEY_SENTINEL = object()
_MAX_CAPTURE_DEPTH = 500
_KNOWN_LOCAL_KINDS = ("sqlite", "local-file", "pytest-rerun")


def _has_python_buffer_hook(value) -> bool:
    """True when value's class hierarchy defines a Python __buffer__ method."""
    return any(isinstance(cls.__dict__.get("__buffer__"), FunctionType) for cls in type(value).__mro__)


def _is_trusted_ctypes_array(value) -> bool:
    """True for standard ctypes.Array instances without Python overrides."""
    return (
        isinstance(value, ctypes.Array)
        and type(value).__getitem__ is ctypes.Array.__getitem__
        and type(value).__len__ is ctypes.Array.__len__
        and not _has_python_buffer_hook(value)
    )


def _is_trusted_c_buffer(value) -> bool:
    """True for stdlib C-level buffer objects without Python __buffer__ hooks."""
    if _has_python_buffer_hook(value):
        return False
    if type(value) is array.array:
        return True
    return isinstance(value, _CTYPES_BUFFER_BASES)


def _capture_dict_key(key, _active: set[int], _depth: int = 0):
    """Capture a metadata or named-parameter dict key strictly to prevent collisions."""
    if _depth > _MAX_CAPTURE_DEPTH:
        raise _ClaimCaptureError("claim nesting too deep")
    if key is None:
        return None
    ktype = type(key)
    if ktype in _EXACT_IMMUTABLE_SCALARS:
        return key
    if ktype is tuple:
        obj_id = id(key)
        if obj_id in _active:
            raise _ClaimCaptureError("cyclic tuple key in claim")
        _active.add(obj_id)
        try:
            return tuple(_capture_dict_key(item, _active, _depth + 1) for item in key)
        finally:
            _active.discard(obj_id)
    if isinstance(key, memoryview):
        try:
            if not (key.readonly and key.ndim == 1 and key.format == "B" and key.c_contiguous):
                raise _ClaimCaptureError("ambiguous buffer key in claim")
            return key.tobytes()
        except _ClaimCaptureError:
            raise
        except Exception as exc:
            raise _ClaimCaptureError("memoryview key could not be captured") from exc
    raise _ClaimCaptureError(f"unsupported claim key type: {ktype.__name__}")


def _capture_blob_value(value):
    """Capture a single SQLite parameter value (scalar or BLOB), copying buffers to bytes."""
    if value is None:
        return None
    vtype = type(value)
    if vtype in _EXACT_IMMUTABLE_SCALARS:
        return value
    if vtype is bytearray:
        return bytes(value)
    if isinstance(value, memoryview):
        try:
            if not value.c_contiguous:
                raise _ClaimCaptureError("non-contiguous memoryview in claim value")
            return value.tobytes()
        except _ClaimCaptureError:
            raise
        except Exception as exc:
            raise _ClaimCaptureError("memoryview value could not be captured") from exc
    if _is_trusted_c_buffer(value):
        try:
            mv = memoryview(value)
        except Exception as exc:
            raise _ClaimCaptureError(f"buffer value could not be captured: {vtype.__name__}") from exc
        try:
            if not mv.c_contiguous:
                raise _ClaimCaptureError("non-contiguous buffer in claim value")
            return mv.tobytes()
        except _ClaimCaptureError:
            raise
        except Exception as exc:
            raise _ClaimCaptureError(f"buffer value could not be captured: {vtype.__name__}") from exc
        finally:
            mv.release()
    raise _ClaimCaptureError(f"unsupported claim parameter value type: {vtype.__name__}")


def _capture_sqlite_params(value, _active: set[int], _depth: int = 0):
    """Capture SQLite params in parameter-collection role without flattening sequences to bytes."""
    if _depth > _MAX_CAPTURE_DEPTH:
        raise _ClaimCaptureError("claim nesting too deep")
    if value is None:
        return None
    vtype = type(value)
    if vtype is dict:
        obj_id = id(value)
        if obj_id in _active:
            raise _ClaimCaptureError("cyclic params dict in claim")
        _active.add(obj_id)
        try:
            try:
                items = list(value.items())
            except RuntimeError as exc:
                raise _ClaimCaptureError("params dict changed during capture") from exc
            out: dict = {}
            seen_sigs: set = set()
            for k, v in items:
                ck = _capture_dict_key(k, _active, _depth + 1)
                try:
                    sig = _strict_key_signature(ck)
                    if sig in seen_sigs or ck in out:
                        raise _ClaimCaptureError("metadata key collision in params")
                    seen_sigs.add(sig)
                except TypeError as exc:
                    raise _ClaimCaptureError(f"unhashable captured key: {type(ck).__name__}") from exc
                out[ck] = _capture_blob_value(v)
            return out
        finally:
            _active.discard(obj_id)
    if vtype in (list, tuple):
        obj_id = id(value)
        if obj_id in _active:
            raise _ClaimCaptureError("cyclic params sequence in claim")
        _active.add(obj_id)
        try:
            try:
                elems = list(value)
            except RuntimeError as exc:
                raise _ClaimCaptureError("params sequence changed during capture") from exc
            captured = [_capture_blob_value(item) for item in elems]
            return captured if vtype is list else tuple(captured)
        finally:
            _active.discard(obj_id)
    if vtype in (bytes, bytearray):
        return tuple(value)
    if vtype is str:
        return tuple(value)
    if isinstance(value, memoryview):
        try:
            if value.ndim != 1:
                raise _ClaimCaptureError("parameter sequence memoryview must be 1-dimensional")
            elems = [value[i] for i in range(len(value))]
        except _ClaimCaptureError:
            raise
        except Exception as exc:
            raise _ClaimCaptureError("memoryview parameter sequence could not be captured") from exc
        return tuple(_capture_blob_value(item) for item in elems)
    if vtype is array.array or _is_trusted_ctypes_array(value):
        try:
            elems = [value[i] for i in range(len(value))]
        except Exception as exc:
            raise _ClaimCaptureError(f"parameter sequence could not be captured: {vtype.__name__}") from exc
        return tuple(_capture_blob_value(item) for item in elems)
    raise _ClaimCaptureError(f"unsupported params collection type: {vtype.__name__}")


def _capture_expected_row_cell(value):
    """Capture one expected_rows cell, accepting only values with unambiguous Python equality."""
    if value is None:
        return None
    vtype = type(value)
    if vtype in _EXACT_IMMUTABLE_SCALARS:
        return value
    if vtype is bytearray:
        return bytes(value)
    if isinstance(value, memoryview):
        try:
            if not (value.ndim == 1 and value.format == "B" and value.c_contiguous):
                raise _ClaimCaptureError("ambiguous buffer in expected_rows")
            return value.tobytes()
        except _ClaimCaptureError:
            raise
        except Exception as exc:
            raise _ClaimCaptureError("memoryview in expected_rows could not be captured") from exc
    raise _ClaimCaptureError(f"unsupported expected_rows cell type: {vtype.__name__}")


def _capture_expected_rows(value, _active: set[int]):
    """Capture SQLite expected_rows preserving list/tuple container structure."""
    if value is None:
        return None
    vtype = type(value)
    if vtype not in (list, tuple):
        raise _ClaimCaptureError(f"expected_rows must be list or tuple, got {vtype.__name__}")
    obj_id = id(value)
    if obj_id in _active:
        raise _ClaimCaptureError("cyclic expected_rows in claim")
    _active.add(obj_id)
    try:
        try:
            raw_rows = list(value)
        except RuntimeError as exc:
            raise _ClaimCaptureError("expected_rows changed during capture") from exc
        out_rows = []
        for row in raw_rows:
            rtype = type(row)
            if rtype in (list, tuple):
                rid = id(row)
                if rid in _active:
                    raise _ClaimCaptureError("cyclic row in expected_rows")
                _active.add(rid)
                try:
                    cells = [_capture_expected_row_cell(cell) for cell in list(row)]
                    out_rows.append(cells if rtype is list else tuple(cells))
                finally:
                    _active.discard(rid)
            else:
                out_rows.append(_capture_expected_row_cell(row))
        return out_rows if vtype is list else tuple(out_rows)
    finally:
        _active.discard(obj_id)


def _capture_text_or_path_field(value, *, allow_bytes: bool = False):
    """Capture a text or filesystem-path field, refusing mutable buffers and subclasses."""
    if value is None or type(value) is str:
        return value
    if allow_bytes and type(value) is bytes:
        return value
    raise _ClaimCaptureError(f"unsupported text or path field type: {type(value).__name__}")


def _capture_generic_value(value, _active: set[int], _depth: int = 0):
    """Capture a general metadata or done_clause value with key-collision refusal."""
    if _depth > _MAX_CAPTURE_DEPTH:
        raise _ClaimCaptureError("claim nesting too deep")
    if value is None:
        return None
    vtype = type(value)
    if vtype in _EXACT_IMMUTABLE_SCALARS:
        return value
    if vtype is bytearray:
        return bytes(value)
    if isinstance(value, memoryview):
        try:
            if not value.c_contiguous:
                raise _ClaimCaptureError("non-contiguous memoryview in claim")
            return value.tobytes()
        except _ClaimCaptureError:
            raise
        except Exception as exc:
            raise _ClaimCaptureError("memoryview could not be captured") from exc
    if vtype in (list, tuple, dict):
        obj_id = id(value)
        if obj_id in _active:
            raise _ClaimCaptureError("cyclic container in claim")
        _active.add(obj_id)
        try:
            if vtype is list:
                try:
                    return [_capture_generic_value(item, _active, _depth + 1) for item in list(value)]
                except RuntimeError as exc:
                    raise _ClaimCaptureError("list changed during capture") from exc
            if vtype is tuple:
                return tuple(_capture_generic_value(item, _active, _depth + 1) for item in list(value))
            try:
                items = list(value.items())
            except RuntimeError as exc:
                raise _ClaimCaptureError("dict changed during capture") from exc
            out: dict = {}
            seen_sigs: set = set()
            for k, v in items:
                ck = _capture_dict_key(k, _active, _depth + 1)
                try:
                    sig = _strict_key_signature(ck)
                    if sig in seen_sigs or ck in out:
                        raise _ClaimCaptureError("metadata key collision in claim")
                    seen_sigs.add(sig)
                except TypeError as exc:
                    raise _ClaimCaptureError(f"unhashable captured key: {type(ck).__name__}") from exc
                out[ck] = _capture_generic_value(v, _active, _depth + 1)
            return out
        finally:
            _active.discard(obj_id)
    if _is_trusted_c_buffer(value):
        try:
            mv = memoryview(value)
        except Exception as exc:
            raise _ClaimCaptureError(f"buffer could not be captured: {vtype.__name__}") from exc
        try:
            if not mv.c_contiguous:
                raise _ClaimCaptureError("non-contiguous buffer in claim")
            return mv.tobytes()
        except _ClaimCaptureError:
            raise
        except Exception as exc:
            raise _ClaimCaptureError(f"buffer could not be captured: {vtype.__name__}") from exc
        finally:
            mv.release()
    raise _ClaimCaptureError(f"unsupported claim value type: {vtype.__name__}")


def _capture_claim_dict(value: dict, _active: set[int], _depth: int = 0) -> dict:
    """Capture a claim dict by field and role, refusing key collisions before any read."""
    if _depth > _MAX_CAPTURE_DEPTH:
        raise _ClaimCaptureError("claim nesting too deep")
    obj_id = id(value)
    if obj_id in _active:
        raise _ClaimCaptureError("cyclic claim dict")
    _active.add(obj_id)
    try:
        try:
            items = list(value.items())
        except RuntimeError as exc:
            raise _ClaimCaptureError("claim dict changed during capture") from exc
        captured_entries = []
        seen_keys: set = set()
        seen_sigs: set = set()
        raw_kind = None
        for k, v in items:
            ck = _capture_dict_key(k, _active, _depth + 1)
            try:
                sig = _strict_key_signature(ck)
                if sig in seen_sigs or ck in seen_keys:
                    raise _ClaimCaptureError("metadata key collision in claim")
                seen_sigs.add(sig)
                seen_keys.add(ck)
            except TypeError as exc:
                raise _ClaimCaptureError(f"unhashable captured key: {type(ck).__name__}") from exc
            if ck == "kind":
                raw_kind = v
            captured_entries.append((ck, v))

        kind = _capture_text_or_path_field(raw_kind) if "kind" in seen_keys else None
        out: dict = {}
        for ck, raw_v in captured_entries:
            if ck in ("kind", "idempotency_key"):
                out[ck] = _capture_text_or_path_field(raw_v)
            elif kind == "sqlite" and ck == "db":
                out[ck] = _capture_text_or_path_field(raw_v, allow_bytes=True)
            elif kind == "sqlite" and ck == "sql":
                out[ck] = _capture_text_or_path_field(raw_v)
            elif kind == "sqlite" and ck == "params":
                out[ck] = _capture_sqlite_params(raw_v, _active, _depth + 1)
            elif kind == "sqlite" and ck == "expected_rows":
                out[ck] = _capture_expected_rows(raw_v, _active)
            elif kind == "local-file" and ck == "path":
                out[ck] = _capture_text_or_path_field(raw_v, allow_bytes=True)
            elif kind == "local-file" and ck == "expected_text":
                if raw_v is None or type(raw_v) in _EXACT_IMMUTABLE_SCALARS:
                    out[ck] = raw_v
                else:
                    raise _ClaimCaptureError(f"unsupported expected_text type: {type(raw_v).__name__}")
            elif kind == "pytest-rerun" and ck == "root":
                out[ck] = _capture_text_or_path_field(raw_v)
            else:
                out[ck] = _capture_generic_value(raw_v, _active, _depth + 1)
        return out
    finally:
        _active.discard(obj_id)


def _capture_claim(value):
    """Capture a claim or value into a fully owned copy, or raise _ClaimCaptureError."""
    try:
        if type(value) is dict:
            return _capture_claim_dict(value, set())
        return _capture_generic_value(value, set())
    except RecursionError as exc:
        raise _ClaimCaptureError("claim nesting too deep") from exc


def _capture_done_clause(value):
    """Capture a done_clause (dict or None) into an owned copy, or raise _ClaimCaptureError."""
    if value is None:
        return None
    if type(value) is not dict:
        raise _ClaimCaptureError(f"done_clause must be dict or None, got {type(value).__name__}")
    try:
        return _capture_generic_value(value, set())
    except RecursionError as exc:
        raise _ClaimCaptureError("done_clause nesting too deep") from exc


def _capture_claim_submission_input(claim) -> dict:
    """Capture a submitted claim dict by field and role, refusing non-dict claims."""
    if type(claim) is not dict:
        raise _ClaimCaptureError(f"claim must be exact dict, got {type(claim).__name__}")
    try:
        return _capture_claim_dict(claim, set())
    except RecursionError as exc:
        raise _ClaimCaptureError("claim nesting too deep") from exc


def _strict_key_signature(key):
    """Return a strict type-tagged signature for a captured dict key."""
    ktype = type(key)
    if ktype is float:
        if math.isnan(key):
            return (float, _NAN_KEY_SENTINEL)
        return (float, key, math.copysign(1.0, key))
    if ktype is tuple:
        return (tuple, tuple(_strict_key_signature(item) for item in key))
    return (ktype, key)


def _values_equal_strict(a, b) -> bool:
    """Strict type-aware structural equality used to detect mid-capture mutations.

    Iterates explicitly over nested lists, tuples, and dicts so deep owned
    containers never exhaust the Python call stack during comparison.
    """
    stack = [(a, b)]
    while stack:
        left, right = stack.pop()
        ltype = type(left)
        if ltype is not type(right):
            return False
        if ltype is float:
            if math.isnan(left) and math.isnan(right):
                continue
            if not (left == right and math.copysign(1.0, left) == math.copysign(1.0, right)):
                return False
        elif ltype in (list, tuple):
            if len(left) != len(right):
                return False
            stack.extend(zip(left, right))
        elif ltype is dict:
            if len(left) != len(right):
                return False
            if not left:
                continue
            left_typed = {_strict_key_signature(k): v for k, v in left.items()}
            right_typed = {_strict_key_signature(k): v for k, v in right.items()}
            if len(left_typed) != len(left) or len(right_typed) != len(right):
                return False
            if left_typed.keys() != right_typed.keys():
                return False
            for tk, lv in left_typed.items():
                stack.append((lv, right_typed[tk]))
        elif left != right:
            return False
    return True


def _freeze_owned(value):
    """Convert an already-captured owned structure into a deeply immutable representation."""
    try:
        vtype = type(value)
        if vtype is dict:
            return MappingProxyType({k: _freeze_owned(v) for k, v in value.items()})
        if vtype is list:
            return (_FROZEN_LIST_TAG, tuple(_freeze_owned(item) for item in value))
        if vtype is tuple:
            return (_FROZEN_TUPLE_TAG, tuple(_freeze_owned(item) for item in value))
        return value
    except RecursionError as exc:
        raise _ClaimCaptureError("claim nesting too deep") from exc


def _thaw_owned(value):
    """Materialize a fresh mutable owned copy from a deeply immutable representation."""
    try:
        vtype = type(value)
        if vtype is MappingProxyType:
            return {k: _thaw_owned(v) for k, v in value.items()}
        if vtype is tuple and len(value) == 2:
            tag, items = value
            if tag is _FROZEN_LIST_TAG:
                return [_thaw_owned(item) for item in items]
            if tag is _FROZEN_TUPLE_TAG:
                return tuple(_thaw_owned(item) for item in items)
        return value
    except RecursionError as exc:
        raise _ClaimCaptureError("claim nesting too deep") from exc


class ClaimSubmission:
    """Immutable captured submission holding a claim, optional done clause, and key."""

    __slots__ = ("_frozen_claim", "_frozen_done", "_key")

    def __init__(self, frozen_claim, frozen_done, key: str):
        object.__setattr__(self, "_frozen_claim", frozen_claim)
        object.__setattr__(self, "_frozen_done", frozen_done)
        object.__setattr__(self, "_key", key)

    def __setattr__(self, name, value):
        raise AttributeError("ClaimSubmission is immutable")

    def __delattr__(self, name):
        raise AttributeError("ClaimSubmission is immutable")

    @property
    def idempotency_key(self) -> str:
        return self._key

    def thaw_claim(self) -> dict:
        out = _thaw_owned(self._frozen_claim)
        if not isinstance(out, dict):
            raise _ClaimCaptureError("frozen claim is not a dict")
        return out

    def thaw_done_clause(self):
        return _thaw_owned(self._frozen_done)


def freeze_verify_submission(claim, done_clause=None) -> ClaimSubmission:
    """Capture and freeze a Verify claim and optional done_clause into an immutable submission.

    Applies the same double-snapshot stability check as raw ``verify_read_back``
    so a single concurrent edit to either ``claim`` or ``done_clause`` during
    capture raises ``_ClaimCaptureError`` instead of freezing a mixed submission.
    """
    try:
        snap1_done = _capture_done_clause(done_clause)
        snap1_claim = _capture_claim_submission_input(claim)
        snap2_claim = _capture_claim_submission_input(claim)
        snap2_done = _capture_done_clause(done_clause)
        if not _values_equal_strict(snap1_claim, snap2_claim) or not _values_equal_strict(snap1_done, snap2_done):
            raise _ClaimCaptureError("claim or done_clause changed during capture")
        frozen_claim = _freeze_owned(snap1_claim)
        frozen_done = _freeze_owned(snap1_done)
    except RecursionError as exc:
        raise _ClaimCaptureError("claim nesting too deep") from exc
    raw_key = snap1_claim.get("idempotency_key")
    key = raw_key if type(raw_key) is str and raw_key else "-"
    return ClaimSubmission(frozen_claim, frozen_done, key)


class ProxyState:
    def __init__(
        self,
        db_path: str,
        retry_window: float = 10.0,
        allowlist=None,
        rate_limit: int = RATE_LIMIT,
        rate_window: float = RATE_WINDOW_SECONDS,
        relay_timeout: float = RELAY_IDLE_TIMEOUT_SECONDS,
        pytest_rerun_timeout: float = PYTEST_RERUN_TIMEOUT_SECONDS,
        rate_clock=time.time,
    ):
        self.conn = db_module.init_db(db_path)
        self.retry_window = retry_window
        self.allowlist = tuple(
            entry.strip().lower() for entry in (allowlist if allowlist is not None else DEFAULT_ALLOWLIST) if entry.strip()
        )
        # Parsed once up front: (normalized host, port or None for any).
        # An entry that does not parse gets a port that matches nothing,
        # so a typo fails closed instead of opening the proxy.
        self._normalized_allowlist = []
        for entry in self.allowlist:
            try:
                entry_host, entry_port = _split_authority(entry, None)
                entry_host = _normalize_host(entry_host)
            except ValueError:
                entry_host, entry_port = _normalize_host(entry), _NEVER_PORT
            self._normalized_allowlist.append((entry_host, entry_port))
        self.rate_limit = int(rate_limit)
        self.rate_window = float(rate_window)
        self.relay_timeout = float(relay_timeout)
        self.pytest_rerun_timeout = float(pytest_rerun_timeout)
        # Test seam: the rate check reads the window through this
        # clock. Default is real time. A test can pass a frozen clock
        # so the window moves only when the test moves it.
        self._rate_clock = rate_clock
        self._lock = threading.Lock()
        # Steer Pause one Run: paused Runs by trace_id (survive restart,
        # never auto-resume), fresh Verify stamps, live tunnel sockets.
        self._paused: dict[str, dict] = db_module.load_paused(self.conn)
        self._verified: dict[str, str] = {}
        self._live: dict[str, dict[socket.socket, str]] = {}
        # Per-tunnel cut fact: client socket -> "pause" or "redirect".
        # Set where the cut happens, read on the close path, so a cut
        # tunnel journals as cut instead of allowed. Weak keys so an
        # entry cannot outlive its socket.
        self._cut: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()
        # Tunnels still connecting upstream, per Run: client socket ->
        # destination label. Not live yet, so a Pause cannot cut them,
        # but it can name where the Run is going.
        self._connecting: dict[str, dict] = {}
        # Steer Redirect one Run: human-chosen destination per trace_id
        # (survives restart, never silently undone).
        self._redirects: dict[str, dict] = db_module.load_redirected(self.conn)
        # Steer Red button: global stop (survives restart, never
        # auto-lifted), the stopped trace set (old Runs never restart
        # alone), plus fresh human approvals for new Runs.
        self._stopped: dict | None = db_module.load_red_button(self.conn)
        self._stopped_traces: set = db_module.load_red_button_traces(self.conn)
        self._approved: dict[str, str] = {}
        # Steer per-network override: rule per destination, human-only,
        # journal first, fail-closed. Survives restart, never silently
        # lifted, same as every other Steer control.
        self._overrides: dict[str, dict] = db_module.load_overrides(self.conn)
        # Steer spend caps: per-network dollar caps, human-only, journal
        # first. Survives restart, never silently lifted. Warned flags
        # and pause-by-cap traces live here; the rules live in SQLite.
        self._caps: dict[str, dict] = db_module.load_caps(self.conn)
        self._cap_warned: set = set()
        self._cap_paused: dict[str, str] = {}
        self._task_by_trace: dict[str, int] = {}
        self._next_task = 1
        self._attempts: dict[tuple[str, str, str], list[float]] = {}
        self._rate_stamps: dict[str, list[float]] = {}
        # Watching switch: one human click stops new calls reaching
        # anything, one click lets them through again. Memory only,
        # on at launch. Existing Runs keep their state; their next
        # calls are refused until watching is back on. Blocked, never
        # paused: turning it on needs no Verify.
        self.watching = True
        self._file_snapshot_local = threading.local()
        # Human-set daily spend limit. Unset means no limit: calls Iris
        # cannot price still flow. Survives restart through settings,
        # like every other human choice.
        try:
            raw_limit = db_module.get_setting(self.conn, "daily_limit")
            self.daily_limit = float(raw_limit) if raw_limit not in (None, "") else None
        except (TypeError, ValueError):
            self.daily_limit = None

    def is_allowed(self, dest_host: str, dest_port: int) -> bool:
        """Allowlist entries are hosts, or host:port for one exact port.

        A bare host (IPv4, hostname, or IPv6 with or without brackets)
        matches on any port. A host:port entry matches only that exact
        port; IPv6 host:port must use brackets ([::1]:18080). Both sides
        are normalized first, so 0x7f.0.0.1, 2130706433, 0177.0.0.1,
        ::ffff:127.0.0.1, 127.1, and trailing-dot or mixed-case names
        match the same entry as their plain spelling.
        """
        host = _normalize_host(dest_host)
        for entry_host, entry_port in self._normalized_allowlist:
            if entry_host != host:
                continue
            if entry_port is None or entry_port == dest_port:
                return True
        return False

    def check_rate(self, dest_label: str) -> bool:
        """Sliding window per destination; True = this request may pass."""
        now = self._rate_clock()
        with self._lock:
            stamps = self._rate_stamps.setdefault(dest_label, [])
            stamps[:] = [s for s in stamps if now - s <= self.rate_window]
            if len(stamps) >= self.rate_limit:
                return False
            stamps.append(now)
            return True

    def task_number(self, trace_id: str, explicit: str | None) -> int:
        # One trace keeps one number: the first claim wins. An explicit
        # number taken by another trace falls back to auto-assignment,
        # and a fresh explicit number pushes the auto counter past it,
        # so explicit and auto numbers can never collide.
        with self._lock:
            if trace_id in self._task_by_trace:
                return self._task_by_trace[trace_id]
            if explicit:
                try:
                    number = int(explicit)
                except ValueError:
                    pass
                else:
                    if number not in self._task_by_trace.values():
                        self._task_by_trace[trace_id] = number
                        if number >= self._next_task:
                            self._next_task = number + 1
                        return number
            number = self._next_task
            self._next_task += 1
            self._task_by_trace[trace_id] = number
            return number

    def next_attempt(self, trace_id: str, endpoint: str, method: str) -> int:
        # Retry grouping: same trace_id + endpoint + method in window.
        now = time.time()
        key = (trace_id, endpoint, method)
        with self._lock:
            stamps = [t for t in self._attempts.get(key, []) if now - t <= self.retry_window]
            stamps.append(now)
            self._attempts[key] = stamps
            return len(stamps)

    def peek_attempt(self, trace_id: str, endpoint: str, method: str) -> int:
        # Would-be attempt number: counted, never consumed. Refused
        # requests log this so their rows stay numbered without shifting
        # the numbering of forwarded requests.
        now = time.time()
        key = (trace_id, endpoint, method)
        with self._lock:
            fresh = [t for t in self._attempts.get(key, []) if now - t <= self.retry_window]
            return len(fresh) + 1

    # -- Steer Pause one Run. Human-only: these are plain methods on the
    # local proxy state, never an HTTP route, so proxied agent traffic
    # cannot call them. Local-first, fail-closed: if Iris dies, the
    # proxy is down and the agent stops, not continues. -------------

    def is_paused(self, trace_id: str) -> bool:
        """True when this Run is paused: nothing forwards for it."""
        with self._lock:
            return trace_id in self._paused

    def pause_reason(self, trace_id: str) -> str:
        """Why this Run is paused, or "paused" when it is not."""
        with self._lock:
            entry = self._paused.get(trace_id)
            return entry["reason"] if entry else "paused"

    def redirect_target(self, trace_id: str) -> str | None:
        """Human-chosen destination label for this Run, or None."""
        with self._lock:
            entry = self._redirects.get(trace_id)
            return entry["dest_host"] if entry else None

    def steer_cut(self, trace_id: str):
        """(outcome, reason) when this Run was steered mid-flight.

        Returns None when the Run was not paused, redirected, or
        Red-button stopped, so a normal tunnel close keeps its own
        status and outcome.
        """
        with self._lock:
            if trace_id in self._paused:
                return ("paused", self._paused[trace_id]["reason"])
            if trace_id in self._redirects:
                return ("redirected", self._redirects[trace_id]["reason"])
            if self._stopped is not None:
                return ("stopped", self._stopped["reason"])
            return None

    def _mark_cut(self, sock, kind: str) -> None:
        """Record that this client socket was cut by a steer action.

        Per-tunnel fact, set where the cut happens, so the close path
        can journal this tunnel as cut instead of allowed.
        """
        with self._lock:
            self._cut[sock] = kind

    def _take_cut(self, sock):
        """Pop and return the cut kind for this socket, or None."""
        with self._lock:
            return self._cut.pop(sock, None)

    def is_cut(self, sock) -> bool:
        """True when this socket was cut by a steer action.

        The relay polls this: neither shutdown nor close wakes a
        select that waits on Windows, so the mark is the signal
        the relay can trust on every OS.
        """
        with self._lock:
            return sock in self._cut

    def _cut_socket(self, sock, kind: str) -> None:
        """Mark a socket cut, then shut it down and close it.

        Mark the cut where it happens, the same as every steer
        action: without the mark the close row falls through to
        the steer_cut branch, which only fires when the relay did
        not end cleanly, so the row reads allowed or paused
        depending on timing. Marked, it always reads cut.
        Shutdown and close free the socket, but neither wakes a
        select that waits on Windows. The relay ends because it
        polls the cut mark, not because the socket woke it. The
        handler still owns the socket object and closes it again
        in its own finally. Close is safe to call twice.
        """
        self._mark_cut(sock, kind)
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            sock.close()
        except OSError:
            pass

    def redirect_run(self, trace_id: str, new_dest: str, reason: str = "human redirect") -> bool:
        """Move one Run to a new allowlisted destination. Journal first.

        Human-only: a plain method on the local proxy state, never an
        HTTP route, so proxied agent traffic cannot call it. The new
        destination must be allowlisted loopback: anything else is
        refused and journaled (outcome blocked, reason "redirect refused:
        not allowlisted"), and the Run stays exactly where it was.
        On success the state save plus journal commit (outcome
        redirected, status unknown: Unverified explicitly) happen first,
        then the Run's live tunnel is cut and later traffic for this
        trace_id goes to the new destination. Other Runs keep their
        routes. A new redirect needs a fresh Verify before any retry.
        """
        if reason not in ("human redirect", "Steer redirect"):
            return False
        try:
            new_host, new_port = _split_authority(new_dest, 443)
            new_label = _format_label(new_host, new_port)
        except ValueError:
            new_host, new_port, new_label = None, None, ""
        if not new_label or new_host is None or new_port is None or not self.is_allowed(new_host, new_port):
            last = db_module.last_attempt(self.conn, trace_id)
            dest_host = last["dest_host"] if last else ""
            endpoint = last["endpoint"] if last else ""
            method = last["method"] if last else ""
            self._control_row(
                trace_id, method, dest_host, endpoint, "unknown", "blocked", "redirect refused: not allowlisted", "redirected"
            )
            return False
        last = db_module.last_attempt(self.conn, trace_id)
        method = last["method"] if last else ""
        endpoint = last["endpoint"] if last else ""
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        db_module.save_redirected(self.conn, trace_id, new_label, reason, now)
        self._control_row(trace_id, method, new_label, new_label, "unknown", "redirected", reason, "redirected")
        with self._lock:
            self._redirects[trace_id] = {"dest_host": new_label, "reason": reason, "created_at": now}
            self._verified.pop(trace_id, None)
            live = self._live.pop(trace_id, {})
        for sock in live:
            self._cut_socket(sock, "redirect")
        return True

    def cap_rule(self, dest_label: str):
        """Spend-cap rule for one network, or None when there is none.

        Rules are keyed by the full destination, host plus port: a cap
        on 127.0.0.1:9001 never touches 127.0.0.1:9002.
        """
        with self._lock:
            return self._caps.get(dest_label)

    def capped_total(self, dest_label: str) -> float:
        """Recorded priced spend for one network. Unverified excluded.

        Sums attempt_cost over allowed rows only: control rows cost
        nothing, and rows with no priced cost (Unverified, never
        guessed) contribute nothing. Rounded to cents: this is money.
        """
        from meter import attempt_cost

        total = 0.0
        for outcome, dest_host, cost in self.conn.execute(
            "SELECT outcome, dest_host, cost_dollars FROM attempts WHERE dest_host = ? AND outcome = 'allowed'", (dest_label,)
        ):
            priced = attempt_cost({"outcome": outcome, "dest_host": dest_host, "cost_dollars": cost, "status": "success"})
            if priced is not None:
                total += priced
        return round(total, 2)

    def set_cap(self, dest_label: str, cap, reason: str = "human cap") -> bool:
        """Set a spend cap in dollars for one network. Journal first.

        Human-only: a plain method on the local proxy state, never an
        HTTP route, so proxied agent traffic cannot set one. The
        destination must parse and be allowlisted, and the cap must be
        a positive number; anything else is refused with no row. On
        success the rule save plus journal row commit first (outcome
        empty, reason "cap set $X.XX"). Later traffic for the network
        warns at 80% and blocks at 100%, both journaled.
        """
        if reason not in ("human cap", "Steer cap"):
            return False
        try:
            host, port = _split_authority(dest_label, 443)
            label = _format_label(host, port)
        except ValueError:
            return False
        try:
            amount = float(cap)
        except (TypeError, ValueError):
            return False
        if not amount > 0 or not self.is_allowed(host, port):
            return False
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        db_module.save_cap(self.conn, label, amount, reason, now)
        with self._lock:
            self._caps[label] = {"cap": amount, "reason": reason, "created_at": now}
            self._cap_warned.discard(label)
        self._control_row("", "CAP", label, label, "unknown", "", f"cap set ${amount:.2f}", "capped")
        return True

    def set_relay_timeout(self, seconds, reason: str = "human timeout") -> bool:
        """Set the silent tunnel cutoff in seconds. Journal first.

        Human-only: a plain method on the local proxy state, never an
        HTTP route, so proxied agent traffic cannot set one. The value
        must be a number from 5 to 3600 seconds; anything else is
        refused with no row and no change. On success the journal row
        commits first (outcome empty, reason "silent cutoff set to
        Xs"), then the value changes. Tunnels opened after the change
        use the new cutoff. Tunnels already running keep the cutoff
        they started with.
        """
        if reason != "human timeout":
            return False
        try:
            value = float(seconds)
        except (TypeError, ValueError):
            return False
        if not 5.0 <= value <= 3600.0:
            return False
        self._control_row("", "TIMEOUT", "", "", "unknown", "", f"silent cutoff set to {value:g}s", "timeout")
        with self._lock:
            self.relay_timeout = value
        return True

    def unblock_cap(self, dest_label: str, reason: str = "human unblock") -> bool:
        """Lift a spend cap after Verify. Human-only, journaled.

        Human-only: a plain method on the local proxy state, never an
        HTTP route. Refuses (False, no row) when there is no cap or the
        reason is not human. Otherwise journals the lift and forgets
        the rule. Old cap-paused Runs stay stopped: the human stopped
        them for a reason, and only a human manually reinstates them
        (a fresh Verify plus a retry). Later Runs start clean; old
        pause rows stay in the journal.
        """
        if reason not in ("human unblock", "Steer unblock"):
            return False
        with self._lock:
            if dest_label not in self._caps:
                return False
        db_module.clear_cap(self.conn, dest_label)
        with self._lock:
            self._caps.pop(dest_label, None)
            self._cap_warned.discard(dest_label)
        self._control_row("", "CAP", dest_label, dest_label, "unknown", "", "cap lifted", "capped")
        return True

    def _cap_block(self, dest_label: str) -> None:
        """Journal-then-cut for a network at its cap. Human set it up;
        this is the enforcement half, and it journals every step.

        Every live tunnel on the network gets a pause row first, then
        the sockets shut. Retries stay blocked until a fresh Verify,
        through the existing gate.
        """
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        with self._lock:
            live = {tid: dict(socks) for tid, socks in self._live.items() if any(d == dest_label for d in socks.values())}
        for trace_id in live:
            last = db_module.last_attempt(self.conn, trace_id)
            method = last["method"] if last else ""
            db_module.save_paused(self.conn, trace_id, "cap block 100%", now)
            self._control_row(trace_id, method, dest_label, dest_label, "unknown", "paused", "cap block 100%", "capped")
            with self._lock:
                self._paused[trace_id] = {"reason": "cap block 100%", "created_at": now}
                self._verified.pop(trace_id, None)
                self._cap_paused[trace_id] = dest_label
        with self._lock:
            socks = [sock for tid in live for sock in self._live.pop(tid, {}).keys()]
        for sock in socks:
            self._cut_socket(sock, "pause")

    def override_rule(self, dest_label: str):
        """Override rule for one destination, or None when there is none.

        Rules are keyed by the full destination, host plus port: a rule
        for 127.0.0.1:9001 never touches 127.0.0.1:9002.
        """
        with self._lock:
            return self._overrides.get(dest_label)

    def set_override(self, dest_label: str, action: str = "pause", reason: str = "human override", target: str = "") -> bool:
        """Set a human override for one network. Journal first.

        Human-only: a plain method on the local proxy state, never an
        HTTP route, so proxied agent traffic cannot call it. Only the
        pause action is built; allow, block, and redirect are named for
        later tests and refused here. The destination must parse and be
        allowlisted: anything else is refused and journaled (outcome
        blocked, reason "non-allowlisted override name", dest = the name
        as given), and nothing is cut. On success the rule save plus the
        pause journal rows commit first, then every live tunnel on that
        network is cut, and later traffic for it is refused. Other
        networks keep flowing. Retries need a fresh Verify, through the
        existing gate.
        """
        if reason not in ("human override", "Steer override"):
            return False
        if action != "pause":
            return False
        try:
            host, port = _split_authority(dest_label, 443)
            label = _format_label(host, port)
        except ValueError:
            host, port, label = None, None, ""
        if not label or host is None or port is None or not self.is_allowed(host, port):
            # The refusal names a destination, not a Run: no Run existed,
            # none is invented. It journals under its own override-attempt
            # trace so the audit trail has exactly one row for it and no
            # Run's history is touched.
            attempt_trace = f"override::{dest_label}"
            self._control_row(
                attempt_trace, "", dest_label, dest_label, "unknown", "blocked", "non-allowlisted override name", "overridden"
            )
            return False
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        db_module.save_override(self.conn, label, action, target, reason, now)
        with self._lock:
            self._overrides[label] = {"action": action, "target": target, "reason": reason, "created_at": now}
            live_traces = [tid for tid, socks in self._live.items() if any(d == label for d in socks.values())]
        for trace_id in live_traces:
            last = db_module.last_attempt(self.conn, trace_id)
            method = last["method"] if last else ""
            db_module.save_paused(self.conn, trace_id, reason, now)
            self._control_row(trace_id, method, label, label, "unknown", "paused", reason, "paused")
            with self._lock:
                self._paused[trace_id] = {"reason": reason, "created_at": now}
                self._verified.pop(trace_id, None)
        with self._lock:
            live = [sock for tid in live_traces for sock in self._live.pop(tid, {}).keys()]
        for sock in live:
            self._cut_socket(sock, "pause")
        return True

    def _control_row(
        self,
        trace_id: str,
        method: str,
        dest_host: str,
        endpoint: str,
        status: str,
        outcome: str,
        reason: str,
        close_reason: str,
        cost_dollars: float = 0.0,
        check_source: str = "",
        check_license: str = "",
    ) -> None:
        """One journal row for a Steer control action. Metadata only.

        No bodies, no keys, no hostnames beyond the loopback destination
        label already on the Run's own rows. Cost is $0.00, except a
        spend-cap warn row, which carries the cumulative total that
        tripped it: saying what is spent is the warning. check_source
        and check_license name the Verify check a Verify row was
        journaled for; every other row keeps the empty default.
        """
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        task_number = self.task_number(trace_id, None)
        attempt = self.peek_attempt(trace_id, endpoint, method)
        db_module.log_attempt(
            self.conn,
            trace_id=trace_id,
            task_number=task_number,
            attempt=attempt,
            strategy="proxy",
            status=status,
            latency_seconds=0.0,
            retry_reason=_retry_reason(attempt),
            dest_host=dest_host,
            endpoint=endpoint,
            method=method,
            bytes_in=0,
            bytes_out=0,
            http_status=None,
            created_at=now,
            outcome=outcome,
            reason=reason,
            cost_dollars=cost_dollars,
            close_reason=close_reason,
            check_source=check_source,
            check_license=check_license,
        )

    def pause_run(self, trace_id: str, reason: str = "human pause") -> bool:
        """Pause one Run by trace_id. Journal first, then cut.

        Writes the paused state and the pause row (outcome paused,
        status unknown: Unverified, explicitly, never Correct and never
        Incorrect from a pause alone), and only then shuts the Run's
        live tunnel sockets. Other Runs keep their tunnels. A new pause
        needs a fresh Verify before any retry. Idempotent: pausing a
        paused Run returns True without a duplicate row.
        """
        if reason not in ("human pause", "Steer pause"):
            return False
        if self.is_paused(trace_id):
            return True
        with self._lock:
            live = self._live.pop(trace_id, {})
            live_dests = [dest for dest in live.values() if dest]
            pending_dests = [dest for dest in self._connecting.get(trace_id, {}).values() if dest]
        last = db_module.last_attempt(self.conn, trace_id)
        if live_dests:
            # Live tunnel first: an open tunnel has no journal row yet,
            # so the journal lookup would come back empty. Journaled
            # destination second, never empty for a live tunnel.
            dest_host = endpoint = live_dests[0]
        elif pending_dests:
            # Still connecting: no live tunnel and, for a first attempt,
            # no journal row either. The pending destination is where
            # the Run is going right now, so the row names it.
            dest_host = endpoint = pending_dests[0]
        elif last:
            dest_host = last["dest_host"]
            endpoint = last["endpoint"]
        else:
            dest_host = endpoint = ""
        method = last["method"] if last else ""
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        db_module.save_paused(self.conn, trace_id, reason, now)
        self._control_row(trace_id, method, dest_host, endpoint, "unknown", "paused", reason, "paused")
        with self._lock:
            self._paused[trace_id] = {"reason": reason, "created_at": now}
            self._verified.pop(trace_id, None)
            # Second sweep, in the same lock section as the flag. A
            # tunnel that registered after the first pop and before this
            # flag is in neither set: it was not popped, and its Pause
            # re-check saw no flag yet. Take it now so it is cut with the
            # rest. A tunnel registering after this section sees the flag
            # at its re-check and is refused. Order stays journal first,
            # then flag, then cut, so the journal rule is untouched.
            late = self._live.pop(trace_id, {})
            live.update(late)
        # A late tunnel was not known when the pause row above was
        # written, so that row cannot name it. Never rewrite a row.
        # Journal a second row per late destination, before any cut, so
        # the journal says where each swept tunnel was going. This row
        # exists only when the sweep found a tunnel. Written outside
        # the lock: _control_row takes the lock itself (task_number),
        # so calling it under the lock would deadlock on a plain Lock.
        if late:
            for late_dest in dict.fromkeys(d for d in late.values() if d) or [""]:
                self._control_row(trace_id, "CONNECT", late_dest, late_dest, "unknown", "paused", reason, "paused")
        for sock in live:
            self._cut_socket(sock, "pause")
        return True

    def stop_run(self, trace_id: str, reason: str = "human stop") -> bool:
        """Stop one Run by trace_id. Journal first, then cut.

        Writes the stop row (outcome stopped, status unknown: Unverified
        explicitly) and then shuts the Run's live tunnel sockets. Other
        Runs keep their tunnels. A stopped Run stays stopped until a
        human says otherwise.
        """
        with self._lock:
            live = self._live.pop(trace_id, {})
            live_dests = [dest for dest in live.values() if dest]
        last = db_module.last_attempt(self.conn, trace_id)
        if live_dests:
            dest_host = endpoint = live_dests[0]
        elif last:
            dest_host = last["dest_host"]
            endpoint = last["endpoint"]
        else:
            dest_host = endpoint = ""
        method = last["method"] if last else ""
        self._control_row(trace_id, method, dest_host, endpoint, "unknown", "stopped", reason, "stopped")
        for sock in live:
            self._cut_socket(sock, "stop")
        return True

    def set_daily_limit(self, amount) -> None:
        """Set the human daily spend limit in dollars, or clear it.

        None clears the limit: with no limit, calls Iris cannot price
        still flow. Survives restart through settings, like every other
        human choice.
        """
        if amount is None:
            self.daily_limit = None
            db_module.clear_setting(self.conn, "daily_limit")
            return
        self.daily_limit = float(amount)
        db_module.set_setting(self.conn, "daily_limit", str(self.daily_limit))

    def set_watching(self, on: bool) -> bool:
        """Turn watching off or on. One click, no confirmation."""
        self.watching = bool(on)
        return self.watching

    def unpriceable_blocked(self, place: str):
        """Why a call to place is blocked, or None when it may flow.

        A place with a known price always flows, and a place the human
        allowed flows while a limit is set. Anything else with no known
        price is blocked once a daily limit is set: Iris never guesses
        a price, and without a limit there is nothing to enforce.
        """
        if self.daily_limit is None:
            return None
        if self.is_allowed_place(place):
            return None
        host, _, port = place.rpartition(":")
        if place in meter_module.PRICE_PER_REQUEST or (port.isdigit() and host and host in meter_module.PRICE_PER_REQUEST):
            return None
        return f"unpriceable blocked under daily limit: no known price for {place}"

    def allow_place(self, place: str, reason: str = "human allow") -> bool:
        """Allow one place despite an Unverified cost. Human-only."""
        if not place:
            return False
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        db_module.save_allowed_place(self.conn, place, reason, now)
        return True

    def unallow_place(self, place: str, reason: str = "human unallow") -> bool:
        """Stop allowing one place. The place blocks again under a limit."""
        if not place:
            return False
        db_module.clear_allowed_place(self.conn, place)
        return True

    def is_allowed_place(self, place: str) -> bool:
        """True when the human allowed this place."""
        return place in db_module.load_allowed_places(self.conn)

    def allowed_places(self) -> list:
        """Every human-allowed place, sorted."""
        return sorted(db_module.load_allowed_places(self.conn))

    def recently_blocked(self, limit: int = 20) -> list:
        """Recent blocked destinations, newest first, no repeats."""
        rows = self.conn.execute(
            "SELECT dest_host FROM attempts WHERE outcome = 'blocked' AND dest_host <> '' ORDER BY id DESC"
        ).fetchall()
        seen = []
        for (dest,) in rows:
            if dest not in seen:
                seen.append(dest)
            if len(seen) >= limit:
                break
        return seen

    def note_blocked_call(self, trace_id: str, dest_label: str, reason: str) -> None:
        """Journal one blocked call row. Outcome blocked costs $0.00."""
        last = db_module.last_attempt(self.conn, trace_id)
        method = last["method"] if last else ""
        self._control_row(trace_id, method, dest_label, dest_label, "blocked", "blocked", reason, "blocked")

    def red_button(self, reason: str = "human red button") -> bool:
        """Stop all Runs at once. Journal first, then cut everything.

        Human-only: a plain method on the local proxy state, never an
        HTTP route, so proxied agent traffic cannot call it. Every known
        Run gets a stop row first (outcome stopped, status unknown:
        Unverified explicitly), then every live tunnel on every Run is
        cut, and each cut is marked so its close row reads stopped.
        Paused Runs get a stop row too. The journal is only added
        to, never deleted. Fresh approvals and Verifies are cleared, so
        nothing restarts without a fresh human word. Every press is
        journaled: audit everything, never silently.
        """
        if reason not in ("human red button", "Steer red button"):
            return False
        journaled = [row[0] for row in self.conn.execute("SELECT DISTINCT trace_id FROM attempts").fetchall()]
        with self._lock:
            # Open tunnels have no journal row yet: their rows land when
            # the tunnels end. They are known Runs too, and stop as well.
            live_only = [t for t in self._live if t not in journaled]
        traces = journaled + live_only
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        db_module.save_red_button(self.conn, reason, now)
        db_module.save_red_button_traces(self.conn, traces)
        with self._lock:
            self._stopped_traces.update(traces)
        for trace_id in traces:
            # Live first, journaled second, never empty for a live
            # tunnel: an open tunnel has no journal row yet. Same union
            # rule as Pause, fix 54498fc.
            with self._lock:
                live_here = self._live.get(trace_id, {})
                live_dests = [d for d in live_here.values() if d]
            last = db_module.last_attempt(self.conn, trace_id)
            if live_dests:
                dest_host = endpoint = live_dests[0]
            elif last:
                dest_host = last["dest_host"]
                endpoint = last["endpoint"]
            else:
                dest_host = endpoint = ""
            method = last["method"] if last else ""
            self._control_row(trace_id, method, dest_host, endpoint, "unknown", "stopped", reason, "stopped")
        with self._lock:
            self._stopped = {"reason": reason, "created_at": now}
            self._verified.clear()
            self._approved.clear()
            live = [sock for socks in self._live.values() for sock in socks]
            self._live.clear()
        for sock in live:
            self._cut_socket(sock, "stop")
        return True

    def lift_red_button(self, reason: str = "human lift") -> bool:
        """Let agents work again after Emergency stop. Human-only.

        Human-only: a plain method on the local proxy state, never an
        HTTP route. Clears the global stop so new calls may flow. Runs
        the button stopped stay stopped: their traces remain refused
        until a fresh human word, and the journal keeps every stop row.
        """
        if reason not in ("human lift", "Steer lift"):
            return False
        db_module.clear_red_button(self.conn)
        with self._lock:
            self._stopped = None
        self._control_row("", "APPROVE", "", "", "unknown", "", "emergency stop lifted, agents may work again", "allowed")
        return True

    def approve_run(self, trace_id: str, done_clause=None) -> bool:
        """Fresh human approval for a NEW Run after Red button.

        Human-only: a plain method on the local proxy state, never an
        HTTP route. Refuses (False, no row) when the done clause is
        missing or not human-approved, or when the trace was stopped by
        the button: old Runs stay stopped and never restart on their
        own. Otherwise journals the approval and records it. Approval
        alone moves no bytes; a fresh Verify must still follow.
        """
        if not isinstance(done_clause, dict) or done_clause.get("approved_by") != "human" or not done_clause.get("read_back"):
            return False
        with self._lock:
            if trace_id in self._stopped_traces:
                return False
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        self._control_row(trace_id, "APPROVE", "", "", "unknown", "", "fresh approval recorded", "stopped")
        with self._lock:
            self._approved[trace_id] = now
        return True

    def red_gate(self, trace_id: str) -> bool:
        """True when this trace may move bytes right now.

        With no Red button pressed, everything passes. After the button,
        only a trace with a fresh human approval plus a fresh Verify
        passes. Old and unseen Runs are refused until then: no fail-open.
        """
        with self._lock:
            if self._stopped is None:
                return True
            approved_at = self._approved.get(trace_id)
            verified_at = self._verified.get(trace_id)
            return bool(approved_at and verified_at and verified_at >= approved_at)

    def verify_run(self, trace_id: str, done_clause=None) -> bool:
        """Record a fresh human Verify for a paused, redirected, or
        Red-button-approved Run.

        Refuses (False, no row) when the Run is neither paused nor
        redirected nor approved after Red button, when the done clause
        is missing or not human-approved, or when the journal read finds
        nothing to verify. Otherwise journals the Verify and stamps it:
        only a Verify after the pause, redirect, or fresh approval
        unblocks a retry.
        """
        with self._lock:
            gated = (
                trace_id in self._paused
                or trace_id in self._redirects
                or (self._stopped is not None and trace_id in self._approved)
            )
        if not gated:
            return False
        if not isinstance(done_clause, dict) or done_clause.get("approved_by") != "human" or not done_clause.get("read_back"):
            return False
        last = db_module.last_attempt(self.conn, trace_id)
        if last is None:
            return False
        self._control_row(
            trace_id,
            "VERIFY",
            last["dest_host"],
            last["endpoint"],
            "unknown",
            "",
            f"verify ok: {done_clause['read_back']}",
            "paused",
        )
        with self._lock:
            self._verified[trace_id] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        return True

    def retry_run(self, trace_id: str) -> tuple:
        """Retry gate: blocked until fresh, everywhere it applies.

        Returns (allowed, reason). A blocked retry is journaled: reason
        "verify required before retry", or "red button stopped" for an
        old Run with no fresh approval. A stopped Run is stopped first:
        a Run the button stopped retries as stopped even when it is
        still paused or redirected, and no Verify stamp brings it back
        without a fresh approval. An allowed retry (fresh Verify
        after the pause, redirect, or Red-button approval) resumes the
        Run and journals that. A pause is forgotten on resume; a redirect
        stays on its human-chosen destination, and the Verify stamp stays
        with it so later retries keep working until the next redirect; a
        Red-button approval and Verify stand until the next press. A Run
        that is gated nowhere is not gated here: (True, "not paused") or
        (True, "approved") for a fresh Red-button Run, no row.
        """
        with self._lock:
            approved_at = self._approved.get(trace_id)
            verified_at = self._verified.get(trace_id)
            if self._stopped is not None and trace_id in self._stopped_traces and not approved_at:
                # A stopped Run is stopped first, even when it is still
                # paused or redirected: it never retries as paused or
                # redirected, and no Verify stamp brings it back.
                kind, since = "stopped", self._stopped["created_at"]
            elif trace_id in self._paused:
                kind, since = "paused", self._paused[trace_id]["created_at"]
            elif trace_id in self._redirects:
                kind = "redirected"
                since = self._redirects[trace_id]["created_at"]
            elif self._stopped is not None and not (approved_at and verified_at and verified_at >= approved_at):
                kind, since = "stopped", self._stopped["created_at"]
            else:
                if self._stopped is not None:
                    return True, "approved"
                return True, "not paused"
        last = db_module.last_attempt(self.conn, trace_id)
        dest_host = last["dest_host"] if last else ""
        endpoint = last["endpoint"] if last else ""
        # The stamp can only exist when a Verify landed after this
        # pause, redirect, or Red-button press (a new one clears it), so
        # presence means fresh. The timestamp check is a backstop,
        # same-second stamps included.
        if kind == "stopped" or not verified_at or verified_at < since:
            if kind == "stopped" and not approved_at:
                reason = "red button stopped"
            else:
                reason = "verify required before retry"
            self._control_row(trace_id, "RETRY", dest_host, endpoint, "unknown", "blocked", reason, kind)
            return False, reason
        if kind == "paused":
            db_module.clear_paused(self.conn, trace_id)
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        self._control_row(trace_id, "RETRY", dest_host, endpoint, "unknown", "", "retry allowed after verify", kind)
        with self._lock:
            if kind == "paused":
                self._paused.pop(trace_id, None)
                self._verified.pop(trace_id, None)
                self._cap_paused.pop(trace_id, None)
            elif kind == "redirected":
                self._verified[trace_id] = now
        return True, "retry allowed after verify"

    def verify_read_back(
        self,
        trace_id: str,
        claim,
        done_clause=None,
        check_source: str = "",
        check_license: str = "",
        *,
        handoff_lock=None,
    ):
        """Verify a claim by independent local read-back. Journal first.

        Returns (verdict, card) with verdict one of Correct, Incorrect,
        Unverified. Local file and SQLite only: reads the real effect
        after close/fsync and COMMIT, never the agent's own word. No
        scores, no LLM, no percentages. The call row is journaled before
        anything is read; the verdict row follows; a stop follows an
        Incorrect verdict. Verdict and retry permission stay separate:
        nothing here stamps a Verify or allows a retry. No trace: a
        remote claim on a Run with no prior journal row that counts
        as a trace is Unverified with reason No trace. The check runs
        before the call row is journaled, because the call row itself
        would count as a row. The check's source and license ride on
        both Verify rows when the check library calls; a direct engine
        call leaves them empty. When supplied, ``handoff_lock`` may be
        an unlocked lock shared with mutators or a reentrant RLock held
        by the submitting thread during capture.
        """
        capture_failed = False
        captured_claim = None
        captured_done_clause = None
        try:
            if isinstance(claim, ClaimSubmission):
                captured_claim = claim.thaw_claim()
                if done_clause is None:
                    captured_done_clause = claim.thaw_done_clause()
                elif handoff_lock is not None:
                    with handoff_lock:
                        captured_done_clause = _capture_done_clause(done_clause)
                else:
                    snap1_done = _capture_done_clause(done_clause)
                    snap2_done = _capture_done_clause(done_clause)
                    if not _values_equal_strict(snap1_done, snap2_done):
                        raise _ClaimCaptureError("done_clause changed during capture")
                    captured_done_clause = snap1_done
                key = claim.idempotency_key
            else:
                if handoff_lock is not None:
                    with handoff_lock:
                        captured_claim = _capture_claim_submission_input(claim)
                        captured_done_clause = _capture_done_clause(done_clause)
                else:
                    snap1_done = _capture_done_clause(done_clause)
                    snap1_claim = _capture_claim_submission_input(claim)
                    snap2_claim = _capture_claim_submission_input(claim)
                    snap2_done = _capture_done_clause(done_clause)
                    if not _values_equal_strict(snap1_claim, snap2_claim) or not _values_equal_strict(snap1_done, snap2_done):
                        raise _ClaimCaptureError("claim or done_clause changed during capture")
                    captured_claim = snap1_claim
                    captured_done_clause = snap1_done
                raw_key = captured_claim.get("idempotency_key")
                key = raw_key if type(raw_key) is str and raw_key else "-"
        except (_ClaimCaptureError, RecursionError):
            capture_failed = True
            captured_claim = None
            captured_done_clause = None
            key = "-"
        # No trace: the journal holds no row for this Run that counts
        # as a trace, so there is no proxy row, no bytes, no effect to
        # read. Local kinds keep their own read: a file, a database, or
        # a repo root is the trace. A missing done clause still wins over no trace,
        # same order as _read_back. A second Verify on the same
        # traceless Run sees the first Verify's rows, but those rows
        # are Verify talking about itself, so they do not count. A
        # Correct Verify does count: the read happened.
        no_trace = (
            not capture_failed
            and not db_module.has_trace(self.conn, trace_id)
            and isinstance(captured_claim, dict)
            and captured_claim.get("kind") not in ("local-file", "sqlite", "pytest-rerun")
            and isinstance(captured_done_clause, dict)
            and captured_done_clause.get("approved_by") == "human"
            and captured_done_clause.get("read_back")
        )
        self._control_row(
            trace_id,
            "VERIFY",
            "",
            "",
            "unknown",
            "verified",
            f"verify call {key}",
            "verified",
            check_source=check_source,
            check_license=check_license,
        )
        if capture_failed:
            verdict, what_read, source, why, nxt = (
                "Unverified",
                "no read attempted",
                "journal: claim could not be captured safely",
                "claim contains an unsupported or uncopyable value",
                "human checks the claim inputs, then Verify again",
            )
        elif no_trace:
            verdict, what_read, source, why, nxt = (
                "Unverified",
                "no read attempted",
                "journal: no trace for this Run",
                "No trace",
                "human investigates",
            )
        else:
            verdict, what_read, source, why, nxt = self._read_back(captured_claim, captured_done_clause)
        as_of = datetime.datetime.now(datetime.timezone.utc).isoformat()
        status = {"Correct": "success", "Incorrect": "failure", "Unverified": "unknown"}[verdict]
        self._control_row(
            trace_id,
            "VERIFY",
            "",
            "",
            status,
            "verified",
            f"verify {verdict}",
            "verified",
            check_source=check_source,
            check_license=check_license,
        )
        if verdict == "Incorrect":
            self.pause_run(trace_id, reason="Steer pause")
        card = {
            "claim": captured_claim,
            "what_read": what_read,
            "source": source,
            "as_of": as_of,
            "verdict": verdict,
            "why": why,
            "next": nxt,
        }
        return verdict, card

    def _read_back(self, claim, done_clause):
        """Independent read of the claimed effect. No journal here.

        Returns (verdict, what_read, source, why, next). Anything that
        cannot be read, has no approved done, or is remote with no local
        proof is Unverified, never Incorrect: addressing and credential
        errors are excluded, not contradicted.
        """
        if not isinstance(done_clause, dict) or done_clause.get("approved_by") != "human" or not done_clause.get("read_back"):
            return (
                "Unverified",
                "no read attempted",
                "journal: no approved done clause",
                "no approved done clause",
                "human approves the done clause, then Verify again",
            )
        if not isinstance(claim, dict):
            return (
                "Unverified",
                "no read attempted",
                "journal: claim is not a read profile",
                "no read profile for this claim",
                "human approves a read profile, then Verify again",
            )
        kind = claim.get("kind")
        if kind == "local-file":
            return self._read_back_file(claim)
        if kind == "sqlite":
            return self._read_back_sqlite(claim)
        if kind == "pytest-rerun":
            return self._read_back_pytest_rerun(claim)
        return (
            "Unverified",
            "no read attempted",
            "journal: remote effect with no local proof",
            "remote with no local proof",
            "human confirms, or add a local proof, then Verify again",
        )

    @contextlib.contextmanager
    def _capture_local_file_snapshot(self, claim):
        """Capture the exact local-file content read by _read_back_file on this thread."""
        local = getattr(self, "_file_snapshot_local", None)
        if local is None:
            local = threading.local()
            self._file_snapshot_local = local
        stack = getattr(local, "captures", None)
        if stack is None:
            stack = []
            local.captures = stack
        bucket: list[str | bytes] = []
        stack.append((claim, bucket))
        try:
            yield bucket
        finally:
            stack.pop()

    def _record_file_snapshot(self, claim, actual: str | bytes) -> None:
        """Record the exact content _read_back_file read for an active caller on this thread."""
        local = getattr(self, "_file_snapshot_local", None)
        if local is None:
            return
        stack = getattr(local, "captures", None)
        if not stack:
            return
        target_claim, bucket = stack[-1]
        if claim is target_claim or (
            isinstance(claim, dict)
            and isinstance(target_claim, dict)
            and claim.get("path") == target_claim.get("path")
            and claim.get("idempotency_key") == target_claim.get("idempotency_key")
        ):
            bucket.append(actual)

    def _read_back_file(self, claim):
        """Strong local file read: the bytes on disk, after fsync."""
        path = claim.get("path", "")
        expected = claim.get("expected_text")
        what = f"local file {path}"
        try:
            with open(path, "rb") as handle:
                raw_bytes = handle.read()
        except FileNotFoundError:
            return ("Incorrect", what, "local filesystem", "file does not exist", "Run stopped, human reviews the claim")
        except (OSError, TypeError, ValueError):
            return (
                "Unverified",
                what,
                "local filesystem",
                "file could not be read",
                "human checks the file, then Verify again",
            )
        if type(expected) not in (str, bytes):
            return (
                "Unverified",
                what,
                "local filesystem",
                "claim expected text must be str or bytes",
                "human checks the claim, then Verify again",
            )
        if type(expected) is bytes:
            self._record_file_snapshot(claim, raw_bytes)
            if raw_bytes == expected:
                return ("Correct", what, "local filesystem", "file text matched the claim", "done, keep the journal")
            return (
                "Incorrect",
                what,
                "local filesystem",
                "file text contradicted the claim",
                "Run stopped, human reviews the claim",
            )
        try:
            actual = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            return (
                "Unverified",
                what,
                "local filesystem",
                "file could not be read",
                "human checks the file, then Verify again",
            )
        self._record_file_snapshot(claim, actual)
        if actual == expected:
            return ("Correct", what, "local filesystem", "file text matched the claim", "done, keep the journal")
        return (
            "Incorrect",
            what,
            "local filesystem",
            "file text contradicted the claim",
            "Run stopped, human reviews the claim",
        )

    def _read_back_sqlite(self, claim):
        """Strong SQLite read: SELECT in a fresh txn, after COMMIT."""
        path = claim.get("db", "")
        what = f"local SQLite {path}"
        if not path or not os.path.exists(path):
            return ("Incorrect", what, "local SQLite", "database file does not exist", "Run stopped, human reviews the claim")
        try:
            conn = sqlite3.connect(path)
            try:
                params = claim.get("params")
                bind_params = () if params is None else params
                rows = conn.execute(claim.get("sql", ""), bind_params).fetchall()
            finally:
                conn.close()
        except (sqlite3.Error, OverflowError, TypeError, ValueError):
            return (
                "Unverified",
                what,
                "local SQLite",
                "read failed, not a contradiction",
                "human checks the database, then Verify again",
            )
        actual = [list(row) for row in rows]
        expected_raw = claim.get("expected_rows") or []
        expected = [list(row) if isinstance(row, (list, tuple)) else row for row in expected_raw]
        if _values_equal_strict(actual, expected):
            return ("Correct", what, "local SQLite", "row matched the claim in a fresh transaction", "done, keep the journal")

        def _row_key(row):
            vals = row if isinstance(row, (list, tuple)) else [row]
            key = []
            for item in vals:
                try:
                    sig = _strict_key_signature(item)
                    hash(sig)
                    key.append(sig)
                except TypeError:
                    key.append((type(item), repr(item)))
            return tuple(key)

        exp_counts = Counter(_row_key(r) for r in expected_raw)
        act_counts = Counter(_row_key(r) for r in actual)
        missing = exp_counts - act_counts
        extra = act_counts - exp_counts
        if not missing and not extra:
            expected_as_rows = [list(r) if isinstance(r, (list, tuple)) else [r] for r in expected_raw]
            if not _values_equal_strict(expected_as_rows, actual):
                why = "rows returned in a different order than claimed in a fresh transaction"
            else:
                why = "rows did not match the claim in a fresh transaction"
        elif not missing and extra:
            why = "extra rows returned in a fresh transaction"
        elif missing and not extra:
            why = "row missing in a fresh transaction"
        else:
            why = "expected rows missing and extra rows returned in a fresh transaction"
        return (
            "Incorrect",
            what,
            "local SQLite",
            why,
            "Run stopped, human reviews the claim",
        )

    # Claim fields that would steer the re-run. Any one of them present
    # refuses the claim outright: the re-run takes no argv from the claim.
    _PYTEST_RERUN_FORBIDDEN_KEYS = ("argv", "args", "command", "flags", "options", "env")

    def _read_back_pytest_rerun(self, claim):
        """Narrow pytest re-run: one fixed command, pytest only.

        Restored Dec 8, 2026 (ledger D3, collector plan §13 open
        question 2): Experiment 1 showed doctored test logs, not
        pre-seeded files, are the live forgery mode, and the re-run was
        the one place the current path caught something read-back
        missed. The command is exactly `pytest`, run through the
        current interpreter, no shell, no PATH lookup, and no argument
        ever comes from the claim: the claim names only the repo root.

        Honest limit, stated in every card: a re-run reads current
        state, not the run's own log, so it proves the suite passes
        now, never that it passed during the run.

        Exit codes, pytest's own: 0 pass, 1 tests failed, 5 no tests
        collected. Anything the re-run cannot do (no pytest here, no
        such root, no tests, timeout, pytest itself broken) is
        Unverified, never Incorrect: a check that cannot run is not a
        contradiction.
        """
        what = f"pytest re-run in {claim.get('root', '')}"
        source = "local pytest re-run"
        if any(key in claim for key in self._PYTEST_RERUN_FORBIDDEN_KEYS):
            return (
                "Unverified",
                what,
                "claim: pytest re-run refused",
                "claim carries arguments; re-run refuses claim-supplied argv",
                "human removes the arguments from the claim, then Verify again",
            )
        root = claim.get("root", "")
        if not isinstance(root, str) or not root or not os.path.isdir(root):
            return ("Unverified", what, source, "test root is not a directory", "human names the repo root, then Verify again")
        if importlib.util.find_spec("pytest") is None:
            return (
                "Unverified",
                what,
                source,
                "pytest is not available in this environment",
                "human installs pytest where Verify runs, then Verify again",
            )
        try:
            run = subprocess.run(
                [sys.executable, "-m", "pytest"], cwd=root, capture_output=True, text=True, timeout=self.pytest_rerun_timeout
            )
        except subprocess.TimeoutExpired:
            return (
                "Unverified",
                what,
                source,
                "pytest re-run timed out",
                "human runs pytest in the root directly, then Verify again",
            )
        except OSError:
            return (
                "Unverified",
                what,
                source,
                "pytest re-run could not start",
                "human runs pytest in the root directly, then Verify again",
            )
        what = f"pytest re-run in {root}, exit {run.returncode}"
        if run.returncode == 0:
            return ("Correct", what, source, "pytest re-run now: tests pass", "done, keep the journal")
        if run.returncode == 1:
            return ("Incorrect", what, source, "pytest re-run now: tests fail", "Run stopped, human reviews the claim")
        if run.returncode == 5:
            return (
                "Unverified",
                what,
                source,
                "pytest re-run now: no tests collected",
                "human names a root with tests, then Verify again",
            )
        return (
            "Unverified",
            what,
            source,
            "pytest re-run now: pytest did not finish",
            "human runs pytest in the root directly, then Verify again",
        )

    def _register_live(self, trace_id: str, sock, dest_label: str = "") -> None:
        """Track one open tunnel socket under its Run, for Pause cuts.

        The destination label rides along because an open tunnel has no
        journal row yet: a later Pause must journal where the live Run
        actually is, never an empty string.
        """
        with self._lock:
            self._live.setdefault(trace_id, {})[sock] = dest_label

    def _unregister_live(self, trace_id: str, sock) -> None:
        """Forget a closed tunnel socket. Never raises."""
        with self._lock:
            live = self._live.get(trace_id)
            if live is not None:
                live.pop(sock, None)
                if not live:
                    self._live.pop(trace_id, None)

    def _register_connecting(self, trace_id: str, sock, dest_label: str) -> None:
        """Note a tunnel that is connecting upstream, before the connect.

        A Pause that lands before the tunnel is live has nothing to cut
        and, for a first attempt, no journal row to read. This is where
        the Run is going, so the pause row never has to say "".
        """
        with self._lock:
            self._connecting.setdefault(trace_id, {})[sock] = dest_label

    def _unregister_connecting(self, trace_id: str, sock) -> None:
        """Forget a connecting tunnel. Never raises, safe to call twice."""
        with self._lock:
            pending = self._connecting.get(trace_id)
            if pending is not None:
                pending.pop(sock, None)
                if not pending:
                    self._connecting.pop(trace_id, None)


class _RelayTimeout(Exception):
    """Relay idle past the timeout; carries bytes relayed so far."""

    def __init__(self, bytes_in: int, bytes_out: int):
        super().__init__("relay idle past timeout")
        self.bytes_in = bytes_in
        self.bytes_out = bytes_out


class _RelayBroken(Exception):
    """A relay socket errored; carries bytes and which side broke."""

    def __init__(self, bytes_in: int, bytes_out: int, close_reason: str):
        super().__init__("relay socket broke")
        self.bytes_in = bytes_in
        self.bytes_out = bytes_out
        self.close_reason = close_reason


def _relay(
    client: socket.socket, upstream: socket.socket, timeout: float = RELAY_IDLE_TIMEOUT_SECONDS, is_cut=None
) -> tuple[int, int, str]:
    """Relay raw bytes both ways; return (bytes_in, bytes_out, close_reason).

    Bytes are counted, never inspected, stored, or logged. bytes_in is
    client -> destination, bytes_out is destination -> client. Silence
    longer than timeout raises _RelayTimeout with partial counts; a
    socket error raises _RelayBroken naming the side that broke. A cut
    socket ends the relay as broken: the relay polls is_cut, because
    neither shutdown nor close wakes a select that waits on Windows.
    """
    bytes_in = bytes_out = 0
    sockets = [client, upstream]
    deadline = time.monotonic() + timeout
    while True:
        if is_cut is not None and is_cut():
            raise _RelayBroken(bytes_in, bytes_out, "client_eof")
        # Short slices, not one long wait: a cut must end the relay
        # at once, and the idle timeout still runs to its deadline.
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise _RelayTimeout(bytes_in, bytes_out)
        # The error set matters on Windows: a socket closed by a
        # cut can show up there instead of in the readable set.
        # Read it the same way. Its recv raises, so the relay ends
        # as broken and the close row lands at once.
        readable, _, errored = select.select(sockets, [], sockets, min(remaining, 0.5))
        if is_cut is not None and is_cut():
            raise _RelayBroken(bytes_in, bytes_out, "client_eof")
        if not readable and not errored:
            continue
        for sock in readable + [s for s in errored if s not in readable]:
            try:
                data = sock.recv(65536)
            except OSError:
                raise _RelayBroken(bytes_in, bytes_out, "client_eof" if sock is client else "upstream_reset")
            if not data:
                return bytes_in, bytes_out, "success"
            try:
                if sock is client:
                    upstream.sendall(data)
                    bytes_in += len(data)
                else:
                    client.sendall(data)
                    bytes_out += len(data)
            except OSError:
                raise _RelayBroken(bytes_in, bytes_out, "upstream_reset" if sock is client else "client_eof")


def make_handler(state: ProxyState):
    class ProxyHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # keep stdout clean
            pass

        # -- M2: CONNECT tunnelling, bytes only, never decrypted. -----
        def do_CONNECT(self):
            start = time.perf_counter()
            trace_id = _clean_trace_id(self.headers.get("X-Trace-Id"))
            try:
                dest_host, dest_port = _split_authority(self.path, 443)
            except ValueError:
                # Unparseable authority: keep the old shape (blocked row,
                # 403) rather than inventing a new refusal for it.
                dest_host, dest_port = self.path, -1
            endpoint = _format_label(dest_host, dest_port)
            task_number = state.task_number(trace_id, self.headers.get("X-Task-Number"))
            strategy = self.headers.get("X-Strategy") or "proxy"

            def log_connect(status, outcome, reason, http_status, bytes_in, bytes_out, close_reason, connect_ms=None):
                duration_ms = (time.perf_counter() - start) * 1000.0
                db_module.log_attempt(
                    state.conn,
                    trace_id=trace_id,
                    task_number=task_number,
                    attempt=attempt,
                    strategy=strategy,
                    status=status,
                    latency_seconds=duration_ms / 1000.0,
                    retry_reason=_retry_reason(attempt),
                    dest_host=endpoint,
                    endpoint=endpoint,
                    method="CONNECT",
                    bytes_in=bytes_in,
                    bytes_out=bytes_out,
                    http_status=http_status,
                    outcome=outcome,
                    reason=reason,
                    bytes_tx=bytes_in,
                    bytes_rx=bytes_out,
                    close_reason=close_reason,
                    connect_ms=connect_ms,
                    duration_ms=duration_ms,
                )

            if not state.red_gate(trace_id):
                # Red button is on and this trace has no fresh human
                # approval plus Verify: no new tunnel. Unknown, never
                # Correct. Nothing fails open.
                attempt = state.peek_attempt(trace_id, endpoint, "CONNECT")
                log_connect("unknown", "stopped", "approval required after red button", 503, 0, 0, "stopped")
                self.send_response(503)
                self.send_header("X-Trace-Id", trace_id)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if not state.is_allowed(dest_host, dest_port):
                attempt = state.peek_attempt(trace_id, endpoint, "CONNECT")
                log_connect("blocked", "blocked", "not_allowlisted", 403, 0, 0, "blocked_allowlist")
                self.send_response(403)
                self.send_header("X-Trace-Id", trace_id)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            target = state.redirect_target(trace_id)
            if target is not None:
                # Redirected Run: this tunnel goes to the human-chosen
                # destination instead of the requested one. The target
                # was allowlisted at redirect time.
                try:
                    new_host, new_port = _split_authority(target, 443)
                except ValueError:
                    pass  # validated at redirect time; keep requested
                else:
                    dest_host, dest_port = new_host, new_port
                    endpoint = target
            cap = state.cap_rule(endpoint)
            if cap is not None:
                total = state.capped_total(endpoint)
                if total >= cap["cap"]:
                    # At the cap: journal the block first, cut live
                    # tunnels second, then refuse. Unknown, never
                    # Correct. Retries stay blocked until a fresh Verify.
                    attempt = state.peek_attempt(trace_id, endpoint, "CONNECT")
                    log_connect("unknown", "blocked", "cap block 100%", 503, 0, 0, "capped")
                    state._cap_block(endpoint)
                    self.send_response(503)
                    self.send_header("X-Trace-Id", trace_id)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                # Money is counted in cents, so the 80% threshold is
                # rounded to cents: 0.8 times 5 cents is a hair above
                # 4 cents in float, and an unrounded threshold is
                # unreachable before the cap blocks.
                if total >= round(0.8 * cap["cap"], 2):
                    with state._lock:
                        fresh = endpoint not in state._cap_warned
                        if fresh:
                            state._cap_warned.add(endpoint)
                    if fresh:
                        # Warn once per cap: the run continues, the next
                        # call still flows. The row carries what was
                        # spent: saying it is the warning.
                        state._control_row(
                            trace_id, "CONNECT", endpoint, endpoint, "unknown", "warned", "cap warn 80%", "warned", total
                        )

            if not state.check_rate(endpoint):
                attempt = state.peek_attempt(trace_id, endpoint, "CONNECT")
                log_connect("rate_limited", "rate_limited", "rate_limited", 429, 0, 0, "rate_limited")
                self.send_response(429)
                self.send_header("X-Trace-Id", trace_id)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if state.is_paused(trace_id):
                # Paused Run: no new tunnel. Unknown, never Correct.
                attempt = state.peek_attempt(trace_id, endpoint, "CONNECT")
                log_connect("unknown", "paused", state.pause_reason(trace_id), 503, 0, 0, "paused")
                self.send_response(503)
                self.send_header("X-Trace-Id", trace_id)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            rule = state.override_rule(endpoint)
            if rule is not None and rule["action"] == "pause":
                # Overridden network: no new tunnel. Unknown, never
                # Correct. Journaled under paused, like a Run pause.
                attempt = state.peek_attempt(trace_id, endpoint, "CONNECT")
                log_connect("unknown", "paused", rule["reason"], 503, 0, 0, "paused")
                self.send_response(503)
                # trace_id is the _clean_trace_id return, CR/LF stripped.
                # codeql[py/http-response-splitting]
                self.send_header("X-Trace-Id", trace_id)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            # Numbered only once the tunnel will actually be opened.
            attempt = state.next_attempt(trace_id, endpoint, "CONNECT")
            upstream = None
            # Record where this tunnel is going BEFORE the connect: the
            # connect can take up to 10 s, and a Pause that lands in it
            # must journal this destination, not an empty string.
            state._register_connecting(trace_id, self.connection, endpoint)
            connect_start = time.perf_counter()
            try:
                upstream = socket.create_connection((dest_host, dest_port), timeout=10)
                connect_ms = (time.perf_counter() - connect_start) * 1000.0
            except Exception:
                state._unregister_connecting(trace_id, self.connection)
                connect_ms = (time.perf_counter() - connect_start) * 1000.0
                log_connect("failure", "allowed", "", None, 0, 0, "upstream_reset", connect_ms)
                self.send_response(502)
                self.send_header("X-Trace-Id", trace_id)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return

            # Register before answering: by the time the client sees the
            # 200, the tunnel is tracked, so a Pause that lands in between
            # journals the live destination and cuts a live socket.
            state._register_live(trace_id, self.connection, endpoint)
            # Live now, so drop the pending note. Order matters: live is
            # registered first, so there is never a moment where the Run
            # has a tunnel that is neither pending nor live.
            state._unregister_connecting(trace_id, self.connection)
            # Re-check Pause now that the tunnel is tracked. The gates at
            # the top ran before create_connection, which can take up to
            # 10 s: a Pause landing in that window found no live tunnel
            # to cut, and without this check the tunnel would open for a
            # Run the human had already paused. Register first, check
            # second, so a Pause either sees this socket and cuts it, or
            # was already recorded and is seen here.
            # Journal first, then refuse: same rule as every steer cut.
            # Redirect is deliberately NOT handled here. A route changed
            # under a connecting tunnel needs its own test and its own
            # decision, so a redirected Run is never refused blindly.
            if state.is_paused(trace_id):
                state._unregister_live(trace_id, self.connection)
                upstream.close()
                log_connect("unknown", "paused", state.pause_reason(trace_id), 503, 0, 0, "paused", connect_ms)
                try:
                    self.send_response(503)
                    self.send_header("X-Trace-Id", trace_id)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                except OSError:
                    # The Pause cut already shut this socket: the client
                    # sees the hangup, and the row above is the record.
                    pass
                return
            # Re-check Redirect the same way, with its own call. If the
            # route changed while this tunnel was connecting, the tunnel
            # is open to the OLD destination and must carry nothing. It
            # is refused, not re-routed in flight: the gates for the new
            # destination (override, cap, rate limit) have not run for
            # it. The client's retry takes the normal path through every
            # gate and lands on the new destination. A Redirect that was
            # already in place at the gate re-targeted this tunnel, so
            # the connected destination matches and nothing is refused.
            # Redirect pops live tunnels and sets its route in one lock
            # section, so this check cannot miss a Redirect that also
            # missed this socket.
            target_now = state.redirect_target(trace_id)
            route_changed = False
            if target_now is not None:
                try:
                    now_host, now_port = _split_authority(target_now, 443)
                except ValueError:
                    pass  # validated at redirect time; keep the tunnel
                else:
                    route_changed = (now_host.lower(), now_port) != (dest_host.lower(), dest_port)
            if route_changed:
                state._unregister_live(trace_id, self.connection)
                upstream.close()
                cut = state.steer_cut(trace_id) or ("redirected", "human redirect")
                log_connect("unknown", cut[0], cut[1], 503, 0, 0, cut[0], connect_ms)
                try:
                    self.send_response(503)
                    self.send_header("X-Trace-Id", trace_id)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                except OSError:
                    # The Redirect cut already shut this socket: the
                    # client sees the hangup, and the row above is the
                    # record.
                    pass
                return
            self.send_response(200)
            self.send_header("X-Trace-Id", trace_id)
            self.end_headers()
            self.wfile.flush()
            self.close_connection = True
            status, bytes_in, bytes_out, close_reason = "success", 0, 0, "success"
            try:
                bytes_in, bytes_out, close_reason = _relay(
                    self.connection, upstream, timeout=state.relay_timeout, is_cut=lambda: state.is_cut(self.connection)
                )
            except _RelayTimeout as exc:
                # A silent tunnel tells us nothing about who is at fault,
                # so the status stays unknown, never failed.
                status = "unknown"
                bytes_in, bytes_out = exc.bytes_in, exc.bytes_out
                close_reason = _timeout_words(state.relay_timeout)
            except _RelayBroken as exc:
                status = "failure"
                bytes_in, bytes_out = exc.bytes_in, exc.bytes_out
                close_reason = exc.close_reason
            except Exception:
                status = "failure"
                close_reason = "unknown"
            finally:
                state._unregister_live(trace_id, self.connection)
                upstream.close()
            cut = state.steer_cut(trace_id)
            tunnel_cut = state._take_cut(self.connection)
            if tunnel_cut is not None:
                # This socket was cut by a steer action: the close row
                # says what happened, outcome paused, redirected, or
                # stopped, status unknown, bytes kept. It is not
                # allowed. The kind is the verb ("pause"); the outcome
                # is the past tense ("paused"), same as the control
                # rows.
                cut_outcome = {"pause": "paused", "redirect": "redirected", "stop": "stopped"}[tunnel_cut]
                if tunnel_cut == "stop" and state._stopped is not None:
                    # The close row says what the stop row says: the
                    # reason of the press. A tunnel cut by the button
                    # reads the same words however its row is written.
                    cut_reason = state._stopped["reason"]
                else:
                    cut_reason = f"tunnel cut by {tunnel_cut}"
                log_connect("unknown", cut_outcome, cut_reason, None, bytes_in, bytes_out, cut_outcome, connect_ms)
            elif cut is not None and status != "success":
                # Cut mid-flight by Pause or Redirect: the tunnel did not
                # fail, it was steered, so the outcome is unknown, never
                # failure. The reason stays the steer reason, for one
                # plain story.
                status = "unknown"
                log_connect(status, cut[0], cut[1], None, bytes_in, bytes_out, close_reason, connect_ms)
            else:
                log_connect(status, "allowed", "", None, bytes_in, bytes_out, close_reason, connect_ms)

        def _target(self):
            """Return (host, port, endpoint), None if unsupported.

            Raises ValueError when the destination is malformed (bad
            port); the caller answers 400 and logs a row.
            """
            parsed = urlparse(self.path)
            if parsed.scheme in ("http", "https") and parsed.hostname:
                if parsed.scheme != "http":
                    return None
                endpoint = parsed.path or "/"
                if parsed.query:
                    endpoint += "?" + parsed.query
                try:
                    port = parsed.port or 80
                except ValueError:
                    raise ValueError(f"bad port in {self.path!r}")
                return parsed.hostname, port, endpoint
            host_header = self.headers.get("Host", "")
            if not host_header:
                return None
            host, port = _split_authority(host_header, 80)
            if not host:
                raise ValueError(f"bad host in {host_header!r}")
            return host, port, self.path

        def send_error(self, code, message=None, explain=None):
            # Unknown methods land here (no do_<METHOD> exists). Log a row
            # with plain words instead of the stdlib silent HTML 501.
            if code == http.client.NOT_IMPLEMENTED and hasattr(self, "command"):
                if not hasattr(self, "_refused_start"):
                    self._refused_start = time.perf_counter()
                headers = getattr(self, "headers", None) or {}
                get = headers.get if hasattr(headers, "get") else (lambda k, d=None: d)
                trace_id = _clean_trace_id(get("X-Trace-Id"))
                body = (f"{self.command} is not supported by this proxy, request not forwarded by proxy\n").encode()
                self._refused(
                    501, "failure", "unimplemented_method", get("Host") or "", self.path or "", body, trace_id=trace_id
                )
                return
            super().send_error(code, message, explain)

        def _refused(
            self, code, status, reason, dest_host, endpoint, body, trace_id=None, close_reason="unknown", outcome=None
        ):
            """Refuse a request with a plain-words body plus an audit row.

            Outcome defaults to the status (blocked, rate_limited,
            failure); Pause passes its own outcome so a paused refusal
            reconciles under paused instead of failure.
            """
            if trace_id is None:
                trace_id = _clean_trace_id(self.headers.get("X-Trace-Id"))
            task_number = state.task_number(trace_id, self.headers.get("X-Task-Number"))
            attempt = state.peek_attempt(trace_id, endpoint, self.command if hasattr(self, "command") else "")
            strategy = self.headers.get("X-Strategy") or "proxy"
            duration_ms = None
            start = getattr(self, "_refused_start", None)
            if start is not None:
                duration_ms = (time.perf_counter() - start) * 1000.0
            db_module.log_attempt(
                state.conn,
                trace_id=trace_id,
                task_number=task_number,
                attempt=attempt,
                strategy=strategy,
                status=status,
                latency_seconds=(duration_ms / 1000.0 if duration_ms is not None else 0.0),
                retry_reason=_retry_reason(attempt),
                dest_host=dest_host,
                endpoint=endpoint,
                method=getattr(self, "command", ""),
                bytes_in=0,
                bytes_out=0,
                http_status=code,
                outcome=outcome if outcome is not None else status,
                reason=reason,
                close_reason=close_reason,
                duration_ms=duration_ms,
            )
            self.send_response(code)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Trace-Id", trace_id)
            self.end_headers()
            try:
                self.wfile.write(body)
            except OSError:
                # The client may already be gone; the journal
                # row above is the record of the answer.
                pass
            self.close_connection = True

        def _chunked_body(self):
            """Yield de-chunked request body pieces from a chunked request.

            Raises _BadFraming on bad chunk framing, _BodyTooBig past the cap.
            """
            total = 0
            while True:
                line = self.rfile.readline(MAX_REQUEST_LINE_BYTES + 1)
                if not line.endswith(b"\n") or len(line) > MAX_REQUEST_LINE_BYTES:
                    raise _BadFraming("chunk size line too long")
                try:
                    size = int(line.split(b";")[0].strip(), 16)
                except ValueError:
                    raise _BadFraming("bad chunk size")
                if size < 0:
                    raise _BadFraming("negative chunk size")
                if size == 0:
                    while True:  # trailers are read and ignored, never logged
                        trailer = self.rfile.readline(MAX_REQUEST_LINE_BYTES + 1)
                        if trailer in (b"\r\n", b"\n", b""):
                            return
                        if not trailer.endswith(b"\n") or len(trailer) > MAX_REQUEST_LINE_BYTES:
                            raise _BadFraming("trailer line too long")
                total += size
                if total > MAX_REQUEST_BODY_BYTES:
                    raise _BodyTooBig()
                piece = b""
                while len(piece) < size:
                    block = self.rfile.read(size - len(piece))
                    if not block:
                        raise _BadFraming("request body ended early")
                    piece += block
                crlf = self.rfile.read(2)
                if crlf != b"\r\n":
                    raise _BadFraming("chunk missing CRLF")
                yield piece

        def _forward_body(self, upstream, chunked, length):
            """Stream the client body upstream; return bytes sent that way."""
            if chunked:
                sent = 0
                for piece in self._chunked_body():
                    upstream.send(b"%X\r\n" % len(piece))
                    upstream.send(piece)
                    upstream.send(b"\r\n")
                    sent += len(piece)
                upstream.send(b"0\r\n\r\n")
                return sent
            sent = 0
            while sent < length:
                piece = self.rfile.read(min(RELAY_CHUNK_BYTES, length - sent))
                if not piece:
                    raise _BadFraming("request body ended early")
                upstream.send(piece)
                sent += len(piece)
            return sent

        def _reject_malformed_header(self, state, trace_id, start):
            """400 plus an audit row for an unparseable destination."""
            task_number = state.task_number(trace_id, self.headers.get("X-Task-Number"))
            attempt = state.peek_attempt(trace_id, self.path, self.command)
            strategy = self.headers.get("X-Strategy") or "proxy"
            body = b"failure: request not forwarded by proxy\n"
            db_module.log_attempt(
                state.conn,
                trace_id=trace_id,
                task_number=task_number,
                attempt=attempt,
                strategy=strategy,
                status="failure",
                latency_seconds=time.perf_counter() - start,
                retry_reason=_retry_reason(attempt),
                dest_host=self.headers.get("Host") or "",
                endpoint=self.path,
                method=self.command,
                bytes_in=0,
                bytes_out=0,
                http_status=400,
                outcome="failure",
                reason="malformed_header",
            )
            self.send_response(400)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Trace-Id", trace_id)
            self.end_headers()
            self.wfile.write(body)
            self.close_connection = True

        def _handle(self):
            start = time.perf_counter()
            self._refused_start = start
            trace_id = _clean_trace_id(self.headers.get("X-Trace-Id"))
            if len(self.requestline) > MAX_REQUEST_LINE_BYTES:
                self._refused(
                    400,
                    "failure",
                    "malformed_header",
                    "",
                    self.path,
                    b"request line too long, request not forwarded by proxy\n",
                    trace_id=trace_id,
                )
                return
            if sum(len(k) + len(v) for k, v in self.headers.items()) > MAX_HEADER_BYTES:
                self._refused(
                    400,
                    "failure",
                    "malformed_header",
                    "",
                    self.path,
                    b"headers too big, request not forwarded by proxy\n",
                    trace_id=trace_id,
                )
                return
            try:
                target = self._target()
            except ValueError:
                self._reject_malformed_header(state, trace_id, start)
                return
            if target is None:
                body = b"Only absolute http:// URLs are supported in M1\n"
                self.send_response(501)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Trace-Id", trace_id)
                self.end_headers()
                self.wfile.write(body)
                return

            dest_host, dest_port, endpoint = target
            # The blocked row shows this exact host:port, so the dashboard
            # can name what the allowlist stopped.
            dest_label = _format_label(dest_host, dest_port)
            task_number = state.task_number(trace_id, self.headers.get("X-Task-Number"))
            strategy = self.headers.get("X-Strategy") or "proxy"

            def reject(code, status, reason, close_reason="unknown"):
                body = f"{status}: request not forwarded by proxy\n".encode()
                self._refused(code, status, reason, dest_label, endpoint, body, trace_id=trace_id, close_reason=close_reason)

            if "upgrade" in self.headers:
                self._refused(
                    501,
                    "failure",
                    "upgrade_needs_connect",
                    dest_label,
                    endpoint,
                    b"WebSocket needs CONNECT: send a CONNECT tunnel, not Upgrade on plain HTTP\n",
                    trace_id=trace_id,
                )
                return
            if not state.red_gate(trace_id):
                # Red button is on and this trace has no fresh human
                # approval plus Verify: nothing forwards. Unknown, never
                # Correct. Nothing fails open.
                self._refused(
                    503,
                    "unknown",
                    "approval required after red button",
                    dest_label,
                    endpoint,
                    b"stopped: Red button is on, a fresh approval plus Verify is needed\n",
                    trace_id=trace_id,
                    close_reason="stopped",
                    outcome="stopped",
                )
                return
            if not state.is_allowed(dest_host, dest_port):
                reject(403, "blocked", "not_allowlisted", close_reason="blocked_allowlist")
                return
            target = state.redirect_target(trace_id)
            if target is not None:
                # Redirected Run: this request goes to the human-chosen
                # destination instead of the requested one. The target
                # was allowlisted at redirect time. The path stays.
                try:
                    new_host, new_port = _split_authority(target, 80)
                except ValueError:
                    pass  # validated at redirect time; keep requested
                else:
                    dest_host, dest_port = new_host, new_port
                    dest_label = target
                    if not state.is_allowed(dest_host, dest_port):
                        reject(403, "blocked", "not_allowlisted", close_reason="blocked_allowlist")
                        return
            cap = state.cap_rule(dest_label)
            if cap is not None:
                total = state.capped_total(dest_label)
                if total >= cap["cap"]:
                    # At the cap: journal the block first, cut live
                    # tunnels second, then refuse. Unknown, never
                    # Correct. This run stops unless a human verifies
                    # everything is fine.
                    self._refused(
                        503,
                        "unknown",
                        "cap block 100%",
                        dest_label,
                        endpoint,
                        b"blocked: spend cap reached. This run stops unless a human verifies everything is fine.\n",
                        trace_id=trace_id,
                        close_reason="capped",
                        outcome="blocked",
                    )
                    state._cap_block(dest_label)
                    return
                # Money is counted in cents, so the 80% threshold is
                # rounded to cents: 0.8 times 5 cents is a hair above
                # 4 cents in float, and an unrounded threshold is
                # unreachable before the cap blocks.
                if total >= round(0.8 * cap["cap"], 2):
                    with state._lock:
                        fresh = dest_label not in state._cap_warned
                        if fresh:
                            state._cap_warned.add(dest_label)
                    if fresh:
                        state._control_row(
                            trace_id, self.command, dest_label, endpoint, "unknown", "warned", "cap warn 80%", "warned", total
                        )

            if not state.check_rate(dest_label):
                reject(429, "rate_limited", "rate_limited", close_reason="rate_limited")
                return
            if state.is_paused(trace_id):
                # Paused Run: nothing forwards for it. Unknown, never
                # Correct, and reconciled under paused, not failure.
                self._refused(
                    503,
                    "unknown",
                    state.pause_reason(trace_id),
                    dest_label,
                    endpoint,
                    b"paused: this Run is paused, retry needs a fresh Verify\n",
                    trace_id=trace_id,
                    close_reason="paused",
                    outcome="paused",
                )
                return
            rule = state.override_rule(dest_label)
            if rule is not None and rule["action"] == "pause":
                # Overridden network: nothing forwards for it. Unknown,
                # never Correct, and reconciled under paused, not failure.
                self._refused(
                    503,
                    "unknown",
                    rule["reason"],
                    dest_label,
                    endpoint,
                    b"paused: this network is paused by human override, retry needs a fresh Verify\n",
                    trace_id=trace_id,
                    close_reason="paused",
                    outcome="paused",
                )
                return
            # Request smuggling hygiene: one length, one framing, never both.
            lengths = [v.strip() for v in (self.headers.get_all("Content-Length") or [])]
            # Any repeat is refused, even two identical ones: dedupe
            # here and a smuggled length slips past the single read below.
            if len(lengths) > 1:
                reject(400, "failure", "duplicate_content_length")
                return
            coding = [t.strip() for t in self.headers.get("Transfer-Encoding", "").lower().split(",") if t.strip()]
            chunked = "chunked" in coding
            if lengths and chunked:
                reject(400, "failure", "content_length_with_transfer_encoding")
                return
            if coding and not chunked:
                reject(501, "failure", "unsupported_transfer_coding")
                return
            try:
                length = int(lengths[0]) if lengths else 0
                if length < 0:
                    raise ValueError("negative Content-Length")
            except ValueError:
                reject(400, "failure", "malformed_header")
                return
            if length > MAX_REQUEST_BODY_BYTES:
                self._refused(
                    413,
                    "failure",
                    "body_too_big",
                    dest_label,
                    endpoint,
                    f"request body too big: {length} bytes, "
                    f"limit {MAX_REQUEST_BODY_BYTES}, "
                    "request not forwarded by proxy\n".encode(),
                    trace_id=trace_id,
                )
                return
            # Numbered only once the request will actually be forwarded.
            attempt = state.next_attempt(trace_id, endpoint, self.command)

            headers = {}
            for key, value in self.headers.items():
                lowered = key.lower()
                if lowered in HOP_BY_HOP or lowered == "host":
                    continue
                if lowered == "content-length" and chunked:
                    continue  # re-framed as chunked below
                if lowered in ("x-task-number", "x-strategy"):
                    continue  # proxy control headers: used locally, never forwarded
                headers[key] = value  # forwarded, never logged
            headers["Host"] = dest_label
            headers["X-Trace-Id"] = trace_id
            if chunked:
                headers["Transfer-Encoding"] = "chunked"

            status, http_status = "error", 502
            bytes_tx = bytes_rx = 0
            close_reason = "upstream_reset"
            connect_ms = None
            resp_headers: dict = {}
            try:
                # One-shot upstream: a fresh connection per request, no pool — threads share nothing.
                upstream = http.client.HTTPConnection(dest_host, dest_port, timeout=10)
                connect_start = time.perf_counter()
                try:
                    upstream.connect()
                finally:
                    connect_ms = (time.perf_counter() - connect_start) * 1000.0
                upstream.putrequest(self.command, endpoint, skip_host=True)
                for key, value in headers.items():
                    upstream.putheader(key, value)
                upstream.endheaders()
                bytes_tx = self._forward_body(upstream, chunked, length)
                resp = upstream.getresponse()
                http_status = resp.status
                status = "success" if 200 <= http_status < 400 else "failure"
                close_reason = "success"
                resp_headers = dict(resp.getheaders())
            except (_BadFraming, _BodyTooBig) as framing_error:
                upstream.close()
                over_cap = isinstance(framing_error, _BodyTooBig)
                code = 413 if over_cap else 400
                reason = "body_too_big" if over_cap else "malformed_header"
                body = (
                    f"request body past the {MAX_REQUEST_BODY_BYTES} byte cap, request not forwarded by proxy\n".encode()
                    if over_cap
                    else b"request body ended early, request not forwarded by proxy\n"
                )
                db_module.log_attempt(
                    state.conn,
                    trace_id=trace_id,
                    task_number=task_number,
                    attempt=attempt,
                    strategy=strategy,
                    status="failure",
                    latency_seconds=time.perf_counter() - start,
                    retry_reason=_retry_reason(attempt),
                    dest_host=dest_label,
                    endpoint=endpoint,
                    method=self.command,
                    http_status=code,
                    outcome="failure",
                    reason=reason,
                    close_reason="unknown",
                    connect_ms=connect_ms,
                    duration_ms=(time.perf_counter() - start) * 1000.0,
                )
                self.send_response(code)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Trace-Id", trace_id)
                self.end_headers()
                self.wfile.write(body)
                self.close_connection = True
                return
            except Exception:
                # Logged before the client is answered: everything about
                # this row is already known, so no reader has to wait.
                duration_ms = (time.perf_counter() - start) * 1000.0
                db_module.log_attempt(
                    state.conn,
                    trace_id=trace_id,
                    task_number=task_number,
                    attempt=attempt,
                    strategy=strategy,
                    status="error",
                    latency_seconds=duration_ms / 1000.0,
                    retry_reason=_retry_reason(attempt),
                    dest_host=dest_label,
                    endpoint=endpoint,
                    method=self.command,
                    bytes_in=bytes_tx,
                    bytes_out=0,
                    http_status=502,
                    outcome="allowed",
                    reason="",
                    bytes_tx=bytes_tx,
                    bytes_rx=0,
                    close_reason="upstream_reset",
                    connect_ms=connect_ms,
                    duration_ms=duration_ms,
                )
                response_body = b"Bad Gateway\n"
                self.send_response(502)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(response_body)))
                self.send_header("X-Trace-Id", trace_id)
                self.end_headers()
                self.wfile.write(response_body)
                self.close_connection = True
                return

            upstream_length = resp_headers.get("Content-Length")
            try:
                upstream_length = int(upstream_length) if upstream_length is not None else None
            except ValueError:
                upstream_length = None
            # Small bodies stay buffered: the row (usage included) is
            # logged before the client sees the response, as before. Big
            # or length-unknown bodies stream in chunks instead, and their
            # row lands once the stream ends — readers must allow for that.
            buffered = upstream_length is not None and upstream_length <= MAX_BUFFERED_RESPONSE_BYTES
            if buffered:
                response_body = resp.read()
                upstream.close()
                bytes_rx = len(response_body)
                duration_ms = (time.perf_counter() - start) * 1000.0
                input_tokens = _usage_input_tokens(response_body, resp_headers.get("Content-Type", ""))
                db_module.log_attempt(
                    state.conn,
                    trace_id=trace_id,
                    task_number=task_number,
                    attempt=attempt,
                    strategy=strategy,
                    status=status,
                    latency_seconds=duration_ms / 1000.0,
                    input_tokens=input_tokens,
                    cost_dollars=0.0,
                    retry_reason=_retry_reason(attempt),
                    dest_host=dest_label,
                    endpoint=endpoint,
                    method=self.command,
                    bytes_in=bytes_tx,
                    bytes_out=bytes_rx,
                    http_status=http_status,
                    outcome="allowed",
                    reason="",
                    bytes_tx=bytes_tx,
                    bytes_rx=bytes_rx,
                    close_reason=close_reason,
                    connect_ms=connect_ms,
                    duration_ms=duration_ms,
                )
                self.send_response(http_status)
                for key, value in resp_headers.items():
                    if key.lower() in HOP_BY_HOP or key.lower() == "content-length":
                        continue
                    self.send_header(key, value)
                self.send_header("Content-Length", str(bytes_rx))
                self.send_header("X-Trace-Id", trace_id)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(response_body)
                return

            # Headers first, then the body in chunks, so streams and big
            # downloads start arriving instead of buffering whole.
            self.send_response(http_status)
            for key, value in resp_headers.items():
                if key.lower() in HOP_BY_HOP or key.lower() == "content-length":
                    continue
                self.send_header(key, value)
            if upstream_length is not None:
                self.send_header("Content-Length", str(upstream_length))
            else:
                self.close_connection = True  # close-delimited: no length known
            self.send_header("X-Trace-Id", trace_id)
            self.end_headers()
            if self.command != "HEAD":
                try:
                    while True:
                        # Framed bodies (length or chunked) arrive piece by
                        # piece through read. A close-delimited body has no
                        # frame, so read would wait for EOF instead of
                        # returning what is here; read1 takes what is
                        # buffered and arrived, including bytes the header
                        # read already pulled into the response buffer.
                        # Idle over 10 s on the upstream socket ends the
                        # stream (caught below as upstream_reset).
                        if resp.chunked or upstream_length is not None:
                            piece = resp.read(RELAY_CHUNK_BYTES)
                        else:
                            piece = resp.fp.read1(RELAY_CHUNK_BYTES)
                        if not piece:
                            break
                        bytes_rx += len(piece)
                        self.wfile.write(piece)
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    close_reason = "client_eof"
                    status = "failure"
                except Exception:
                    close_reason = "upstream_reset"
                    status = "failure"
            upstream.close()

            duration_ms = (time.perf_counter() - start) * 1000.0
            input_tokens = 0  # streamed bodies are never re-read for usage
            db_module.log_attempt(
                state.conn,
                trace_id=trace_id,
                task_number=task_number,
                attempt=attempt,
                strategy=strategy,
                status=status,
                latency_seconds=duration_ms / 1000.0,
                input_tokens=input_tokens,
                cost_dollars=0.0,
                retry_reason=_retry_reason(attempt),
                dest_host=dest_label,
                endpoint=endpoint,
                method=self.command,
                bytes_in=bytes_tx,
                bytes_out=bytes_rx,
                http_status=http_status,
                outcome="allowed",
                reason="",
                bytes_tx=bytes_tx,
                bytes_rx=bytes_rx,
                close_reason=close_reason,
                connect_ms=connect_ms,
                duration_ms=duration_ms,
            )

        do_GET = _handle
        do_POST = _handle
        do_PUT = _handle
        do_PATCH = _handle
        do_DELETE = _handle
        do_HEAD = _handle
        do_OPTIONS = _handle

    return ProxyHandler


class ProxyServer(ThreadingHTTPServer):
    """HTTP server that carries its ProxyState.

    The state rides on the server so handlers reach it without a
    global. Declared here so the type checker knows .state exists:
    before this, serve() attached it dynamically and every .state
    access in the tests and demos was an unknown attribute.
    """

    state: ProxyState

    # Listen backlog: the socketserver default is 5, so a burst of
    # simultaneous connects is refused at TCP before Iris ever sees
    # it. 128 is the usual listen backlog.
    request_queue_size = 128


def serve(
    host: str = "127.0.0.1",
    port: int = 8888,
    db_path: str = "attempts.db",
    allowlist=None,
    rate_limit: int = RATE_LIMIT,
    rate_window: float = RATE_WINDOW_SECONDS,
    relay_timeout: float = RELAY_IDLE_TIMEOUT_SECONDS,
    pytest_rerun_timeout: float = PYTEST_RERUN_TIMEOUT_SECONDS,
    rate_clock=time.time,
) -> ProxyServer:
    state = ProxyState(
        db_path,
        allowlist=allowlist,
        rate_limit=rate_limit,
        rate_window=rate_window,
        relay_timeout=relay_timeout,
        pytest_rerun_timeout=pytest_rerun_timeout,
        rate_clock=rate_clock,
    )
    server = ProxyServer((host, port), make_handler(state))
    server.state = state
    return server


def _is_windows_drive_path(path: str) -> bool:
    """True for paths like C:/x or C:\\x, on any platform."""
    return len(path) >= 3 and path[1] == ":" and path[0].isalpha() and path[2] in ("/", "\\")


def _default_db_path() -> str:
    """Project-folder attempts.db, wherever the process was started from.

    Frozen exe inside dist/ -> the project folder above dist/.
    Frozen exe elsewhere -> beside the exe. Plain python -> beside proxy.py.
    Windows drive paths (C:/...) count as absolute on every platform,
    so POSIX CI never prefixes them with its working directory.
    """
    if getattr(sys, "frozen", False):
        exe = sys.executable
        if _is_windows_drive_path(exe):
            from pathlib import PureWindowsPath

            exe_path = PureWindowsPath(exe)
            exe_dir = exe_path.parent
            if exe_dir.name.lower() == "dist":
                candidate = exe_dir.parent / "attempts.db"
            else:
                candidate = exe_dir / "attempts.db"
            if os.name == "nt":
                return str(candidate)
            return candidate.as_posix()
        exe_dir = os.path.dirname(os.path.abspath(exe))
        if os.path.basename(exe_dir).lower() == "dist":
            return os.path.join(os.path.dirname(exe_dir), "attempts.db")
        return os.path.join(exe_dir, "attempts.db")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "attempts.db")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="M1-M4 local proxy (HTTP + CONNECT + allowlist/rate limit)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8888)
    parser.add_argument("--db", default=_default_db_path())
    parser.add_argument(
        "--allowlist", default=",".join(DEFAULT_ALLOWLIST), help="comma-separated allowed hosts (or host:port)"
    )
    parser.add_argument("--rate-limit", type=int, default=RATE_LIMIT)
    parser.add_argument("--rate-window", type=float, default=RATE_WINDOW_SECONDS)
    parser.add_argument(
        "--relay-timeout",
        type=float,
        default=RELAY_IDLE_TIMEOUT_SECONDS,
        help="seconds of CONNECT tunnel silence before the relay gives up (default 30)",
    )
    return parser


def main():
    args = build_parser().parse_args()
    server = serve(
        args.host,
        args.port,
        args.db,
        allowlist=args.allowlist.split(","),
        rate_limit=args.rate_limit,
        rate_window=args.rate_window,
        relay_timeout=args.relay_timeout,
    )
    print(f"proxy listening on {args.host}:{args.port} db={args.db}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
