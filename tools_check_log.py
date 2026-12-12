"""Verify the AI-tool transcript log exists, is growing, and has turn entries."""
import os, time
p = os.path.expanduser("~/hackerrank_orchestrate/log.txt")
if not os.path.exists(p): print("MISSING:", p); raise SystemExit(1)
t = open(p, encoding="utf-8", errors="ignore").read()
print(f"size={len(t)} bytes, entries={t.count('## [')}, agreement={'AGREEMENT RECORDED' in t}, "
      f"last_modified={int(time.time()-os.path.getmtime(p))}s ago")
