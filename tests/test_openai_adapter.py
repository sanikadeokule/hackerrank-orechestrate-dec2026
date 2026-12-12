import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from kit.llm import LLM
from kit import agent, config
sub = agent.submit_tool(config.Spec())
msgs=[{"role":"user","content":"hi"}]
# only submit_answer -> strict json schema, NO tools param, NO temperature
kw, js = LLM.build_openai_request("m", "sys", msgs, [sub])
assert js and "tools" not in kw and "temperature" not in kw
rf = kw["response_format"]["json_schema"]
assert rf["strict"] and rf["schema"]["additionalProperties"] is False and "properties" in rf["schema"]
assert set(rf["schema"]["required"]) == set(config.Spec().output_columns)
# extra tool present -> tools + reasoning_effort none
look = {"name":"lookup","description":"d","input_schema":{"type":"object","properties":{}}}
kw, js = LLM.build_openai_request("m", "sys", msgs, [sub, look])
assert not js and kw["reasoning_effort"]=="none" and len(kw["tools"])==2
# multi-turn translation still fine
m2=msgs+[{"role":"assistant","content":[{"type":"tool_use","id":"c1","name":"lookup","input":{"q":"x"}}]},
         {"role":"user","content":[{"type":"tool_result","tool_use_id":"c1","content":"res"}]}]
o,_=LLM.to_openai("sys",m2,[sub,look]); assert [m["role"] for m in o]==["system","user","assistant","tool"]
# permanent errors are not retried
import time
class E(Exception): status_code=400
llm=LLM(); calls=[]
def boom(*a,**k): calls.append(1); raise E("bad request")
llm._call_provider=boom; os.environ["ORCH_PROVIDER"]="openai"
config.CACHE_DIR=os.path.join(os.environ.get("TMP","/tmp"),"cache_t"); os.makedirs(config.CACHE_DIR,exist_ok=True)
try: llm.call("s",[{"role":"user","content":"unique-%f"%time.time()}],[sub])
except RuntimeError as e: assert "not retried" in str(e)
assert len(calls)==1, calls
print("OPENAI ADAPTER OK")
# a missing/unwritable cache dir must not lose a successful (paid) answer, nor trigger retries
import tempfile
good_calls=[]
llm2=LLM(); llm2._call_provider=lambda *a,**k: (good_calls.append(1) or [{"type":"text","text":"ok"}])
config.CACHE_DIR=os.path.join(tempfile.mkdtemp(),"gone","deeper"); 
import shutil; os.makedirs(config.CACHE_DIR,exist_ok=True); shutil.rmtree(os.path.dirname(config.CACHE_DIR))
assert llm2.call("s",[{"role":"user","content":"x"}],None)[0]["text"]=="ok" and len(good_calls)==1
print("CACHE-SAFE OK")
