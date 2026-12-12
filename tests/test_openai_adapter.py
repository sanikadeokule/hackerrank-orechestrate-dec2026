import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from kit.llm import LLM
from kit import agent, config
tools=[agent.submit_tool(config.Spec())]
msgs=[{"role":"user","content":"hi"},
 {"role":"assistant","content":[{"type":"tool_use","id":"c1","name":"lookup","input":{"q":"x"}}]},
 {"role":"user","content":[{"type":"tool_result","tool_use_id":"c1","content":"res"}]}]
o,t=LLM.to_openai("sys",msgs,tools)
assert [m["role"] for m in o]==["system","user","assistant","tool"]
assert o[2]["tool_calls"][0]["function"]["arguments"]==json.dumps({"q":"x"})
assert t[0]["function"]["name"]=="submit_answer" and "properties" in t[0]["function"]["parameters"]
print("OPENAI ADAPTER OK")
