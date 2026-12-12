"""`python main.py doctor`: checks everything in order and says what to fix, in plain words."""
import importlib, os, sys, tempfile
from . import config, agent, guards

def _list_models(provider):
    if provider == "openai":
        from openai import OpenAI
        return [m.id for m in OpenAI().models.list()]
    import anthropic
    return [m.id for m in anthropic.Anthropic().models.list()]

def run(llm=None, list_models=_list_models):
    spec = config.Spec(); provider = os.environ.get("ORCH_PROVIDER", "anthropic")
    out = []
    def rec(level, name, msg): out.append((level, name, msg)); print(f"{level:<5} {name}: {msg}")
    rec("INFO", "provider", f"{provider}  (set ORCH_PROVIDER=openai to use OpenAI)")
    rec("OK" if sys.version_info >= (3, 9) else "FAIL", "python", sys.version.split()[0] + ("" if sys.version_info >= (3, 9) else "  <- need 3.9 or newer"))
    pkg = "openai" if provider == "openai" else "anthropic"
    try: importlib.import_module(pkg); rec("OK", "package", f"'{pkg}' is installed")
    except ImportError: rec("FAIL", "package", f"'{pkg}' missing. Fix: pip install {pkg}")
    keyvar = "OPENAI_API_KEY" if provider == "openai" else "ANTHROPIC_API_KEY"
    key = os.environ.get(keyvar, "")
    if not key: rec("FAIL", keyvar, "not set in this window. Fix (PowerShell): $env:%s=\"your-real-key\"" % keyvar)
    elif "..." in key or len(key) < 20: rec("FAIL", keyvar, "looks like a placeholder, not a real key (too short or contains '...')")
    else: rec("OK", keyvar, f"set ({len(key)} characters, not shown)")
    model = config.MODEL
    if provider == "openai" and not os.environ.get("ORCH_MODEL"):
        rec("FAIL", "ORCH_MODEL", "not set; the default is a Claude model name. Fix: $env:ORCH_MODEL=\"gpt-6-luna\"")
    else: rec("OK", "model", model)
    if not os.environ.get("ORCH_PRICE_IN"): rec("WARN", "prices", "ORCH_PRICE_IN/OUT not set, so cost and the spend cap use default (Claude-sized) prices")
    else: rec("OK", "prices", f"in=${config.PRICE_PER_MTOK['in']}/1M out=${config.PRICE_PER_MTOK['out']}/1M")
    rec("INFO", "spend cap", f"${config.MAX_SPEND_USD:.2f} (ORCH_MAX_SPEND_USD)")
    if any(l == "FAIL" for l, _, _ in out):
        print("\nFix the FAIL lines above, then run doctor again. (No model call was made.)"); return False
    try:
        models = list_models(provider); rec("OK", "key accepted", f"your key can see {len(models)} models")
        if model in models: rec("OK", "model available", f"{model} is on your list")
        else: rec("FAIL", "model available", f"{model} is NOT on your list. Pick one that is, e.g. print the list with the command in the README")
    except Exception as e:
        rec("FAIL", "key accepted", f"the provider rejected the request: {str(e)[:150]}")
    if any(l == "FAIL" for l, _, _ in out):
        print("\nFix the FAIL lines above, then run doctor again."); return False
    try:
        if llm is None:
            from .llm import LLM, Usage
            llm = LLM(); config.CACHE_DIR = os.path.join(tempfile.mkdtemp(), "cache")
        sp = config.Spec(output_columns=["id", "status", "justification"])
        res = agent.run_agent(llm, sp, "Set status to ok. Justify in one sentence that names the word 'doctor'.",
                              {"id": "doctor1", "text": "doctor check"}, [])
        errs = guards.validate_output(sp, {**res, "id": "doctor1"})
        rec("OK" if not errs else "FAIL", "real structured answer", f"got {res}" if not errs else f"answer was invalid: {errs}")
    except Exception as e:
        rec("FAIL", "real structured answer", f"call failed: {str(e)[:200]}")
    try:
        d = tempfile.mkdtemp(); p = os.path.join(d, "t.txt"); open(p, "w").write("x"); rec("OK", "file writing", "can write files")
        os.makedirs("output", exist_ok=True); open(os.path.join("output", ".doctor"), "w").write("x"); os.remove(os.path.join("output", ".doctor"))
        rec("OK", "output folder", "output/ is writable")
    except Exception as e:
        rec("FAIL", "file writing", str(e)[:150])
    log = os.path.expanduser("~/hackerrank_orchestrate/log.txt")
    if os.path.exists(log):
        import time; rec("OK", "transcript log", f"{log} exists, last changed {int(time.time()-os.path.getmtime(log))//60} min ago")
    else: rec("WARN", "transcript log", f"{log} not found yet. It appears once your AI coding tool follows the event's AGENTS.md")
    try:
        from .llm import Usage; rec("INFO", "doctor cost", Usage.report())
    except Exception: pass
    ok = not any(l == "FAIL" for l, _, _ in out)
    print("\nDOCTOR RESULT:", "READY" if ok else "NOT READY, fix the FAIL lines"); return ok
