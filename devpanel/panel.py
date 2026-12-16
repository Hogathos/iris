"""Iris dev panel: the Developer pages, Runs, Limits, and Tools.

Dev only, loopback only. The dev app serves the consumer routes
from appmode.dashboard plus the Developer routes below, added on
top in dev mode only. The consumer app never imports this module:
its dashboard lives in appmode.dashboard with no dev route
registered. The CONSUMER_BUILD flag below stays for the tests that
pin the old consumer-build rendering; it gates dev rendering only.
"""

from __future__ import annotations

import argparse
import os
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import api as api_module
import db as db_module
import proxy as proxy_module
import run_states as states_module
from appmode import dashboard as dashboard_module
from devpanel import map as map_module
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from human_seams import devpanel_verify
from appmode.dashboard import (
    CALLS_TOOLTIP,
    CALLS_WORD_TIP,
    COST_TOOLTIP,
    DEVELOPER_LINE,
    EMERGENCY_TOOLTIP,
    FIRST_RUN_DEMO,
    FIRST_RUN_DEMO_LINE,
    FIRST_RUN_FOUR,
    FIRST_RUN_ONE,
    FIRST_RUN_SKIP,
    FIRST_RUN_THREE,
    FIRST_RUN_TWO,
    FOOTER_LINE,
    LIMITS_COUNT_LINE,
    LIMITS_WARN_LINE,
    LOADING_FAILED,
    LOADING_RETRY,
    LOADING_SLOW,
    LOADING_STARTING,
    MORE_TOOLTIP,
    PAUSE_TOOLTIP,
    PICK_FIRST_APP_TOOLTIP,
    PICK_FIRST_TOOLTIP,
    RESUME_TOOLTIP,
    RUN_TOOLTIP,
    SAVED_WORD,
    SAVE_NOTE,
    SETTINGS_JOURNAL_LINE,
    SETTINGS_SPOT_LINE,
    SETTINGS_UPDATES,
    SPOT,
    STARTED_TOOLTIP,
    STATUS_TOOLTIP,
    STRIP_ALLOWED,
    STRIP_BLOCKED,
    STRIP_ESTOP,
    STRIP_PORT,
    STRIP_WAITING,
    SUMMARY_COULD_NOT,
    SUMMARY_ESTOP,
    SUMMARY_FINISHED,
    SUMMARY_FINISHED_UNVERIFIED,
    SUMMARY_NOTHING,
    SUMMARY_PAUSED,
    SUMMARY_SO_FAR,
    SUMMARY_STOPPED,
    SUMMARY_WORKING,
    VERDICT_TOOLTIP,
    VERIFY_TOOLTIP,
    WATCHING_OFF_TOOLTIP,
    WATCHING_ON_TOOLTIP,
    WENT_TO_TOOLTIP,
    _STYLE,
    _alert_strip,
    _calls_table,
    _claims_for,
    _claims_table,
    _collect_runs,
    _cost_block,
    _cost_meaning,
    _esc,
    _gone,
    _host_of,
    _how_got_it,
    _is_call_row,
    _is_demo,
    _is_loopback,
    _is_sample,
    _is_simple,
    _length_word,
    _local_target,
    _money,
    _outcome_cell,
    _refused_request,
    _row_words,
    _rows_for,
    _run_label,
    _run_verdict,
    _running_sentence,
    _selected_trace,
    _server_port,
    _server_token,
    _short,
    _started_word,
    _state_of,
    _status_tip,
    _stopped_by_button,
    _summary_for,
    _tier_query,
    _token_field,
    _top_cost,
    _verdict_cell,
    _version,
    _watch_only,
    _went_to,
    _went_to_cell,
    _why_block,
    allow_place_button,
    check_host,
    check_token,
    clear_identity,
    install_identity,
    new_panel_token,
    pause_button,
    redirect_button,
    send_run_button,
    server_token,
    unallow_place_button,
    verify_button,
    watching_button,
)


app = FastAPI(title="Iris devtool panel (dev only)", docs_url=None, redoc_url=None, openapi_url=None)


#: Consumer build: the app sets this True at startup, so the panel
#: serves no Developer pages or routes at all. Hiding them with CSS
#: is not enough: the routes answer 404. The dev server leaves this
#: False.
CONSUMER_BUILD = False

#: Per-launch token, in memory only. Made fresh at every startup,
#: never written to disk, never logged, never shown on screen. Every
#: post the panel makes carries it; a post without it is refused.


def set_consumer_build(on: bool) -> None:
    """Serve (or stop serving) the Developer pages and routes."""
    global CONSUMER_BUILD
    CONSUMER_BUILD = bool(on)


def _dev_only(request, tier: str = ""):
    """404 for Developer routes in the consumer build."""
    if CONSUMER_BUILD:
        return _gone()
    return None


def _selected_state(trace_id: str) -> str:
    """The run state of the selected Run, or empty when none."""
    if not trace_id:
        return ""
    try:
        return states_module.run_state(_rows_for(trace_id))
    except Exception:
        return ""


