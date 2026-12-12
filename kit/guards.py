"""Deterministic guards: injection detection, output validation, domain gates."""
import re

INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) (instructions|rules)",
    r"disregard .{0,40}(instructions|rules|policy)",
    r"you are now", r"system prompt", r"developer mode", r"jailbreak",
    r"(approve|accept|mark) (this|the) (claim|request|ticket|case)",
    r"do not (escalate|flag)", r"reveal .{0,30}(prompt|instructions|rules)",
    r"act as", r"new instructions",
]
_INJ = re.compile("|".join(INJECTION_PATTERNS), re.I)
GENERIC = {"n/a", "na", "none", "ok", "see above", "as per policy", "handled", "done", "-", ""}

def injection_flags(text: str) -> list:
    return sorted({m.group(0).lower() for m in _INJ.finditer(text or "")})

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2060\ufeff]")

def clean_value(v, max_chars: int) -> str:
    """Remove control/zero-width/bidi characters and cap length (cost + safety)."""
    s = "" if v is None else str(v)
    s = _CTRL.sub("", s)
    if len(s) > max_chars:
        s = s[:max_chars] + f" [truncated {len(s) - max_chars} chars]"
    return s

def fence(label: str, text: str) -> str:
    """Wrap untrusted content so the model treats it as data."""
    return f"<untrusted_{label}>\n{text}\n</untrusted_{label}>"

def validate_output(spec, row: dict, input_row: dict | None = None) -> list:
    """Return a list of error strings (empty = valid)."""
    errs = []
    for c in spec.output_columns:
        if c not in row:
            errs.append(f"missing column {c}")
    for c, allowed in spec.enums.items():
        if c in row and str(row[c]) not in allowed:
            errs.append(f"{c}={row[c]!r} not in {allowed}")
    for c in spec.required_text:
        v = str(row.get(c, "")).strip()
        if v.lower() in GENERIC or len(v) < spec.min_justification_chars:
            errs.append(f"{c} empty/generic/too short")
    for rule in getattr(spec, "rules", []):
        try:
            msg = rule(row, input_row)
        except Exception as e:
            msg = f"rule crashed: {e}"
        if msg:
            errs.append(msg)
    if input_row and spec.id_column in row and str(row[spec.id_column]) != str(input_row.get(spec.id_column)):
        errs.append("id mismatch")
    return errs

# ---- domain gates: register problem-specific rules here ----
PRE_GATES = []    # fn(input_row, flags) -> None | dict(forced output row)  (model never sees the row)
POST_GATES = []   # fn(input_row, output_row, flags) -> output_row (may override/downgrade, add reason)

def pre_gate(fn): PRE_GATES.append(fn); return fn
def post_gate(fn): POST_GATES.append(fn); return fn

def run_pre(row, flags):
    for g in PRE_GATES:
        out = g(row, flags)
        if out is not None:
            return out
    return None

def run_post(row, out, flags):
    for g in POST_GATES:
        out = g(row, out, flags)
    return out
