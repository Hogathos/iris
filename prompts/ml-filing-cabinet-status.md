Agent: codex

Prompt: ml-filing-cabinet-codex-prompt.md

Started: 2026-12-10T14:56:56.210Z

Last updated: 2026-12-10T15:00:56.255Z

State: running

    +        if self.read_only:
    +            raise OSError("Filing is disabled in read-only mode")
    +        if os.name != "nt":
    +            raise OSError("Filing uses the Windows move operation")
    +        moved: list[str] = []
    +        problems: list[str] = []
    +        for path, match in artifact_files(self.downloads, problems):
    +            folder = self.archive / "runs" / f"v{version_number(match)}"
    +            try:
    +                if not safe_directory(folder):
    +                    raise OSError("Archive path is a link")
    +                folder.mkdir(parents=True, exist_ok=True)
    +                # Windows rename refuses to overwrite and leaves cross-volume files in place.
    +                path.rename(folder / path.name)
    +                moved.append(f"{path.name} → runs/{folder.name}/")
    +            except OSError as exc:
    +                problems.append(f"{path.name}: {exc.strerror or exc}")
    +        self.refresh()
    +        return FilingResult(moved, [*problems, *self.index["problems"]])
    +
    +
    +def fact_matches(run: Record, artifact: Record, fact: Record, query: str) -> bool:
    +    version = run["version"]
    +    dates = " ".join(run["dates"] + [artifact["date"], string(artifact.get("generated_at"))])
    +    text = " ".join([
    +        version, dates, fact["id"], fact["carrier"], fact["old_answer"], fact["new_answer"],
    +        fact["subject"], *(item["text"] for item in fact["generations"]),
    +    ]).casefold()
    +    return all(
    [credential output omitted]
    +        for token in query.casefold().split()
    +    )
    +
    +
    +def find_runs(index: Record, query: str) -> list[tuple[Record, list[tuple[Record, Record]]]]:
    +    output = []
    +    for run in index["runs"]:
    +        rows = [(artifact, fact) for artifact in run["artifacts"] for fact in artifact["facts"]
    +                if fact_matches(run, artifact, fact, query)]
    +        support_match = any(
    +            fact_matches(run, artifact, {
    +                "id": "", "carrier": " ".join(artifact["carriers"]), "old_answer": "",
    +                "new_answer": "", "subject": "", "generations": [],
    +            }, query)
    +            for artifact in run["artifacts"] if not artifact["facts"]
    +        )
    +        if rows or support_match:
    +            output.append((run, rows))
    +    return output
    