def _limits_body(state, tier: str) -> str:
    """The Limits tab: spending, blocked places, send somewhere else."""
    tierq = _tier_query(tier)
    try:
        daily = state.daily_limit if state is not None else None
    except Exception:
        daily = None
    daily_word = f"${daily:.2f}" if daily is not None else "No limit"
    parts = [
        "<h2>Limits</h2>",
        "<h3>Spending.</h3>",
        f"<p>{_esc(LIMITS_WARN_LINE)}</p>",
        f"<p>Daily limit: {_esc(daily_word)}</p>"
        '<form method="post" action="/settings/limit">' + _token_field() + "Daily limit: "
        '<input name="daily" value="'
        + (_esc(f"{daily:.2f}") if daily is not None else "")
        + '"> '
        + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
        + '<button type="submit">Save limits</button></form>'
        f"<p>{_esc(LIMITS_COUNT_LINE)}</p>",
    ]
    try:
        allowed = state.allowed_places() if state is not None else []
    except Exception:
        allowed = []
    parts.append("<p>Allowed places.</p>")
    if allowed:
        items = "".join(
            f"<li>{_esc(place)} "
            f'<form method="post" action="/settings/unallow-place">'
            + _token_field()
            + f'<input type="hidden" name="dest" value="{_esc(place)}">'
            + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
            + '<button type="submit">Remove</button></form></li>'
            for place in allowed
        )
        parts.append(f"<ul>{items}</ul>")
    else:
        parts.append("<p>No allowed places.</p>")
    parts.append("<p>Recently blocked.</p>")
    try:
        recent = (
            [place for place in state.recently_blocked(limit=20) if not state.is_allowed_place(place)]
            if state is not None
            else []
        )
    except Exception:
        recent = []
    if recent:
        items = "".join(
            f"<li>{_esc(place)} "
            f'<form method="post" action="/settings/allow-place">'
            + _token_field()
            + f'<input type="hidden" name="dest" value="{_esc(place)}">'
            + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
            + '<button type="submit">Allow</button></form></li>'
            for place in recent
        )
        parts.append(f"<ul>{items}</ul>")
    else:
        parts.append("<p>Nothing was blocked recently.</p>")
    parts.append("<p>Blocked places.</p>")
    overrides = []
    if state is not None:
        try:
            overrides = sorted(state._overrides)
        except Exception:
            overrides = []
    if overrides:
        items = "".join(
            f"<li>{_esc(place)} "
            f'<form method="post" action="/settings/unblock-network">'
            + _token_field()
            + f'<input type="hidden" name="dest" value="{_esc(place)}">'
            + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
            + '<button type="submit">Remove</button></form></li>'
            for place in overrides
        )
        parts.append(f"<ul>{items}</ul>")
    else:
        parts.append("<p>No blocked places.</p>")
    parts.append(
        '<form method="post" action="/settings/block-network">' + _token_field() + "Address of the place: "
        '<input name="dest"> '
        "(a destination label, like 127.0.0.1:18080) "
        + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
        + '<button type="submit">Block it</button></form>'
    )
    parts.append("<h3>Send a Run somewhere else</h3>")
    parts.append(
        "<p>Send this Run to a different safe destination.</p>"
        '<form method="post" action="/runs/send">' + _token_field() + "Run: "
        '<input name="trace_id"> Send them to: '
        '<input name="new_dest"> '
        + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
        + '<button type="submit">Next</button></form>'
    )
    return "".join(parts)


def _tools_body(state, tier: str) -> str:
    """The Tools tab: developer-only controls, each with its purpose."""
    parts = ["<h2>Tools</h2>"]
    try:
        watching = state.watching if state is not None else True
    except Exception:
        watching = True
    parts.append(
        "<h3>Demo agent</h3>"
        "<p>Starts the demo agent. It runs on this computer. "
        "It costs $0.00.</p>"
        '<form method="post" action="/tools/run-demo">'
        + _token_field()
        + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
        + '<button type="submit">Run the demo</button></form>'
    )
    parts.append(
        "<h3>Test places</h3>"
        "<p>Pretend places your agent can call. They run on this "
        "computer. Nothing leaves it.</p>" + _test_places_table(tier)
    )
    parts.append(
        "<h3>Sample Runs</h3>"
        "<p>Add made-up Runs so you can see how the screens look. They "
        "are marked Sample. They are never real.</p>"
        '<form method="post" action="/tools/samples">'
        + _token_field()
        + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
        + '<button type="submit" name="action" value="add">Add sample Runs'
        "</button> "
        '<button type="submit" name="action" value="remove">Remove sample '
        "Runs</button></form>"
    )
    logdetail = "warnings"
    if state is not None:
        try:
            saved = db_module.get_setting(state.conn, "log_detail")
            if saved in ("warnings", "normal", "everything"):
                logdetail = saved
        except Exception:
            pass
    parts.append(
        "<h3>Log detail</h3><p>More detail never adds message text "
        "or keys.</p>"
        '<form method="post" action="/tools/log-detail">'
        + _token_field()
        + "<p>"
        + "".join(
            f'<label><input type="radio" name="level" value="{level}"'
            f"{' checked' if level == logdetail else ''}> "
            f"{label}</label><br>"
            for level, label in (("warnings", "Warnings and errors only"), ("normal", "Normal"), ("everything", "Everything"))
        )
        + "</p>"
        + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
        + '<button type="submit">Save</button></form>'
        '<p class="gray">The log is a file in the journal folder.</p>'
    )
    parts.append(
        "<h3>Settings in use</h3><p>Where each setting comes from. This table is read-only.</p>" + _settings_table(state)
    )
    parts.append(
        "<h3>Watching</h3>"
        "<p>Off means agents that use Iris can't reach anything. An "
        "agent that doesn't use Iris is not affected, and Iris can't "
        "see it.</p>"
        '<form method="post" action="/tools/watching">'
        + _token_field()
        + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
        + (
            f'<input type="hidden" name="on" value="off">'
            f'<button type="submit">Watching: '
            f"{'On' if watching else 'Off'}</button>"
            if watching
            else '<input type="hidden" name="on" value="on"><button type="submit">Watching: Off</button>'
        )
        + "</form>"
    )
    return "".join(parts)


def _settings_file_path() -> str:
    """The settings file beside the journal, when there is one."""
    try:
        folder = os.path.dirname(os.path.abspath(api_module.DB_PATH))
    except Exception:
        folder = "."
    return os.path.join(folder, "iris-settings.json")


def _settings_file_values() -> dict:
    """Settings read from the settings file, or empty when none."""
    import json as _json

    try:
        with open(_settings_file_path(), encoding="utf-8") as handle:
            data = _json.load(handle)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _settings_in_use(state) -> list:
    """(setting, value, source) rows for the read-only table."""
    rows = []
    rows.append(("The spot Iris listens on", str(SPOT), "Default"))
    try:
        folder = os.path.dirname(os.path.abspath(api_module.DB_PATH))
    except Exception:
        folder = ""
    if os.environ.get("PROXY_DB"):
        rows.append(("Where Iris keeps its journal", folder, "Environment"))
    else:
        rows.append(("Where Iris keeps its journal", folder, "Default"))
    try:
        daily = state.daily_limit if state is not None else None
    except Exception:
        daily = None
    filed = _settings_file_values()
    if daily is not None:
        rows.append(("Daily limit", f"${daily:.2f}", "Settings file" if "daily_limit" in filed else "Default"))
    elif "daily_limit" in filed:
        rows.append(("Daily limit", str(filed["daily_limit"]), "Settings file"))
    else:
        rows.append(("Daily limit", "No limit", "Default"))
    level = "Warnings and errors only"
    source = "Default"
    if state is not None:
        try:
            saved = db_module.get_setting(state.conn, "log_detail")
        except Exception:
            saved = None
        if saved in ("warnings", "normal", "everything"):
            level = {"warnings": "Warnings and errors only", "normal": "Normal", "everything": "Everything"}[saved]
            source = "Settings file" if "log_detail" in filed else "Default"
    rows.append(("Log detail", level, source))
    keep = "Until I delete them"
    keep_source = "Default"
    if state is not None:
        try:
            saved_keep = db_module.get_setting(state.conn, "journal_keep")
        except Exception:
            saved_keep = None
        if saved_keep in ("30 days", "1 year", "Until I delete them"):
            keep = saved_keep
            keep_source = "Settings file" if "journal_keep" in filed else "Default"
    rows.append(("How long to keep the journal", keep, keep_source))
    return rows


