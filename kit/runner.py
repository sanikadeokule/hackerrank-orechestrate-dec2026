"""Per-row pipeline: flags -> pre-gate -> agent -> validate/retry -> post-gate -> checkpoint."""
import csv, json, os
from . import agent, guards, config, images as imgs
from .llm import BudgetExceeded

last_run = {"stopped_by_budget": False, "not_processed": 0}

def read_csv(path, id_column=None):
    """utf-8-sig strips the BOM that Excel/Windows adds; column order does not matter."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        cols = reader.fieldnames or []
    if id_column and id_column not in cols:
        raise ValueError(f"input file {path} has no '{id_column}' column; columns found: {cols}")
    return rows

def prepare_rows(spec, rows):
    """Drop blank/duplicate ids (keep first). Returns (clean_rows, issues) - never silent."""
    seen, clean, issues = set(), [], []
    for i, r in enumerate(rows, start=2):   # line 1 is the header
        rid = (r.get(spec.id_column) or "").strip()
        if not rid:
            issues.append(f"line {i}: blank id, row skipped"); continue
        if rid in seen:
            issues.append(f"line {i}: duplicate id {rid!r}, later copy skipped"); continue
        seen.add(rid); r[spec.id_column] = rid; clean.append(r)
    return clean, issues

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
    flags = guards.injection_flags(" ".join(str(v) for v in row.values() if v is not None))  # raw text, before truncation
    forced = guards.run_pre(row, flags)
    if forced is not None:
        return forced
    ctx = context_fn(row) if context_fn else ""
    model_row = {k: guards.clean_value(v, spec.max_field_chars) for k, v in row.items() if k is not None}
    images = None
    if spec.image_column and (row.get(spec.image_column) or "").strip():
        images, problems = imgs.load_images(spec, row.get(spec.image_column))
        if problems:
            raise ValueError("image problem: " + "; ".join(problems))
    feedback = ""
    for attempt in range(spec.max_retries_validation + 1):
        out = agent.run_agent(llm, spec, task_rules, model_row, flags, ctx, extra_feedback=feedback, images=images)
        out[spec.id_column] = row[spec.id_column]
        out = guards.run_post(row, out, flags)
        errs = guards.validate_output(spec, out, row)
        if not errs:
            return out
        feedback = f"\n\nYour previous answer was rejected: {errs}. Fix and resubmit."
    raise ValueError(f"validation failed after retries: {errs}")

def run_all(llm, spec, task_rules, rows, context_fn=None, resume=True):
    os.makedirs(os.path.dirname(spec.output_path) or ".", exist_ok=True)
    rows, _ = prepare_rows(spec, rows)
    done = load_checkpoint() if resume else {}
    results, failed = [], []
    last_run.update(stopped_by_budget=False, not_processed=0)
    with open(config.CHECKPOINT, "a", encoding="utf-8") as ck:
        for row in rows:
            rid = row[spec.id_column]
            if rid in done:
                results.append(done[rid]); continue
            try:
                out = process_row(llm, spec, task_rules, row, context_fn)
            except BudgetExceeded as e:
                print(f"STOPPED: {e}")
                last_run.update(stopped_by_budget=True, not_processed=len(rows) - len(results))
                break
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
