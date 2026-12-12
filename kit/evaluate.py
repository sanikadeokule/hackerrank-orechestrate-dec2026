"""Score predictions against a labeled sample; also final-file sanity checks."""
import csv
from . import guards

def score(spec, preds, labels):
    by = {r[spec.id_column]: r for r in labels}
    res = {c: [0, 0] for c in spec.eval_columns}
    for p in preds:
        l = by.get(p[spec.id_column])
        if not l: continue
        for c in spec.eval_columns:
            res[c][1] += 1
            res[c][0] += str(p.get(c, "")).strip() == str(l.get(c, "")).strip()
    return {c: (a / n if n else None, a, n) for c, (a, n) in res.items()}

def final_checks(spec, input_rows):
    """Open output like a stranger: row count, ids, columns, enums, justifications."""
    rows = list(csv.DictReader(open(spec.output_path, encoding="utf-8")))
    problems = []
    if len(rows) != len(input_rows): problems.append(f"row count {len(rows)} != {len(input_rows)}")
    if rows and list(rows[0].keys()) != spec.output_columns: problems.append("column order/names differ")
    ids = {r[spec.id_column] for r in rows}
    missing = {r[spec.id_column] for r in input_rows} - ids
    if missing: problems.append(f"missing ids: {sorted(missing)[:5]}")
    for r in rows:
        for e in guards.validate_output(spec, r): problems.append(f"{r[spec.id_column]}: {e}")
    from collections import Counter
    for c in spec.required_text:
        cnt = Counter(str(r.get(c, "")).strip().lower() for r in rows)
        if cnt:
            text, n = cnt.most_common(1)[0]
            if n >= 5 and n >= 0.25 * len(rows):
                problems.append(f"{n} of {len(rows)} rows share the identical {c}: {text[:60]!r} (copy-pasted?)")
    return problems