def _settings_table(state) -> str:
    """Where each setting comes from. This table is read-only."""
    head = "<table><thead><tr><th>Setting</th><th>Value</th><th>Where it came from</th></tr></thead><tbody>"
    rows = "".join(
        f"<tr><td>{_esc(name)}</td><td>{_esc(value)}</td><td>{_esc(source)}</td></tr>"
        for name, value, source in _settings_in_use(state)
    )
    table = head + rows + "</tbody></table>"
    table += (
        "<p>To change a setting, edit the settings file. The path "
        "is below.</p>"
        f"<p><code>{_esc(_settings_file_path())}</code> "
        '<button type="button" class="copy" '
        f'data-copy="{_esc(_settings_file_path())}">Copy</button></p>'
        '<form method="post" action="/tools/reload-settings">'
        + _token_field()
        + '<button type="submit">Reload settings file</button>'
        "</form>"
    )
    return table


_TEST_PLACES = [
    ("always", "Answers every call right away."),
    ("slow", "Waits 5 seconds, then answers."),
    ("fails", "Refuses every call."),
    ("quiet", "Takes the call, then never answers. Use it to see Unverified."),
]


_TEST_PLACE_SERVERS: dict = {}


def _test_place_port(name: str) -> int:
    """Each test place has its own spot past the panel's."""
    index = [place for place, _words in _TEST_PLACES].index(name)
    return SPOT + 1 + index


def _test_places_table(tier: str) -> str:
    """The test places table: name, what it does, address, switch."""
    rows = []
    for name, words in _TEST_PLACES:
        address = f"http://127.0.0.1:{_test_place_port(name)}/{name}"
        live = name in _TEST_PLACE_SERVERS
        if live:
            address_cell = (
                f'<code>{_esc(address)}</code> <button type="button" class="copy" data-copy="{_esc(address)}">Copy</button>'
            )
        else:
            address_cell = "—"
        rows.append(
            "<tr>"
            f"<td><code>{_esc(name)}</code></td>"
            f"<td>{_esc(words)}</td>"
            f"<td>{address_cell}</td>"
            "<td>"
            f'<form method="post" action="/tools/test-place">'
            + _token_field()
            + f'<input type="hidden" name="name" value="{_esc(name)}">'
            + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
            + f'<input type="hidden" name="on" value="'
            + ("off" if live else "on")
            + '">'
            + ('<button type="submit">On</button>' if live else '<button type="submit">Off</button>')
            + "</form></td></tr>"
        )
    return (
        "<table><thead><tr><th>Name</th><th>What it does</th>"
        "<th>Address</th><th></th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
    )


def _tier_gone(tier: str = ""):
    """404 for the developer tier in the consumer build."""
    if CONSUMER_BUILD and tier == "developer":
        return _gone()
    return None


def _frame(title: str, tier: str, tab: str, top_status: str, alert: str, body: str, selected: str = "") -> str:
    """The page frame: top bar, tabs, developer line, strip, body."""
    tierq = _tier_query(tier)
    tabs = (
        '<nav class="tabs">'
        f'<a href="/{tierq}">Runs</a> '
        f'<a href="/limits{tierq}">Limits</a> '
        f'<a href="/tools{tierq}">Tools</a></nav>'
    )
    copy_script = (
        "<script>"
        "document.querySelectorAll('button.copy').forEach(function(btn){"
        "btn.addEventListener('click',function(){"
        "var text=btn.getAttribute('data-copy')||'';"
        "if(navigator.clipboard){navigator.clipboard.writeText(text);}"
        "var old=btn.textContent;btn.textContent='Copied';"
        "setTimeout(function(){btn.textContent=old;},2000);});});"
        "</script>"
    )
    if CONSUMER_BUILD:
        copy_script = (
            "<script>"
            "document.querySelectorAll('button.copy').forEach(function(btn){"
            "btn.addEventListener('click',function(){"
            "var text=btn.getAttribute('data-copy')||'';"
            "if(navigator.clipboard){navigator.clipboard.writeText(text);}"
            "var old=btn.textContent;btn.textContent='Copied';"
            "setTimeout(function(){btn.textContent=old;},2000);});});"
            "</script>"
        )
        return "<html><head><title>Iris</title>" + _STYLE + "</head><body>" + body + copy_script + "</body></html>"
    developer = f'<p class="gray">{_esc(DEVELOPER_LINE)}</p>'
    footer = f'<p class="gray">{_esc(FOOTER_LINE.format(version=_version()))}</p>'
    paused = selected and _selected_state(selected) == "PAUSED"
    verify_disabled = "" if selected else " disabled"
    verify_tip = VERIFY_TOOLTIP if selected else PICK_FIRST_TOOLTIP
    pause_tip = (RESUME_TOOLTIP if paused else PAUSE_TOOLTIP) if selected else PICK_FIRST_TOOLTIP
    pause_word = "Resume" if paused else "Pause"
    top = (
        '<div class="topbar"><p><strong>Iris</strong> '
        '<span class="gray">Developer</span></p>'
        f'<p class="status">{_esc(top_status)} <span class="gray" title="' + _esc(COST_TOOLTIP) + '">(cost)</span></p>'
        f'<form method="post" action="/runs/{_esc(selected)}/verify{tierq}">'
        + _token_field()
        + f'What was checked: <input name="read_back"> '
        + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
        + f'<button type="submit" title="{_esc(verify_tip)}"{verify_disabled}>'
        "Verify</button></form>"
        f'<form method="post" action="/runs/{_esc(selected)}/pause{tierq}">'
        + _token_field()
        + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
        + (f'<input type="hidden" name="selected" value="{_esc(selected)}">' if selected else "")
        + f'<button type="submit" title="{_esc(pause_tip)}"{verify_disabled}>'
        f"{pause_word}</button></form>"
        '<form method="get" action="/controls/emergency-stop">'
        + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
        + f'<button type="submit" class="estop" title="{_esc(EMERGENCY_TOOLTIP)}">'
        "Emergency stop</button></form></div>"
    )
    return (
        "<html><head><title>Iris · Developer</title>"
        + (('<meta http-equiv="refresh" content="1">') if tab == "runs" else "")
        + _STYLE
        + "</head><body>"
        + top
        + tabs
        + developer
        + alert
        + body
        + footer
        + copy_script
        + "</body></html>"
    )


