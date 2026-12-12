"""CLI: python main.py run | eval | check.   Edit TASK_RULES + gates for the real problem."""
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
        rows = runner.read_csv(spec.input_path)
        _, failed = runner.run_all(llm or LLM(), spec, TASK_RULES, rows)
        print(f"done, failed={len(failed)}"); print(Usage.report())
        probs = evaluate.final_checks(spec, rows)
        print("final checks:", probs or "OK")
    elif cmd == "eval":
        rows = runner.read_csv(spec.sample_path)
        preds, _ = runner.run_all(llm or LLM(), spec, TASK_RULES, rows, resume=False)
        print(evaluate.score(spec, preds, rows)); print(Usage.report())
    elif cmd == "check":
        print(evaluate.final_checks(spec, runner.read_csv(spec.input_path)) or "OK")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "run")
