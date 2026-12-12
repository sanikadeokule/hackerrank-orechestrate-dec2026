"""LLM client: disk cache, retry with backoff, fallback model, usage tally.
Swap `_call_provider` to change provider. Tests use MockLLM."""
import hashlib, json, os, time
from . import config

class Usage:
    calls = 0; tin = 0; tout = 0; cache_hits = 0
    @classmethod
    def cost(cls):
        p = config.PRICE_PER_MTOK
        return cls.tin / 1e6 * p["in"] + cls.tout / 1e6 * p["out"]
    @classmethod
    def report(cls):
        return (f"calls={cls.calls} cache_hits={cls.cache_hits} in_tokens={cls.tin} "
                f"out_tokens={cls.tout} est_cost_usd={cls.cost():.4f}")

def _key(model, system, messages, tools):
    blob = json.dumps([model, system, messages, tools], sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()

class LLM:
    def __init__(self, model=None, fallback=None, max_retries=4):
        self.model = model or config.MODEL
        self.fallback = fallback or config.FALLBACK_MODEL
        self.max_retries = max_retries
        os.makedirs(config.CACHE_DIR, exist_ok=True)

    def _call_provider(self, model, system, messages, tools):
        if os.environ.get("ORCH_PROVIDER", "anthropic") == "openai":
            return self._call_openai(model, system, messages, tools)
        import anthropic  # pip install anthropic; key via ANTHROPIC_API_KEY env var
        client = anthropic.Anthropic()
        kw = dict(model=model, max_tokens=2000, system=system, messages=messages)
        if tools:
            kw["tools"] = tools
            kw["tool_choice"] = {"type": "any"}
        r = client.messages.create(**kw)
        Usage.tin += r.usage.input_tokens; Usage.tout += r.usage.output_tokens
        return [b.model_dump() for b in r.content]

    @staticmethod
    def to_openai(system, messages, tools):
        """Translate Anthropic-style messages/tools to OpenAI chat format (pure, testable)."""
        out = [{"role": "system", "content": system}]
        for m in messages:
            c = m["content"]
            if isinstance(c, str):
                out.append({"role": m["role"], "content": c}); continue
            if m["role"] == "assistant":
                calls = [{"id": b["id"], "type": "function",
                          "function": {"name": b["name"], "arguments": json.dumps(b["input"])}}
                         for b in c if b.get("type") == "tool_use"]
                text = "".join(b.get("text", "") for b in c if b.get("type") == "text")
                msg = {"role": "assistant", "content": text or None}
                if calls: msg["tool_calls"] = calls
                out.append(msg)
            else:
                for b in c:
                    if b.get("type") == "tool_result":
                        out.append({"role": "tool", "tool_call_id": b["tool_use_id"], "content": b["content"]})
        oa_tools = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                     "parameters": t["input_schema"]}} for t in (tools or [])]
        return out, oa_tools

    def _call_openai(self, model, system, messages, tools):
        from openai import OpenAI  # pip install openai; key via OPENAI_API_KEY env var
        msgs, oa_tools = self.to_openai(system, messages, tools)
        kw = dict(model=model, messages=msgs)  # newer models reject temperature=0
        if oa_tools:
            kw["tools"] = oa_tools; kw["tool_choice"] = "required"
        r = OpenAI().chat.completions.create(**kw)
        Usage.tin += r.usage.prompt_tokens; Usage.tout += r.usage.completion_tokens
        m = r.choices[0].message
        blocks = []
        if m.content: blocks.append({"type": "text", "text": m.content})
        for tc in (m.tool_calls or []):
            blocks.append({"type": "tool_use", "id": tc.id, "name": tc.function.name,
                           "input": json.loads(tc.function.arguments)})
        return blocks

    def call(self, system, messages, tools=None):
        k = _key(self.model, system, messages, tools)
        path = os.path.join(config.CACHE_DIR, k + ".json")
        if os.path.exists(path):
            Usage.cache_hits += 1
            return json.load(open(path))
        last = None
        for attempt in range(self.max_retries):
            model = self.model if attempt < self.max_retries - 1 else self.fallback
            try:
                Usage.calls += 1
                out = self._call_provider(model, system, messages, tools)
                json.dump(out, open(path, "w"))
                return out
            except Exception as e:  # rate limit, network, overload
                last = e
                time.sleep(min(2 ** attempt, 30))
        raise RuntimeError(f"LLM failed after retries: {last}")
