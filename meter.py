"""Core spend meter: what a call costs, in dollars or Unverified.

Stdlib only. The proxy enforces caps against this table; the
dashboard reports from it. A control row is not spend. A nonzero
recorded cost always wins. Anything else stays Unverified, never
guessed. api.py re-exports these names for its readers.

"""  # Price table: USD per forwarded request, keyed by destination host

# (port stripped before lookup). Loopback is $0.00 because that traffic
# never leaves the machine: no external API is called, so nothing can be
# billed. Blocked, rate_limited, paused, redirected, stopped, and
# verified attempts always cost $0.00: none of them forward, so nothing
# can be billed. A warned row carries its cumulative total instead: it
# reports what was spent, it is not new spend. A nonzero cost
# already recorded in the database (real API-reported usage) always wins
# over this table. Any other destination is unknown: no price is guessed.
# Add a row here only from a published vendor price page, and note the
# source.
PRICE_PER_REQUEST = {
    "127.0.0.1": 0.0,
    "localhost": 0.0,
    "::1": 0.0,
}


# Methods a control row journals under. Control rows are notes, not
# requests: a cap set or lift, an approval, a Verify check, a retry
# decision. They carry no usage, so they cost $0.00 even when their
# destination has a price.
_CONTROL_METHODS = ("CAP", "APPROVE", "VERIFY", "RETRY")


def attempt_cost(row) -> float | None:
    """USD for one attempt row, or None when the price is unknown.

    A control row is not spend. A cap warn row carries the total
    already spent as a note, and a cap set, approval, Verify, or
    retry row is a decision being saved, not a request. Their
    recorded or looked-up price must not count as new spend.
    """
    if row["outcome"] in ("blocked", "rate_limited", "paused", "redirected", "stopped", "verified", "warned"):
        return 0.0
    method = row["method"] if "method" in row.keys() else None
    if method in _CONTROL_METHODS:
        return 0.0
    if row["cost_dollars"]:
        return row["cost_dollars"]
    dest = row["dest_host"]
    if dest in PRICE_PER_REQUEST:
        return PRICE_PER_REQUEST[dest]
    host, _, port = dest.rpartition(":")
    if port.isdigit() and host and host in PRICE_PER_REQUEST:
        return PRICE_PER_REQUEST[host]
    return None


def _money(value) -> str:
    return "unknown" if value is None else f"${value:.2f}"


def summarize_costs(attempts) -> dict:
    """Cost rollup over attempt rows: total, wasted share, unknown dests.

    Wasted = the priced share of attempts that were blocked, rate_limited,
    or did not succeed. Totals stay None while any part is unpriced.
    """
    total = 0.0
    wasted = 0.0
    wasted_unknown = False
    unknown_dests = set()
    for a in attempts:
        bad = a["outcome"] != "allowed" or a["status"] != "success"
        c = attempt_cost(a)
        if c is None:
            unknown_dests.add(a["dest_host"])
            if bad:
                wasted_unknown = True
            continue
        total += c
        if bad:
            wasted += c
    return {
        "cost": None if unknown_dests else round(total, 2),
        "wasted": None if wasted_unknown else round(wasted, 2),
        "unknown_dests": sorted(unknown_dests),
    }


def run_cost_line(summary, subject="this run") -> str:
    """Plain-words cost sentence for one run (or all runs)."""
    if summary["cost"] is None:
        base = subject + " cost unknown (no price for " + ", ".join(summary["unknown_dests"]) + ")"
    else:
        base = subject + " cost " + _money(summary["cost"])
    if summary["wasted"] is None:
        return base + ", and an unknown amount of it was wasted on failed or blocked runs."
    return base + f", {_money(summary['wasted'])} of it was wasted on failed or blocked runs."
