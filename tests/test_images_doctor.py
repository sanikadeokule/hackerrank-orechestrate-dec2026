import os, sys, json, tempfile, dataclasses
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from kit import config, images, runner, doctor, evaluate
from kit.llm import LLM, Usage, BudgetExceeded

tmp = tempfile.mkdtemp(); os.chdir(tmp); os.makedirs("pics"); os.makedirs("output")
config.CHECKPOINT = os.path.join(tmp, ".ck"); config.CACHE_DIR = os.path.join(tmp, "c")
open("pics/a.png", "wb").write(images.make_png()); open("pics/bad.png", "wb").write(b"nope")
open("outside.png", "wb").write(images.make_png())
spec = dataclasses.replace(config.Spec(), image_column="image", image_base_dir="pics", max_image_bytes=100000)
# loader
ok, pr = images.load_images(spec, "a.png"); assert len(ok) == 1 and not pr and ok[0]["media_type"] == "image/png"
_, pr = images.load_images(spec, "../outside.png"); assert "escapes" in pr[0]
_, pr = images.load_images(spec, "bad.png"); assert "not a real" in pr[0]
_, pr = images.load_images(spec, "nope.png"); assert "not found" in pr[0]
_, pr = images.load_images(spec, ";".join(["a.png"] * 9)); assert "limit" in pr[0]
# openai translation of image blocks
msgs = [{"role": "user", "content": [{"type": "text", "text": "hi"}, {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "QUJD"}}]}]
o, _ = LLM.to_openai("s", msgs, None)
assert o[1]["content"][1]["image_url"]["url"] == "data:image/png;base64,QUJD"
# budget: stop, keep finished rows, resume with higher cap
config.PRICE_PER_MTOK.update({"in": 1.0, "out": 1.0}); Usage.reset()
lm = LLM(); n = []
def prov(model, system, messages, tools):
    n.append(1); Usage.tin += 400; Usage.tout += 100
    rid = json.loads(messages[0]["content"].split("<untrusted_row>\n")[1].split("\n</untrusted_row>")[0])["id"]
    return [{"type": "tool_use", "id": "t", "name": "submit_answer", "input": {"id": rid, "status": "ok", "justification": "A sufficiently long specific justification."}}]
lm._call_provider = prov
rows = [{"id": f"r{i}", "text": "t"} for i in range(1, 6)]
config.MAX_SPEND_USD = 0.001
sp = config.Spec(); runner.run_all(lm, sp, "rules", rows)
assert runner.last_run["stopped_by_budget"] and len(runner.load_checkpoint()) == 2, runner.load_checkpoint()
config.MAX_SPEND_USD = 5.0; before = len(n)
res, failed = runner.run_all(lm, sp, "rules", rows)
assert len(res) == 5 and len(n) - before == 3 and not runner.last_run["stopped_by_budget"]
# rules + duplicate reasons
rs = dataclasses.replace(sp, rules=[lambda out, inp: "needs X" if "X" not in out.get("justification", "") else None])
assert any("needs X" in e for e in __import__("kit.guards", fromlist=["x"]).validate_output(rs, {"id": "a", "status": "ok", "justification": "y" * 30}))
# doctor with fakes
os.environ.update(ORCH_PROVIDER="openai", OPENAI_API_KEY="sk-" + "a" * 30, ORCH_MODEL="m1", ORCH_PRICE_IN="1", ORCH_PRICE_OUT="1")
import importlib, types; sys.modules.setdefault("openai", types.ModuleType("openai")); importlib.reload(config)
class Fake:
    def call(s, system, messages, tools=None):
        return [{"type": "tool_use", "id": "x", "name": "submit_answer", "input": {"id": "doctor1", "status": "ok", "justification": "The doctor check passed fine."}}]
assert doctor.run(Fake(), list_models=lambda p: ["m1", "m2"]) is True
assert doctor.run(Fake(), list_models=lambda p: ["other"]) is False          # model not on the list
os.environ["OPENAI_API_KEY"] = "sk-..."
assert doctor.run(Fake(), list_models=lambda p: ["m1"]) is False             # placeholder key
print("IMAGES+BUDGET+DOCTOR OK")
