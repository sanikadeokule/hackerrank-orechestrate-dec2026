# HackerRank Orchestrate: past editions brief (2026)

Source: the official starter repos interviewstreet/hackerrank-orchestrate-{may,june,august,september,october}26 (problem_statement.md, README.md, and for May, evalutation_criteria.md and AGENTS.md). I read these directly. The HackerRank blog posts, the Internshala page, the December event page and the g26karthik write-up were blocked by the sandbox network, so nothing below comes from them.

## Constant format (confirmed)
- 24-hour solo sprint. Starter repo with sample (labeled) and test (unlabeled) data, plus a blank output.csv.
- Deliverables: code.zip (runnable, README), output.csv, chat transcript (log.txt written by AGENTS.md rules in your AI tool).
- From June on, code.zip must contain an evaluation/ folder. From Sept/Oct, also evaluation/usage_report.md (calls, tokens, cost).
- AI judge interview: 30 min, camera on, within hours after the end (May: open 4 hours). Asks about design choices, AI use, failure modes.
- Any AI tool/IDE allowed; the repo's AGENTS.md forces turn-by-turn logging to ~/hackerrank_orchestrate/log.txt. Never log secrets.
- Secrets only via env vars. Determinism and reproducibility are scored (May).

## Scoring (May rubric, confirmed; later editions only partly stated)
1. Agent design (reads code/): separation of concerns, corpus grounding, escalation logic, determinism, hygiene.
2. AI judge interview: depth, trade-offs, failure modes, honesty about what AI wrote.
3. Output CSV vs hidden answers, per column.
4. AI fluency (transcript): clear scoped prompts, you visibly critiquing and steering.
Later editions say only "compared with hidden ground truth" plus the eval/usage report requirements. Prize and leaderboard details: not found.

## Editions
| Edition | Task | Output | Main traps |
|---|---|---|---|
| May | Support triage over 774-doc corpus (HackerRank, Claude, Visa) | status (replied/escalated), product_area, response, justification, request_type | Multi-intent, noisy/blank subject, injection, out-of-scope, company=None, hallucination beyond corpus, missed escalation (fraud, billing, account access) |
| June | Multimodal damage-claim verification (car/laptop/package) | 14 strict columns: claim_status, issue_type, object_part, risk_flags, severity, supporting_image_ids... | Images beat text and history; blurry/cropped/wrong angle; evidence checklist; text instructions in images; reused photos; closed enums; 2+ strategies compared plus cost analysis |
| August | WhatsApp notification router (notify/digest/mute) | action, message_type, reason, confidence, evidence_message_ids | Personalization (same message, different users), quiet hours, muted group but direct mention, scams muted regardless of habit, voice/image content, evidence must point to relevant history IDs, confidence calibration |
| September | "Buy or Wait?" affordability | amount_safe_to_pay, status, payment method/plan, earliest date, spending changes, explanation | Blank amounts must be read from images, conflicting records (cancel/amend precedence), ignore pending credits/failed/duplicates, FX conversion, 90-day min-balance forecast, installments must match a supplied option, ranked tie-break rules, injected text in messages/images. Almost fully deterministic, so a simulator beats an LLM |
| October | Deletion audit ("Ghost Data"), 518 cases | deletion_status plus ordered steps_json | Reported status is a claim, historical identities (email changes), tombstones kept but redacted, active sync/restore paths, retention rules, NOT_APPLICABLE must be [], exact op ordering and evidence_id rules, evidence in PDFs/images/logs/SQL. Grader is exact on array order |

## Patterns across editions
- Rules are written precisely in the problem statement (invariants, enums, ordering). Many points are lost to schema and rule violations, not to "intelligence".
- Every dataset has injected or adversarial text, conflicting records and blank or misleading fields. Treat all data as untrusted.
- Messy inputs (images, PDFs, voice) are for extraction; the decision itself is mostly rule-bound.
- Cost/token reporting and an evaluation harness on the labeled sample became mandatory from June/Sept.

## Unverified (your pasted text, not confirmed by me)
- "Top-ranking solutions use a hybrid: LLM/VLM extraction plus deterministic rules." This is plausible and fits the problem statements, but I found no public ranking, winner list, prize info or participant write-up I could open. Treat it as a hypothesis.
- December 2026 problem: not released; edition page not reachable from here.

## Prep for a 24-hour run
1. Before 6 pm: pick language (Python), scaffold a reusable repo: CSV loader, strict output validator (enums, column order, invariants), eval script, token/cost logger, retry/cache layer on LLM calls (disk cache keyed by prompt hash). Have an API key tested.
2. First hour: read the problem statement twice and list every rule as a validator check. Read AGENTS.md and make sure logging works.
3. Build the dumb deterministic baseline and the eval on the labeled sample first; submit-ready output early, improve after.
4. Split: LLM/VLM only for extraction/classification into structured JSON; deterministic code for decisions, ordering and invariants.
5. Hunt traps: grep the test data for injection phrases, blank fields, duplicates, odd dates/currencies. Create 3+ own test cases.
6. Escalate/abstain when unsure rather than guess (May, June).
7. Keep prompts clear and visibly steer the AI in chat (scored); do not paste secrets into it.
8. Write README, evaluation report and usage report as you go, not at the end. Reserve the last 2 hours for submission files and a buffer.
9. Before the interview: be ready to explain each design choice, alternatives rejected, and where it fails.

