# Orchestrate starter kit (problem-agnostic)
Pipeline per row: injection flags -> pre-gates -> single agent (tool calling, `submit_answer`) -> schema/enums/justification validation with capped retries -> post-gates -> checkpoint. Failures fall back to the safest enum value and are logged, never crash the run.

## Setup
    pip install anthropic openai
    # Anthropic:                     # OpenAI:
    export ANTHROPIC_API_KEY=...     export ORCH_PROVIDER=openai OPENAI_API_KEY=... ORCH_MODEL=<your openai model> ORCH_FALLBACK_MODEL=<cheaper model>
    python tests/test_kit.py         # offline self-test with a mock model

## When the problem statement arrives
1. `kit/config.py` Spec: id column, output columns (exact order), enums (LAST value = safest fallback), required text, eval columns, paths, prices.
2. `main.py`: write TASK_RULES; add gates with `@guards.pre_gate` (forced answers, model never sees row) / `@guards.post_gate` (model cannot override, e.g. downgrade high-risk rows).
3. Add tools in `kit/agent.py` (TOOLS + TOOL_IMPLS) for retrieval / lookups; pass `context_fn` to run_all for RAG context.
4. Put deterministic calculations in code, not the LLM.
5. `python main.py eval` (labeled sample) -> iterate -> `python main.py run` -> `python main.py check`.
6. Re-runs resume from `.checkpoint.jsonl` (delete it after changing prompts/rules). LLM responses are cached in `.cache/`.
7. `python tools_check_log.py` regularly to verify ~/hackerrank_orchestrate/log.txt.
Print `Usage.report()` numbers into evaluation/usage_report.md. Never commit keys.

## Trust check (run this before you believe the kit)
    python main.py stress        # free: hostile data + a misbehaving mock model, plain PASS/FAIL per trap
    python main.py stress-all    # BOTH in one go: 16 offline traps + a few real calls, one summary
    python main.py stress-real   # ~7 real calls on the cheapest model (ORCH_STRESS_MODEL, default gpt-6-luna), uses stress/my_cases.csv
Add your own nasty rows to `stress/my_cases.csv` (id,text,expect_status). Re-run `stress` after every change to gates/prompts.

## New in this version
- `python main.py doctor`: checks key, model, one real structured call, file writing, transcript log. Run it first at 6 pm.
- Spend cap: `ORCH_MAX_SPEND_USD` (default 2). Set `ORCH_PRICE_IN` / `ORCH_PRICE_OUT` ($ per 1M tokens) or the cap uses Claude-sized prices. The run stops BEFORE a call once the cap is reached (it can overshoot by one call); rerun to continue.
- Images: set `image_column` (and `image_base_dir`) in `kit/config.py` Spec. Paths are ";"-separated, must stay inside the base folder, and must be real PNG/JPEG/GIF/WEBP files; otherwise that row gets the safe answer.
- Own rules: `Spec.rules=[fn(output_row, input_row_or_None) -> error text or None]`; violations are retried then replaced by the safe answer.
- Final checker warns when many rows share the identical justification.
