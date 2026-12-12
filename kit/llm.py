"""LLM client: disk cache, retry with backoff, fallback model, usage tally.
Swap `_call_provider` to change provider. Tests use MockLLM."""
import hashlib, json, os, time
from . import config

class BudgetExceeded(Exception):
    """Raised before a model call that would start after the spend cap was reached."""

class Usage:
    calls = 0; tin = 0; tout = 0; cache_hits = 0
    @classmethod
    def reset(cls):
        cls.calls = cls.tin = cls.tout = cls.cache_hits = 0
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
                parts = []
                for b in c:
                    if b.get("type") == "tool_result":
                        out.append({"role": "tool", "tool_call_id": b["tool_use_id"], "content": b["content"]})
                    elif b.get("type") == "text":
                        parts.append({"type": "text", "text": b["text"]})
                    elif b.get("type") == "image":
                        src = b["source"]
                        parts.append({"type": "image_url", "image_url": {
                            "url": f"data:{src['media_type']};base64,{src['data']}"}})
                if parts:
                    out.append({"role": "user", "content": parts})
        oa_tools = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                     "parameters": t["input_schema"]}} for t in (tools or [])]
        return out, oa_tools

    @classmethod
    def build_openai_request(cls, model, system, messages, tools):
        """Pure function (testable). Newer OpenAI reasoning models reject function tools on chat
        completions, so when the only tool is submit_answer we use strict JSON-schema output instead."""
        msgs, oa_tools = cls.to_openai(system, messages, tools)
        kw = dict(model=model, messages=msgs)
        only_submit = bool(tools) and all(t["name"] == "submit_answer" for t in tools)
        if only_submit:
            schema = dict(tools[0]["input_schema"])
            schema["additionalProperties"] = False
            kw["response_format"] = {"type": "json_schema", "json_schema": {
                "name": "submit_answer", "strict": True, "schema": schema}}
            return kw, True
        if oa_tools:
            kw["tools"] = oa_tools; kw["tool_choice"] = "required"
            kw["reasoning_effort"] = "none"     # required by some models when tools are used
        return kw, False

    def _call_openai(self, model, system, messages, tools):
        from openai import OpenAI  # pip install openai; key via OPENAI_API_KEY env var
        kw, as_json = self.build_openai_request(model, system, messages, tools)
        r = OpenAI().chat.completions.create(**kw)
        Usage.tin += r.usage.prompt_tokens; Usage.tout += r.usage.completion_tokens
        m = r.choices[0].message
        if as_json:
            data = json.loads(m.content)      # a refusal/empty content raises -> counts as a failed row
            return [{"type": "tool_use", "id": "json_answer", "name": "submit_answer", "input": data}]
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
        if Usage.cost() >= config.MAX_SPEND_USD:
            raise BudgetExceeded(f"spend cap reached: ${Usage.cost():.4f} >= ${config.MAX_SPEND_USD:.2f} "
                                 f"(raise ORCH_MAX_SPEND_USD to continue)")
        last = None; out = None
        for attempt in range(self.max_retries):
            model = self.model if attempt < self.max_retries - 1 else self.fallback
            try:
                Usage.calls += 1
                out = self._call_provider(model, system, messages, tools)
                break
            except Exception as e:  # rate limit, network, overload
                last = e
                if getattr(e, "status_code", None) in (400, 401, 403, 404, 422):
                    raise RuntimeError(f"permanent API error (not retried): {e}") from e
                time.sleep(min(2 ** attempt, 30))
        if out is None:
            raise RuntimeError(f"LLM failed after retries: {last}")
        try:                                   # a cache problem must never lose a paid answer
            os.makedirs(config.CACHE_DIR, exist_ok=True)
            with open(path, "w") as f: json.dump(out, f)
        except OSError:
            pass
        return out