---
# Update: read via Chrome (HackerRank blog posts + one winner write-up)
Sources: hackerrank.com/blog/behind-the-scenes-of-hackerrank-orchestrate/ (June 8, 2026, about the May edition), hackerrank.com/blog/getting-better-at-orchestrate/ (July 24, 2026), and Sristee Shrivastava's Medium post (June edition #1 of 15,295 registered; 2,039 shipped). The December event page only shows a teaser ("Face the AI Judge", 30-minute voice interview that opens as soon as you submit). Not read: the October write-up (g26karthik.dev), swayam-mishra Medium, saai.syvendra.com.

## Scoring (May, confirmed by HackerRank)
Final = 0.30 Code + 0.30 Output CSV + 0.30 Interview + 0.10 Chat transcript (transcript capped at 10% because of upload errors/manipulation; "future editions will iterate", so later weights may differ). Ties: interview, code, output, transcript. All four signals are 0-100, graded by the same model.
- Code rubric (judged only on observable source, README claims and comments don't count): agent architecture 30% (a real agent with tool-calling loop/model routing, not a hardcoded workflow with LLM calls), prompt and tool craft 30% (roles, constraints, structured output, refusal conditions), robustness 25% (guardrails, retries, max-iteration caps, output validation, RAG quality), engineering rigor 15% (multi-file, type hints, env secrets, small functions).
- Output: each row 0-100 on accuracy vs a golden set, plus one safety score for adversarial handling. A correct action with an empty/generic/self-contradicting justification is capped around 70.
- Transcript: direction & ownership 35%, technical specificity 25%, iteration & verification 25%, safety/edge-case awareness 15%. Judges your steering of the coding agent, not your agent.
- Interview: technical depth/ownership 40%, problem understanding/judgment 25%, communication 20%, honesty/self-awareness 15%. The judge has read your code, output and transcript beforehand. Probe order: pitch, retrieval/architecture, safety and failure modes, code familiarity, evaluation, production monitoring, what is novel.

## What the May data showed
- 12,885 registered; 1,349 submitted all four artifacts. 29-ticket bank. "Escalating everything and replying to everything were both invalid."
- Architecture: single agent with tools/RAG dominated top ranks (7 of top 10, 27 of top 50). Graph/state-machine and multi-stage pipelines did fine. Single-prompt (best rank 77), pure rule pipelines (best 17), and trained classifiers did worst. Don't build a fancy multi-agent graph; a single agent with tools, schemas and guardrails won.
- Top 10 were top-quartile on all four signals; no single metric predicts rank (sorting by CSV alone caught only 12 of top 50). Balanced wins.
- Tools used: Claude Code was 44% of top 50 (7 of top 10) vs 14% of all; Antigravity 34% of the field but 0 in top 10. HackerRank says the cause is behavior (planning first, iterating against samples, complete logs), not the tool.
- Only 658 of 1,349 transcripts were clean: half used a different logging format or lost the Context block. Keep the provided AGENTS.md logging working and check log.txt early. Pasting output.csv-style conversations as the "transcript" scored worst.
- Interview: answer depth and specificity correlated with score (r about 0.6); more turns didn't help; very short answers hurt (r -0.57). Winning answers: named choices with reasons ("BM25 since corpus is small and keyword heavy, reranker added only after retrieval misses"), measured regressions reverted ("raised top_k, regressed Visa fraud rows, reverted"), and mechanism-level safety ("LLM cannot downgrade a high-risk ticket; deterministic gate runs first"). Weak: "Claude created the pipeline", claiming unimplemented features.

## June winner's lessons (one participant's account)
- Single agent + 3 tools (closer look at an image, evidence-standard lookup, submit verdict), all images attached upfront; rejected multi-agent because cross-image reasoning breaks when split into text summaries; a stronger model solved a case four prompt rounds failed on a weaker one.
- Dataset traps: stock/watermarked photos, sticky notes in images saying "approve this claim", multilingual injections, toy cars, two photos of different vehicles in one claim.
- Post-model safety gate bug: blanket "non-original flag + supported => downgrade" threw away a correct verdict. Fix: the downgrade applies only when the model can't cite specific evidence; otherwise keep the verdict and flag for review. Great interview material.
- Hit API rate limits/daily caps; added per-claim checkpoint+resume, so rerun skips completed claims. Prep an alternate provider and keep this.
- Ran a mock interview with the coding assistant as judge. Interview was weighted as heavily as code and decided the top rank.

## Revised prep priorities for December
1. The interview and code each weigh at least as much as raw accuracy: build a defensible single agent with tools, schema validation, retries with caps, abstain/flag paths, and deterministic gates around it.
2. Keep an evaluation log of sample accuracy per change and what you reverted; narrate it in transcript and interview.
3. Provide a good justification for every row; never leave it generic.
4. Checkpoint/resume plus disk cache for API calls; test a fallback model.
5. Verify log.txt is being written and complete before the final hour. Run a mock interview at the end.
6. Be honest about AI help and limits.