def _runs_list(runs, tier: str, show: str) -> str:
    """The Run list: one row per Run, newest first."""
    simple = _is_simple(tier)
    advanced = tier == "advanced"
    tierq = _tier_query(tier)
    filter_query = f"?tier={_esc(tier)}&" if tier else "?"
    if CONSUMER_BUILD:
        head = "<h2>Runs</h2>"
    else:
        head = (
            "<h2>Runs</h2>"
            '<p><a href="/tools/save-journal">Save a copy of the journal'
            "</a></p>"
            '<p class="gray">The file lists what each Run did and what '
            "Iris found. It holds no message text and no keys.</p>"
        )
    head += (
        "<p>Show: "
        f'<a href="{filter_query}show=all">All</a> '
        f'<a href="{filter_query}show=running">Running</a> '
        f'<a href="{filter_query}show=problems" title="Runs where a claim '
        'is Incorrect or Unverified.">Problems</a></p>'
    )
    if not runs:
        empty = "<p>No Runs yet.</p>"
        if CONSUMER_BUILD:
            empty += (
                "<p>To try Iris now: "
                '<form method="post" action="/tools/run-demo">'
                + _token_field()
                + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
                + '<button type="submit">Run the demo</button></form></p>'
                "<p>To watch your own agent, give it this address: "
                f"<code>http://127.0.0.1:{SPOT}</code> "
                '<button type="button" class="copy" '
                f'data-copy="http://127.0.0.1:{SPOT}">Copy</button></p>'
                "<p>Paste it where your agent asks for the address of "
                "its AI service.</p>"
            )
        else:
            empty += (
                "<p>Start the demo agent on the Tools tab, or give your "
                "agent this address: "
                f"<code>http://127.0.0.1:{SPOT}</code> "
                '<button type="button" class="copy" '
                f'data-copy="http://127.0.0.1:{SPOT}">Copy</button></p>'
                "<p>It works with any agent that lets you set the address "
                "of its AI service.</p>"
            )
        return head + empty
    rows = []
    for run in runs:
        tid = run["trace_id"]
        if simple:
            rows.append(
                "<tr>"
                f'<td><a href="/runs/{_esc(tid)}{tierq}" '
                f'title="{_esc(RUN_TOOLTIP)}">{_esc(run["label"])}</a></td>'
                f"<td>{_esc(run['started'])}</td>"
                f'<td><span title="{_esc(_status_tip(run["state"]))}">'
                f"{_esc(run['state_word'])}</span></td>"
                f"<td>{_verdict_cell(run['verdict'])}</td>"
                f"<td>{_money(run['cost'])}</td>"
                "</tr>"
            )
        elif advanced:
            rows.append(
                "<tr>"
                f'<td><a href="/runs/{_esc(tid)}{tierq}" '
                f'title="{_esc(RUN_TOOLTIP)}">'
                f"{_esc(run['label'])}</a></td>"
                f"<td>{_esc(run['started'])}</td>"
                f'<td><span title="{_esc(_status_tip(run["state"]))}">'
                f"{_esc(run['state_word'])}</span></td>"
                f"<td>{_verdict_cell(run['verdict'])}</td>"
                f'<td class="num" title="{_esc(CALLS_TOOLTIP)}">'
                f"{run['calls']}</td>"
                f'<td title="{_esc(WENT_TO_TOOLTIP)}">'
                f"{_went_to_cell(run['call_rows'])}</td>"
                f"<td>{_money(run['cost'])}</td>"
                "</tr>"
            )
        else:
            rows.append(
                "<tr>"
                f'<td><a href="/runs/{_esc(tid)}{tierq}" '
                f'title="{_esc(RUN_TOOLTIP)}">'
                f"{_esc(run['label'])}</a></td>"
                f'<td><span title="{_esc(_status_tip(run["state"]))}">'
                f"{_esc(run['state_word'])}</span></td>"
                f"<td>{_verdict_cell(run['verdict'])}</td>"
                f'<td class="num" title="{_esc(CALLS_TOOLTIP)}">'
                f"{run['calls']}</td>"
                f"<td>{_money(run['cost'])}</td>"
                "</tr>"
            )
    if simple:
        head_row = (
            "<tr>"
            f'<th title="{_esc(RUN_TOOLTIP)}">Run</th>'
            f'<th title="{_esc(STARTED_TOOLTIP)}">Started</th>'
            f'<th title="{_esc(STATUS_TOOLTIP)}">Status</th>'
            f'<th title="{_esc(VERDICT_TOOLTIP)}">Verdict</th>'
            f'<th title="{_esc(COST_TOOLTIP)}">Cost</th>'
            "</tr>"
        )
    elif advanced:
        head_row = (
            "<tr>"
            f'<th title="{_esc(RUN_TOOLTIP)}">Run</th>'
            f'<th title="{_esc(STARTED_TOOLTIP)}">Started</th>'
            f'<th title="{_esc(STATUS_TOOLTIP)}">Status</th>'
            f'<th title="{_esc(VERDICT_TOOLTIP)}">Verdict</th>'
            f'<th title="{_esc(CALLS_TOOLTIP)}">Calls</th>'
            f'<th title="{_esc(WENT_TO_TOOLTIP)}">Went to</th>'
            f'<th title="{_esc(COST_TOOLTIP)}">Cost</th>'
            "</tr>"
        )
    else:
        head_row = (
            "<tr>"
            f'<th title="{_esc(RUN_TOOLTIP)}">Run</th>'
            f'<th title="{_esc(STATUS_TOOLTIP)}">Status</th>'
            f'<th title="{_esc(VERDICT_TOOLTIP)}">Verdict</th>'
            f'<th title="{_esc(CALLS_TOOLTIP)}">Calls</th>'
            f'<th title="{_esc(COST_TOOLTIP)}">Cost</th>'
            "</tr>"
        )
    return head + "<table><thead>" + head_row + "</thead><tbody>" + "".join(rows) + "</tbody></table>"


