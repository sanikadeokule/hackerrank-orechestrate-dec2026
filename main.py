"""CLI: python main.py run | eval | check | stress | stress-real | stress-all | doctor.   Edit TASK_RULES + gates for the real problem."""
import sys
from kit import config, runner, evaluate, guards
from kit.llm import LLM, Usage

TASK_RULES = "Describe the task rules from the problem statement here."

# Example gate (delete/replace): never let the model downgrade a flagged-injection row.
@guards.post_gate
def injection_never_auto_approved(row, out, flags):
    if flags and out.get("status") == "ok":
        out["status"] = "escalate"
        out["justification"] += " [gate: injection-like text detected, routed to review]"
    return out

def main(cmd, llm=None):
    spec = config.Spec()
    if cmd == "run":
        rows, issues = runner.prepare_rows(spec, runner.read_csv(spec.input_path, spec.id_column))
        for i in issues: print("INPUT ISSUE:", i)
        _, failed = runner.run_all(llm or LLM(), spec, TASK_RULES, rows)
        if runner.last_run["stopped_by_budget"]:
            print(f"STOPPED EARLY by the spend cap: {runner.last_run['not_processed']} rows not processed. "
                  f"Raise ORCH_MAX_SPEND_USD and run again; finished rows are kept and will not be paid for twice.")
        print(f"done, failed={len(failed)}"); print(Usage.report())
        probs = evaluate.final_checks(spec, rows)
        print("final checks:", probs or "OK")
    elif cmd == "eval":
        rows = runner.read_csv(spec.sample_path)
        preds, _ = runner.run_all(llm or LLM(), spec, TASK_RULES, rows, resume=False)
        print(evaluate.score(spec, preds, rows)); print(Usage.report())
    elif cmd == "stress":
        from kit import stress
        ok = stress.report(stress.run_mock(TASK_RULES))
        raise SystemExit(0 if ok else 1)
    elif cmd == "doctor":
        from kit import doctor
        raise SystemExit(0 if doctor.run(llm) else 1)
    elif cmd == "stress-all":
        from kit import stress
        import os
        print("=== PART 1: 21 offline traps (fake model, free) ===")
        ok1 = stress.report(stress.run_mock(TASK_RULES))
        model = os.environ.get("ORCH_STRESS_MODEL", "gpt-6-luna")
        print(f"\n=== PART 2: real model ({model}), about 5 calls ===")
        ok2 = stress.run_real(llm or LLM(model=model, fallback=model), spec)
        print(Usage.report()); print("\nOVERALL:", "ALL GOOD" if ok1 and ok2 else "SOMETHING FAILED, read the FAIL lines above")
        raise SystemExit(0 if ok1 and ok2 else 1)
    elif cmd == "stress-real":
        from kit import stress
        import os
        model = os.environ.get("ORCH_STRESS_MODEL", "gpt-6-luna")      # cheapest model; costs well under a cent or two
        print(f"Real-model stress run on {model} (a handful of calls)...")
        ok = stress.run_real(llm or LLM(model=model, fallback=model), spec)
        print(Usage.report()); raise SystemExit(0 if ok else 1)
    elif cmd == "check":
        print(evaluate.final_checks(spec, runner.read_csv(spec.input_path)) or "OK")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "run")
