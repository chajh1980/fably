# fably — run the model at its own ceiling

A harness that carries the **Fable 5 operating spec, transcribed from the inside** — not reverse-engineered from behavior — and enforces the parts that survive instruction dilution with deterministic hooks. Works as a Claude Code plugin; ports to Codex CLI via `adapters/codex/`.

Lineage: [fivetaku/fablize](https://github.com/fivetaku/fablize) 2.1.0 (MIT). fablize proved the approach on one layer (completion & verification); fably extends it to the full five transferable layers and fixes the defects found in a source-level audit.

## What it is

A harness cannot raise a model's capability ceiling. It raises the **floor**: the frequency of disciplined behavior — verifying before claiming, finishing instead of promising, reporting faithfully, writing readably. fably does this with three mechanisms:

1. **A thin always-on block** (`core/baseline.md`, hard-capped at 12 rule lines) so resident instructions never become context noise.
2. **Routed spec packs** (`core/packs/`) loaded only on task signal — the five transferable layers of the Fable 5 operating spec:
   | Layer | Pack | Coverage in fablize 2.1.0 |
   |---|---|---|
   | Completion & evidence | `completion.txt` | good (this is what fablize was) |
   | Investigation | `investigation.txt` | good; fably adds a difficulty-scaling escape hatch |
   | Verification grounding | `grounding.txt` | good; kept near-verbatim |
   | Communication | `communication.txt` | **new** — final-message completeness, readable-over-concise, depth matching |
   | Autonomy | `autonomy.txt` | **new** — act-don't-ask, the reverse brake (assessment ≠ fix), turn-ending check |
   | Faithful reporting | `reporting.txt` | **new** — failures with output, look-before-overwrite, honest ceilings |
   | Code discipline | `code.txt` | **new** — hook-injected on the first code edit of a turn |
3. **A deterministic floor** that works even when instructions dilute:
   - **Unified stop gate** (`core/hooks/gate_stop.py`) — merges the promise-without-action guard (now bilingual KO/EN) and the observation gate (deep task + files changed + no observed verification) into one script with one block counter. fablize ran these as two hooks that suppressed each other through the shared loop-guard.
   - **Executing verification gate** (`core/goals.py`) — `--verify-cmd` is *run by the engine*, and completion requires exit 0. A claim cannot pass the gate; only a run can. Intermediate stories accept `--verify-cmd` too (verify per change).
   - **Observation ledger** (`core/gate/`) — bilingual task classifier; recognizes the verification channels the grounding pack actually recommends (headless screenshots, SVG rasterizers, MCP browser/preview tools, image Reads).

## Fixes over fablize 2.1.0 (all verified by tests or live observation)

- Korean prompts now route and classify ("버그 고쳐줘", "만들어줘", and the promise guard understands "진행하겠습니다").
- Analysis requests ("뭘 고쳐야할지 분석해줘") classify as assessment, not work — pairs with the autonomy pack's reverse brake.
- `detect_failure` no longer scans written file *content* — writing a doc containing the word "failure" registered as a tool failure in fablize (observed live, 2026-07-03).
- MCP browser/preview observations and screenshot Reads satisfy the observation gate — grounding through the browser no longer gets punished by the stop gate.
- `goals.py` bookkeeping calls no longer count as verification commands; `"done"` removed from the success regex.

## Install (Claude Code)

```
/plugin marketplace add chajh1980/fably
/plugin install fably
```
Hooks register automatically. For the always-on block, append `core/baseline.md` (replace `__FABLY_ROOT__` with the plugin root) to your project or global CLAUDE.md. Trigger explicitly with `/fably`.

Codex CLI: see `adapters/codex/README.md`.

## Honest limits

- The instruction layer's effect is proven only in the Claude family's own measurements (fablize's A/B); its effect on GPT models is unmeasured until Phase 4 (`measure/`, planned — fablize's holdout/shadow design carries over).
- Capability stays capability: out-of-spec discovery, self-driven propagation depth, and open-ended creative detail do not transfer by instruction. When you hit them, the skill says to escalate, not pretend.

## License

MIT. Contains code derived from fablize (© fivetaku, MIT).
