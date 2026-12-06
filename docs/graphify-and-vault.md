# Graphify graph + Obsidian vault — how implementers use them

The codebase has two maps. Use both.

- **Machine map — the Graphify graph.** `graphify-out/graph.json` (3,686 nodes, 7,610 edges, built at 9a1843b, merged with the Stele pilot). This is what the code actually does: symbols, calls, imports, files.
- **Human map — the Obsidian vault.** Private repo `Hogathos/obsidian-vault`, under `Iris/`. Decisions, requirements, checks, lessons, mistakes (the Stele). This is why the code was built that way.

Together they give a clearer picture than either alone: the graph shows the structure, the vault shows the reasoning. Read the graph to navigate, read the vault to understand.

## How to use the graph

Query it. Do not read the raw JSON top to bottom (3.7 MB).

```powershell
graphify explain <symbol>     # what a symbol is, where it lives, its neighborhood
graphify affected <symbol>    # what depends on it / what it touches
graphify path <a> <b>         # how two symbols connect
```

## Caveats — do not lose these

1. **The graph goes stale.** It is a generated artifact, rebuilt from the code. Before trusting it, check `graphify-out/build.json` (`built-at-commit`) against the current HEAD. If they differ, rebuild first: `graphify extract`, then merge the Stele pilot back in (plain JSON union, not `graphify merge-graphs` — that command is unsafe here, it namespaces IDs and collapses parallel edges).
2. **Only the AST-extracted graph is ground truth.** The 9 Stele record nodes are the human map merged in, not code. They are real, but they are not symbols.
3. **Links are best-effort.** A vault reference like `file:symbol` is resolved against `graph.json`. If the symbol renamed or moved, the link may dangle — the 5% rename gate exists for this (a rebuild that renames more than 5% of symbols fails the gate).
4. **The graph is a map, not the territory.** It tells you where things are and how they connect. It does not replace reading the actual code.
5. **Consult the vault too.** The graph cannot tell you why a decision was made, what was already tried, or what mistake not to repeat. The vault (especially the Stele / mistakes log) can. Read it before your cut.

## Where things live

- Graph: `graphify-out/graph.json` + `graphify-out/build.json` (this repo, generated artifact).
- Vault: `Hogathos/obsidian-vault`, `Iris/` (decisions, requirements, checks, lessons, mistakes).
- Full spec: the Graphify blueprint (see the vault) and `DEC.human-machine-map`.