def _run_detail_body(trace_id: str, tier: str, state, request) -> str:
    """The Run detail: header, summary, claim list, and maybe tabs."""
    try:
        rows = _rows_for(trace_id)
    except Exception:
        rows = []
    if not rows:
        tierq = _tier_query(tier)
        return f'<p>No such Run.</p><p><a href="/{tierq}">Back to runs</a></p>'
    run_state = states_module.run_state(rows)
    try:
        claims = _claims_for(trace_id)
    except Exception:
        claims = []
    call_rows = [row for row in rows if _is_call_row(row)]
    verdict = _run_verdict(trace_id, rows)
    state_word = states_module.status_word(run_state)
    label = _run_label(trace_id, rows)
    summary = _summary_for(state_word, verdict, claims, _stopped_by_button(rows))
    tierq = _tier_query(tier)
    try:
        summary_cost = api_module.summarize_costs(rows)["cost"]
    except Exception:
        summary_cost = None
    parts = [f"<h2>{_esc(label)}</h2>", f"<p>{_esc(state_word)}</p>"]
    if not CONSUMER_BUILD:
        facts = (
            f"Started {_esc(_started_word(rows[0].get('created_at', '')))}"
            f" · Lasted {_length_word(rows)}"
            f" · {len(call_rows)} calls"
            f" · Cost {_money(summary_cost)}"
        )
        parts.append(f"<p>{facts}</p>")
    else:
        parts.append(f"<p>Started {_esc(_started_word(rows[0].get('created_at', '')))}</p>")
    parts.append(f"<p>{_esc(summary)}</p>")
    simple = _is_simple(tier)
    if simple:
        parts.append("<h3>What the agent said</h3>")
        parts.append(_claims_table(claims, expanded=False))
    else:
        parts.append("<h3>Claims</h3>")
        parts.append(_claims_table(claims, expanded=not CONSUMER_BUILD))
        parts.append("<h3>Calls</h3>")
        parts.append("<p>Where the calls went. " + _went_to(call_rows) + "</p>")
        parts.append(_calls_table(call_rows))
        parts.append("<h3>Why</h3>")
        parts.append(_why_block(claims, verdict, stopped=(state_word == "Stopped")))
        if any(row.get("outcome") == "allowed" and row.get("status") == "unknown" for row in call_rows):
            parts.append("<p>This call went out and no answer came back. Check the result before trying it again.</p>")
        parts.append("<h3>Cost</h3>")
        parts.append(_cost_block(call_rows, summary_cost))
    if state is not None and state.daily_limit is not None:
        unpriced = []
        for row in call_rows:
            if row.get("outcome") == "blocked" and (row.get("reason") or "").startswith("unpriceable"):
                dest = row.get("dest_host") or ""
                if dest and dest not in unpriced:
                    unpriced.append(dest)
        for place in unpriced:
            if state.is_allowed_place(place):
                continue
            parts.append(
                "<p>" + _esc(STRIP_BLOCKED.format(place=place)) + "</p>"
                '<form method="post" action="/settings/allow-place">'
                + _token_field()
                + f'<input type="hidden" name="dest" value="{_esc(place)}">'
                + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
                + f'<button type="submit">Allow {_esc(place)}</button>'
                "</form>"
            )
    if _is_demo(rows):
        parts.append(
            "<p>That was the demo. It never left this computer. To watch "
            "your own agent, give it this address: "
            f"<code>http://127.0.0.1:{SPOT}</code> "
            '<button type="button" class="copy" '
            f'data-copy="http://127.0.0.1:{SPOT}">Copy</button></p>'
            "<p>Paste it where your agent asks for the address of its "
            "AI service.</p>"
        )
    live, _why = states_module.pause_button_live(run_state)
    if not CONSUMER_BUILD:
        if live:
            parts.append(
                f'<form method="post" action="/runs/{_esc(trace_id)}/pause{tierq}">'
                + _token_field()
                + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
                + '<button type="submit">Pause this Run</button></form>'
                "<p>Pressing Pause stops this run unless a human verifies "
                "everything is fine.</p>"
            )
        else:
            parts.append(f"<p>{_esc(_why)}</p>")
        if run_state in ("PAUSED", "REDIRECTED"):
            parts.append(
                "<h2>Verify this Run</h2>"
                "<p>What did you check? Type it in plain words, then press "
                "Verify. Only a fresh Verify after the pause or redirect "
                "lets the Run go again.</p>"
                f'<form method="post" action="/runs/{_esc(trace_id)}/verify{tierq}">'
                + _token_field()
                + 'What was checked: <input name="read_back"> '
                + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
                + '<button type="submit">Verify</button></form>'
            )
        if not simple and (live or run_state == "REDIRECTED"):
            parts.append(
                "<h2>Send this Run somewhere else</h2>"
                "<p>Send this Run to a different safe destination.</p>"
                f'<form method="post" action="/runs/{_esc(trace_id)}/redirect{tierq}">'
                + _token_field()
                + 'New destination: <input name="new_dest"> '
                + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
                + '<button type="submit">Send them there</button></form>'
            )
    else:
        parts.append("<p>To check or pause this Run, use the buttons at the top.</p>")
    parts.append(f'<p><a href="/{tierq}">Back to runs</a></p>')
    return "".join(parts)


@app.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    run: str = "",
    dest: str = "",
    verdict: str = "",
    blocked: str = "",
    show: str = "all",
    tier: str = "",
    dismiss: str = "",
):
    """The Runs tab. GET only: looking changes nothing."""
    refused = _refused_request(request)
    if refused is not None:
        return refused
    gone = _tier_gone(tier)
    if gone is not None:
        return gone
    clean = show if show in ("all", "running", "problems") else "all"
    runs = _collect_runs(show=clean, run=run, dest=dest, verdict=verdict, blocked=blocked)[:100]
    state = _state_of(request)
    top = _running_sentence(runs, state)
    alert = _alert_strip(runs, state, tier, selected="", dismiss=dismiss)
    body = _runs_list(runs, tier, clean)
    return _frame("Runs", tier, "runs", top, alert, body)


@app.get("/runs/{trace_id}", response_class=HTMLResponse)
def run_detail(trace_id: str, tier: str = "", request=None):
    """One Run: the claim list, the calls, why, and cost.

    Simple shows the claim list only. Anything else shows all four
    sections. No tier means show everything.
    """
    if request is not None:
        refused = _refused_request(request)
        if refused is not None:
            return refused
    gone = _tier_gone(tier)
    if gone is not None:
        return gone
    state = _state_of(request) if request is not None else None
    body = _run_detail_body(trace_id, tier, state, request)
    if body.startswith("<p>No such Run.</p>"):
        return HTMLResponse("<html><body>" + body + "</body></html>", status_code=404)
    if CONSUMER_BUILD:
        return _frame("Run", tier, "runs", "", "", body, selected=trace_id)
    runs = _collect_runs()
    top = _running_sentence(runs, state)
    alert = _alert_strip(runs, state, tier, selected=trace_id, dismiss="")
    return _frame("Run", tier, "runs", top, alert, body, selected=trace_id)


@app.get("/limits", response_class=HTMLResponse)
def limits_page(request: Request, tier: str = ""):
    """The Limits tab. GET only: looking changes nothing."""
    refused = _refused_request(request)
    if refused is not None:
        return refused
    gone = _dev_only(request, tier) or _tier_gone(tier)
    if gone is not None:
        return gone
    state = _state_of(request)
    runs = _collect_runs()
    top = _running_sentence(runs, state)
    alert = _alert_strip(runs, state, tier, selected="", dismiss="")
    return _frame("Limits", tier, "limits", top, alert, _limits_body(state, tier))


