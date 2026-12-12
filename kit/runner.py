"""Per-row pipeline: flags -> pre-gate -> agent -> validate/retry -> post-gate -> checkpoint."""
import csv, json, os
from . import agent, guards, config

def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def load_checkpoint():
    done = {}
    if os.path.exists(config.CHECKPOINT):
        for line in open(config.CHECKPOINT, encoding="utf-8"):
            try:
                r = json.loads(line); done[r["_id"]] = r["row"]
            except Exception:
                pass
    return done

def safe_fallback(spec, row, reason):
    """Safe default when the model fails: the conservative option, flagged for review."""
    out = {c: "" for c in spec.output_columns}
    out[spec.id_column] = row[spec.id_column]
    for c, allowed in spec.enums.items():
        out[c] = allowed[-1]            # convention: LAST enum value = safest (e.g. escalate)
    for c in spec.required_text:
        out[c] = f"Automated fallback, flagged for review: {reason}"
    return out

def process_row(llm, spec, task_rules, row, context_fn=None):
    flags = guards.injection_flags(" ".join(str(v) for v in row.values()))
    forced = guards.run_pre(row, flags)
    if forced is not None:
        return forced
    ctx = context_fn(row) if context_fn else ""
    feedback = ""
    for attempt in range(spec.max_retries_validation + 1):
        out = agent.run_agent(llm, spec, task_rules, row, flags, ctx, extra_feedback=feedback)
        out[spec.id_column] = row[spec.id_column]
        out = guards.run_post(row, out, flags)
        errs = guards.validate_output(spec, out, row)
        if not errs:
            return out
        feedback = f"\n\nYour previous answer was rejected: {errs}. Fix and resubmit."
    raise ValueError(f"validation failed after retries: {errs}")

def run_all(llm, spec, task_rules, rows, context_fn=None, resume=True):
    os.makedirs(os.path.dirname(spec.output_path) or ".", exist_ok=True)
    done = load_checkpoint() if resume else {}
    results, failed = [], []
    with open(config.CHECKPOINT, "a", encoding="utf-8") as ck:
        for row in rows:
            rid = row[spec.id_column]
            if rid in done:
                results.append(done[rid]); continue
            try:
                out = process_row(llm, spec, task_rules, row, context_fn)
            except Exception as e:
                failed.append({"id": rid, "error": str(e)})
                out = safe_fallback(spec, row, str(e)[:80])
            ck.write(json.dumps({"_id": rid, "row": out}) + "\n"); ck.flush()
            results.append(out)
    write_output(spec, results)
    if failed:
        with open(config.FAILED_LOG, "w") as f:
            for r in failed: f.write(json.dumps(r) + "\n")
    return results, failed

def write_output(spec, results):
    ids = [r[spec.id_column] for r in results]
    assert len(ids) == len(set(ids)), "duplicate ids in output"
    with open(spec.output_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=spec.output_columns, extrasaction="ignore")
        w.writeheader()
        for r in results: w.writerow(r)
