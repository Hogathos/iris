# Bridge app slice 1

## Purpose

Give Charles a native PySide6 window on the Dell to check the bridge's live status. This window is a prototype for a panel inside the IDE.

## Success criteria

- On startup, the window sends GET to `http://100.81.3.18:8000/`. It displays the watcher status from `status`, the seen count from `seen_count`, and the log tail from `log_tail`. The log view is read-only and shows the last 10 lines supplied by the server, or fewer when the server supplies fewer.
- The window polls every 10 seconds. Each successful poll updates all three fields. The Refresh button starts a poll immediately.
- The window stays responsive while a request is pending. If a request times out, the window stays open and the display keeps showing the last good values until the next successful poll updates all three fields.
- The Refresh button sits above the status, seen count, and log. The layout has no hero headline, card grid, or call to action.

## Non-goals

This slice only reads status. POST calls, watcher controls, prompt filing, and a prompt box are out of scope. The status server, watcher, and existing endpoints need no changes. IDE integration comes after the prototype.

## Independent check

With the bridge running, open the window on the Dell and run `curl.exe http://100.81.3.18:8000/`. Compare the watcher status, seen count, and each log line with the live response. Refresh and repeat the comparison if the underlying data changes between reads. Close the window after the check.