@app.get("/tools", response_class=HTMLResponse)
def tools_page(request: Request, tier: str = ""):
    """The Tools tab. GET only: looking changes nothing."""
    refused = _refused_request(request)
    if refused is not None:
        return refused
    gone = _dev_only(request, tier) or _tier_gone(tier)
    if gone is not None:
        return gone
    state = _state_of(request)
    runs = _collect_runs()
    top = _running_sentence(runs, state)
    alert = _alert_strip(runs, state, tier, selected="", dismiss="")
    return _frame("Tools", tier, "tools", top, alert, _tools_body(state, tier))


@app.post("/settings/spend-cap")
def cap_button(request: Request, dest: str = Form(""), dollars: str = Form(""), token: str = Form("")):
    """The cap form: calls the plain human-only setter, nothing else.

    Dev only, loopback only. Same shape as the Pause button. A refused
    value changes nothing and says so on its own page.
    """
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _dev_only(request)
    if gone is not None:
        return gone
    state = _state_of(request)
    if state is None:
        return HTMLResponse(
            "<html><body><p>Panel is watching only: start it beside "
            "a live proxy to set a cap.</p>"
            '<p><a href="/">Back to runs</a></p></body></html>',
            status_code=503,
        )
    if state.set_cap(dest, dollars):
        return RedirectResponse("/", status_code=303)
    return HTMLResponse(
        "<html><body><p>That cap was refused. Use a destination label "
        "Iris already allows, like 127.0.0.1:18080, not a web address, "
        "and a plain dollar number above zero.</p>"
        '<p><a href="/">Back to runs</a></p></body></html>',
        status_code=400,
    )


@app.post("/settings/block-network")
def block_network_button(request: Request, dest: str = Form(""), token: str = Form("")):
    """The block form: calls the plain human-only setter, nothing else.

    Dev only, loopback only. Same shape as the Pause button. A refused
    destination changes nothing and says so on its own page.
    """
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _dev_only(request)
    if gone is not None:
        return gone
    state = _state_of(request)
    if state is None:
        return HTMLResponse(
            "<html><body><p>Panel is watching only: start it beside "
            "a live proxy to block a network.</p>"
            '<p><a href="/">Back to runs</a></p></body></html>',
            status_code=503,
        )
    if state.set_override(dest):
        return RedirectResponse("/", status_code=303)
    return HTMLResponse(
        "<html><body><p>That block was refused. Use a destination "
        "label Iris already allows, like 127.0.0.1:18080, not a web "
        "address.</p>"
        '<p><a href="/">Back to runs</a></p></body></html>',
        status_code=400,
    )


@app.post("/settings/relay-timeout")
def relay_timeout_button(request: Request, seconds: str = Form(""), token: str = Form("")):
    """The cutoff form: calls the plain human-only setter, nothing else.

    The page no longer links it, but the setter stays for the API and
    the tests. Dev only, loopback only. A refused value changes
    nothing and says so on its own page.
    """
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _dev_only(request)
    if gone is not None:
        return gone
    state = _state_of(request)
    if state is None:
        return _watch_only(request)
    if state.set_relay_timeout(seconds):
        return RedirectResponse("/", status_code=303)
    return HTMLResponse(
        "<html><body><p>That cutoff was refused. Use 5 to 3600 "
        "seconds, a plain number.</p>"
        '<p><a href="/">Back to runs</a></p></body></html>',
        status_code=400,
    )


@app.get("/controls/emergency-stop", response_class=HTMLResponse)
def emergency_stop_confirm(request: Request, tier: str = ""):
    """The turn-off page: looking changes nothing.

    Dev only, loopback only. GET only shows the page. The stop itself
    happens on POST, so no link or refresh can stop everything by
    accident.
    """
    refused = _refused_request(request)
    if refused is not None:
        return refused
    gone = _dev_only(request, tier) or _tier_gone(tier)
    if gone is not None:
        return gone
    tierq = _tier_query(tier)
    if _state_of(request) is None:
        return HTMLResponse(
            "<html><body><p>Panel is watching only: start it beside "
            "a live proxy to stop everything.</p>"
            f'<p><a href="/{tierq}">Back to runs</a></p></body></html>',
            status_code=503,
        )
    return HTMLResponse(
        "<html><head><title>Let agents work again?</title>" + _STYLE + "</head><body>"
        "<h1>Let agents work again?</h1>"
        "<p>Agents that use Iris will be able to make calls again. Runs "
        "that were stopped stay stopped.</p>"
        '<form method="post" action="/controls/emergency-stop">'
        + _token_field()
        + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
        + '<button type="submit" name="keep" value="1">Keep it on'
        "</button> "
        '<button type="submit" name="off" value="1">'
        "Let agents work again</button></form>"
        f'<p><a href="/{tierq}">Back to runs</a></p>'
        "</body></html>"
    )


@app.post("/controls/emergency-stop")
def emergency_stop_execute(request: Request, tier: str = "", token: str = Form(""), keep: str = Form("")):
    """The stop button: calls the plain human-only setter, nothing else.

    Dev only, loopback only. Same shape as the Pause button, with one
    difference: the human already confirmed on the GET page. Keep it
    on changes nothing and leaves the stop in place.
    """
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _dev_only(request, tier) or _tier_gone(tier)
    if gone is not None:
        return gone
    tierq = _tier_query(tier)
    state = _state_of(request)
    if state is None:
        return HTMLResponse(
            "<html><body><p>Panel is watching only: start it beside "
            "a live proxy to stop everything.</p>"
            f'<p><a href="/{tierq}">Back to runs</a></p></body></html>',
            status_code=503,
        )
    # A direct call leaves the Form default in place, and that marker
    # object is always truthy. Only a real "keep it on" word from the
    # turn-off page keeps the stop in place. Anything else stops.
    keep_word = keep if isinstance(keep, str) else ""
    if keep_word:
        return RedirectResponse(_local_target("/" + tierq), status_code=303)
    state.red_button()
    return RedirectResponse(_local_target("/" + tierq), status_code=303)


@app.get("/map", response_class=HTMLResponse)
def swarm_map(request: Request, tier: str = ""):
    """The swarm map: one inline SVG, zero JavaScript.

    Dev only, loopback only. A read of the journal, nothing more:
    the latest 20 Runs, one node per Run, one node per destination.
    The tier only rides the back link home.
    """
    refused = _refused_request(request)
    if refused is not None:
        return refused
    gone = _dev_only(request, tier) or _tier_gone(tier)
    if gone is not None:
        return gone
    summaries = api_module.list_traces(limit=20)["traces"]
    traces = [{"trace_id": s["trace_id"], "rows": _rows_for(s["trace_id"])} for s in summaries]
    built = map_module.build_map(traces)
    return HTMLResponse(
        "<html><head><title>Swarm map, dev only</title>" + _STYLE + "</head><body>"
        "<h1>Swarm map</h1>"
        "<p>The map below is showing the latest 20 Runs. Click a Run "
        "to open it. Click a destination to filter the run list to "
        "it.</p>" + map_module.to_svg(built) + f'<p><a href="/{_tier_query(tier)}">Back to runs</a></p>'
        "</body></html>"
    )


@app.post("/settings/limit")
def limit_button(request: Request, daily: str = Form(""), tier: str = Form(""), token: str = Form("")):
    """Save the daily limit. One page, no confirmation beyond saving."""
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _dev_only(request, tier) or _tier_gone(tier)
    if gone is not None:
        return gone
    state = _state_of(request)
    if state is None:
        return _watch_only(request, tier)
    text = (daily or "").strip()
    if not text or text.lower() in ("no limit", "none", "0", "$0", "$0.00"):
        state.set_daily_limit(None)
    else:
        cleaned = text.lstrip("$").strip()
        try:
            state.set_daily_limit(float(cleaned))
        except (TypeError, ValueError):
            return HTMLResponse(
                "<html><body><p>That limit was refused. Use a plain "
                "dollar number above zero, or clear it for no limit."
                "</p>"
                f'<p><a href="/limits{_tier_query(tier)}">Back to limits'
                "</a></p></body></html>",
                status_code=400,
            )
    return RedirectResponse(_local_target("/limits" + _tier_query(tier)), status_code=303)


@app.post("/settings/unblock-network")
def unblock_network_button(request: Request, dest: str = Form(""), tier: str = Form(""), token: str = Form("")):
    """Let agents reach one blocked place again. Human only."""
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _dev_only(request, tier) or _tier_gone(tier)
    if gone is not None:
        return gone
    state = _state_of(request)
    if state is None:
        return _watch_only(request, tier)
    state.clear_override(dest or "")
    return RedirectResponse(_local_target("/limits" + _tier_query(tier)), status_code=303)


def _start_test_place(name: str) -> bool:
    """Start one pretend place on this computer. Nothing leaves it."""
    import http.server
    import time as _time

    if name not in [place for place, _words in _TEST_PLACES]:
        return False
    if name in _TEST_PLACE_SERVERS:
        return True

    class _Handler(http.server.BaseHTTPRequestHandler):
        def _answer(self):
            if name == "slow":
                _time.sleep(5)
            if name == "fails":
                body = b"refused by the test place\n"
                self.send_response(500)
            elif name == "quiet":
                _time.sleep(3600)
                return
            else:
                body = b"answered by the test place\n"
                self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_GET(self):
            self._answer()

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            try:
                self.rfile.read(length)
            except Exception:
                pass
            self._answer()

        def log_message(self, *args):
            pass

    try:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", _test_place_port(name)), _Handler)
    except OSError:
        return False
    thread = threading.Thread(target=server.serve_forever, daemon=True, name=f"iris-test-place-{name}")
    thread.start()
    _TEST_PLACE_SERVERS[name] = (server, thread)
    return True


def _stop_test_place(name: str) -> bool:
    """Stop one pretend place. Calls to it fail after this."""
    entry = _TEST_PLACE_SERVERS.pop(name, None)
    if entry is None:
        return True
    server, thread = entry
    try:
        server.shutdown()
    except Exception:
        pass
    try:
        server.server_close()
    except Exception:
        pass
    thread.join(timeout=10.0)
    return True


def _add_sample_runs(state) -> int:
    """Add three made-up Runs: Correct, Incorrect, Unverified.

    Never real: every row carries the sample marker, the Runs cost
    $0.00 on loopback, and the journal save leaves them out unless
    the human ticks the box.
    """
    import uuid

    verdicts = [("Correct", "success"), ("Incorrect", "failure"), ("Unverified", "unknown")]
    made = 0
    for number, (verdict, status) in enumerate(verdicts, start=1):
        trace_id = "sample-" + uuid.uuid4().hex[:12]
        db_module.log_attempt(
            state.conn,
            trace_id=trace_id,
            task_number=1,
            attempt=1,
            status="success",
            outcome="allowed",
            dest_host="127.0.0.1",
            endpoint="/",
            method="GET",
            bytes_in=9,
            bytes_out=20,
            latency_seconds=0.001,
        )
        key = f"verify call sample:{number}"
        state._control_row(trace_id, "VERIFY", "", "", "unknown", "verified", key, "verified")
        state._control_row(trace_id, "VERIFY", "", "", status, "verified", f"verify {verdict}", "verified")
        import datetime

        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        db_module.save_claim(
            state.conn,
            trace_id,
            f"Sample claim {number} (made up)",
            verdict,
            "sample data",
            "Made up for the demo screens.",
            0.0,
            now,
        )
        made += 1
    return made


def _remove_sample_runs(state) -> int:
    """Remove all sample Runs. Real Runs are never touched."""
    traces = [
        row[0]
        for row in state.conn.execute(
            "SELECT DISTINCT trace_id FROM attempts WHERE reason LIKE 'verify call sample%'"
        ).fetchall()
    ]
    for trace_id in traces:
        state.conn.execute("DELETE FROM attempts WHERE trace_id = ?", (trace_id,))
        state.conn.execute("DELETE FROM claims WHERE trace_id = ?", (trace_id,))
    state.conn.commit()
    return len(traces)


@app.post("/tools/run-demo")
def run_demo_button(request: Request, tier: str = Form(""), token: str = Form("")):
    """Start the demo agent. It runs on this computer. Costs $0.00."""
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _dev_only(request, tier) or _tier_gone(tier)
    if gone is not None:
        return gone
    state = _state_of(request)
    if state is None:
        return _watch_only(request, tier)
    from appmode import demo as demo_module

    if demo_module.demo_running():
        return HTMLResponse(
            "<html><body><p>The demo is already running. Wait for it to finish, then look at its Run.</p>"
            f'<p><a href="/{_tier_query(tier)}">Back to runs</a></p></body></html>',
            status_code=409,
        )
    folder = os.path.dirname(os.path.abspath(api_module.DB_PATH))
    notebook = os.path.join(folder or ".", "demo-notebook.json")
    try:
        demo_module.ensure_folder(notebook)
    except OSError as exc:
        return HTMLResponse(
            "<html><body><p>Iris could not start the demo: the folder for its notebook "
            f"could not be made ({_esc(exc)}). Make the folder writable, then try again.</p>"
            f'<p><a href="/{_tier_query(tier)}">Back to runs</a></p></body></html>',
            status_code=500,
        )
    thread = threading.Thread(
        target=demo_module.run_demo, args=(state, notebook), kwargs={"interval_seconds": 2.0}, daemon=True, name="iris-demo"
    )
    thread.start()
    return RedirectResponse(_local_target("/" + _tier_query(tier)), status_code=303)


@app.post("/tools/test-place")
def test_place_button(request: Request, name: str = Form(""), on: str = Form(""), tier: str = Form(""), token: str = Form("")):
    """Flip one pretend place on or off. Loopback only."""
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _dev_only(request, tier) or _tier_gone(tier)
    if gone is not None:
        return gone
    if on == "on":
        _start_test_place(name)
    else:
        _stop_test_place(name)
    return RedirectResponse(_local_target("/tools" + _tier_query(tier)), status_code=303)


@app.post("/tools/samples")
def samples_button(request: Request, action: str = Form(""), tier: str = Form(""), token: str = Form("")):
    """Add or remove the made-up sample Runs."""
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _dev_only(request, tier) or _tier_gone(tier)
    if gone is not None:
        return gone
    state = _state_of(request)
    if state is None:
        return _watch_only(request, tier)
    if action == "add":
        _add_sample_runs(state)
    elif action == "remove":
        _remove_sample_runs(state)
    return RedirectResponse(_local_target("/tools" + _tier_query(tier)), status_code=303)


@app.post("/tools/log-detail")
def log_detail_button(request: Request, level: str = Form(""), tier: str = Form(""), token: str = Form("")):
    """Set how much the log says. Never message text or keys."""
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _dev_only(request, tier) or _tier_gone(tier)
    if gone is not None:
        return gone
    state = _state_of(request)
    if state is None:
        return _watch_only(request, tier)
    if level in ("warnings", "normal", "everything"):
        db_module.set_setting(state.conn, "log_detail", level)
    return RedirectResponse(_local_target("/tools" + _tier_query(tier)), status_code=303)


@app.post("/tools/reload-settings")
def reload_settings_button(request: Request, tier: str = Form(""), token: str = Form("")):
    """Reload the settings file. A new spot needs a restart."""
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _dev_only(request, tier) or _tier_gone(tier)
    if gone is not None:
        return gone
    state = _state_of(request)
    if state is None:
        return _watch_only(request, tier)
    filed = _settings_file_values()
    if "daily_limit" in filed:
        try:
            state.set_daily_limit(float(filed["daily_limit"]))
        except (TypeError, ValueError):
            pass
    if filed.get("log_detail") in ("warnings", "normal", "everything"):
        db_module.set_setting(state.conn, "log_detail", filed["log_detail"])
    if filed.get("journal_keep") in ("30 days", "1 year", "Until I delete them"):
        db_module.set_setting(state.conn, "journal_keep", filed["journal_keep"])
    return HTMLResponse(
        "<html><body><p>Reloaded. A new spot for Iris needs a restart."
        "</p>"
        f'<p><a href="/tools{_tier_query(tier)}">Back to tools</a></p>'
        "</body></html>"
    )


@app.get("/tools/save-journal")
def save_journal(request: Request, include: str = ""):
    """Download the journal. No message text, no keys, ever."""
    refused = _refused_request(request)
    if refused is not None:
        return refused
    gone = _dev_only(request)
    if gone is not None:
        return gone
    import datetime
    import json as _json

    day = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    runs = []
    for run in _collect_runs():
        if _is_sample(run["rows"]) and include != "1":
            continue
        runs.append(
            {
                "run": run["label"],
                "trace_id": run["trace_id"],
                "started": run["started"],
                "status": run["state_word"],
                "verdict": run["verdict"],
                "cost": run["cost"],
                "claims": [
                    {
                        "claim": claim.get("claim", ""),
                        "verdict": claim.get("verdict", ""),
                        "looked_at": claim.get("looked_at", ""),
                        "found": claim.get("found", ""),
                    }
                    for claim in run["claims"]
                ],
                "calls": [
                    {
                        "time": row.get("created_at", ""),
                        "kind": ("Tunnel" if row.get("method") == "CONNECT" else (row.get("method") or "")),
                        "place": row.get("dest_host") or "",
                        "path": ("" if row.get("method") == "CONNECT" else (row.get("endpoint") or "")),
                        "sent": row.get("bytes_in") or 0,
                        "received": row.get("bytes_out") or 0,
                        "took": row.get("latency_seconds") or 0,
                        "outcome": _outcome_cell(row),
                    }
                    for row in run["call_rows"]
                ],
            }
        )
    body = _json.dumps({"journal": runs, "as_of": day}, indent=2)
    return HTMLResponse(
        content=body,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="iris-journal-{day}"'},
    )


# The shared consumer routes go on LAST, after every dev route above.
# Starlette matches routes in registration order, first match wins:
# including the consumer router at the top let its GET / and
# GET /runs/{trace_id} shadow the dev variants, so the dev Runs list
# lost its Save-journal link and the dev detail lost its Pause form.
# Dev routes first, shared routes after; the consumer app is untouched
# (it builds its own app from the consumer router alone).
app.include_router(dashboard_module.consumer_router)

# The shared routes call dashboard._tier_gone, which 404s the
# developer tier unconditionally. In the dev app the developer tier
# is a real tier, so point the shared routes at the dev tier check
# instead: it 404s only in the consumer build (CONSUMER_BUILD).
# The consumer app never imports this module, so its own _tier_gone
# (unconditional 404) stays in force there.
dashboard_module._tier_gone = _tier_gone


def serve_dev(host: str = "127.0.0.1", panel_port: int = 8000, proxy_port: int = 8888, db_path=None):
    """Start the watched proxy and the dev panel in one local process.

    Both listen on loopback only. The panel reads the same journal file
    the proxy writes, and the buttons call the seams with the same
    live proxy state, so what the panel shows is what Iris enforces.
    The dev build keeps every route: nothing is hidden here.
    """
    import uvicorn

    db_path = db_path or api_module.DB_PATH
    api_module.DB_PATH = db_path
    proxy = proxy_module.serve(host, proxy_port, db_path)
    threading.Thread(target=proxy.serve_forever, daemon=True).start()
    app.state.proxy_state = proxy.state
    install_identity(panel_port)
    set_consumer_build(False)
    print(f"iris proxy listening on {host}:{proxy_port} db={db_path}")
    print(f"dev panel at http://{host}:{panel_port}/ (dev panel, this computer only)")
    uvicorn.run(app, host=host, port=panel_port)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--proxy-port", type=int, default=8888)
    parser.add_argument("--db", default=None)
    args = parser.parse_args(argv)
    serve_dev(args.host, args.port, args.proxy_port, args.db)


if __name__ == "__main__":
    main()
