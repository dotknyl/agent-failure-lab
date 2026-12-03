# Article outline: When AI Agents Call the Right Tools but Make Wrong Decisions

> Part of [the literature and feasibility investigation](README.md) "right tools, wrong decisions" (AgentProbe,
> 2026-12-03). It is not an empirical lab, and no experiment backs the article.

This is the plan for a later article. It is not the article, and it has not been approved for publication. Every
claim below names its sources and the scope it may not exceed. Source IDs (S1, P1, ...) refer to
[`SOURCES.md`](SOURCES.md); T1-T4 are in [`TRANSCRIPTS.md`](TRANSCRIPTS.md).

**Audience.** Developers who build or operate tool-using agents that take actions (support, coding, workflow) or
report outcomes (research, analytics).

**What the article can honestly say.**

- "The tools worked" does not mean "the decision was right".
- When a decision goes wrong, several different failures can look alike, and each has a different fix.
- For rules that code can check, current guidance puts the check in code, not in the prompt.
- What remains needs your own traces, diagnosed at the decision point.

**What it cannot say.**

- That this is a measured rate.
- That any intervention was tested here.
- That newer models do or do not still fail this way.

## Sections

### 1. The trap: the tools worked, the outcome was wrong

**Point.** Tool success and argument correctness are not decision correctness. Benchmarks that score end state
report agent success rates far below 100% on tasks with working tools.

**Evidence.**

- S1: GPT-4o pass^1 was 61.2 on retail and 35.2 on airline.
- S1: retail pass^8 < 25%.
- S1: reward 1 is "necessary but not sufficient".

**Scope.** One 2024 benchmark and model. Use it to illustrate why measurement matters, not as a current failure
rate.

### 2. Failures that look alike

**Point.** Introduce the eight types from README section 3, grouped for readers:

- Narrow decision failure and abstention failure.
- Premature decision and premature completion.
- Reporting failure.
- Ambiguous requirement, orchestration error, and missing information.

One sentence each, plus "what fixes it".

**Evidence.** The types are this assessment's working definitions, not an established taxonomy. Point to related
taxonomies (S1 categories, S12 archetypes) without claiming they match.

### 3. Case study: a rule that was in context, and a fact that wasn't

**Point.** In T1, the "call once; collect all items first" rule was in the prompt. The agent committed one item
without asking, and the tool refused the second call only after the first had committed. Label it a premature
decision, not ignored evidence.

**Lesson.** Some rules cannot be enforced by checking a single call. Gate the irreversible step on the
precondition, or require a confirmation step.

**Evidence.** T1 and S1.

**Scope.** One historical trial with a simulated user; 2 of 4 trials of this task passed. Say so in the text.

### 4. When the report contradicts the output

**Point.** User reports show coding agents claiming success against failing test output (T2-T4). These are
reporting failures, sometimes followed by a wrong commit or merge.

**Lesson.** Take the outcome from the machine signal (exit code, CI, DB state), not from the agent's narrative.

**Evidence.** T2-T4 and P2 ("ground truth from the environment").

**Scope.** User-reported, not reproduced, and a handful of cases from one vendor's tracker. Say nothing about
frequency or about one vendor relative to another.

### 5. Knowing when not to act

**Point.** Agents often act or answer when the evidence is insufficient.

**Evidence.**

- S4: GPT-4o invented a timestamp instead of stopping. Insufficient-information scores were low, and stronger
  models scored lower.
- S8: best paired accuracy 59.5%.
- S7: models answer instead of abstaining.

**Lesson.** Include paired should-act and should-abstain cases in your evaluation.

**Scope.** S4 covers 2024 models. S7 and S8 were read at abstract level; check them in full before quoting numbers.

### 6. What to move out of the model

**Point.** Rules that code can check (eligibility, state preconditions, permissions, environment boundaries)
belong in tool preconditions and gates. Risk-rate tools, and route high-risk actions to human approval.

**Evidence.**

- P1 (pp. 26, 27, 31) and P2.
- S1: "Some restrictions are implemented as checks in the API".
- P3: Replit's dev/prod separation, per press reports.

**Scope.** This is guidance and practice, not a measured effect. State that τ-bench did not evaluate code
enforcement.

### 7. What helps with judgments code cannot check

**Points.**

- A combined input-reformulation framework improved τ-bench consistency in one study (S5). It combines memory, a
  constraint checklist, tool suggestions and follow-up questions. Do not attribute the gain to rule restatement:
  in the paper's airline ablation, the constraint module alone scored below the function-calling baseline.
- Self-review without an external signal has weak or negative evidence (S6; S5's self-reflection baseline).
- Verification against an external signal is better supported (S6).

**Scope.** Each comes from one model or older models. Recommend testing on your own system, not adopting by
default.

### 8. How to diagnose your own agent

**Procedure.**

1. Open the exact request that produced the wrong action.
2. Ask whether the deciding fact and the rule were both present.
3. Classify the failure by type.
4. Fix by type.

**Evidence.** Extends [`DIAGNOSTIC_GUIDE.md`](../../experiments/context-retention/DIAGNOSTIC_GUIDE.md) to decisions
without compaction. S2 notes that common error taxonomies have no evidence-availability label.

### 9. Limits

State these plainly:

- No new experiment was run.
- The real-world cases are user reports.
- The evidence examined in detail uses 2023-2025 models; the one 2026 study (AgentAbstain) was read at abstract
  level.
- There is no claim about rates or about current models.

## Claims the article must not make

- That the narrow failure (deciding evidence present, then misused) is established or common. No source examined
  establishes a clean example:
  - ToolSandbox's first-match case is a premature decision.
  - Liu et al. do not show what evidence was available when each claim was written.
  - Context-retention R1 is an omission without a shown wrong decision.

  Frame the title's premise as a question the article examines.
- That rule restatement alone improved agent decisions (see S5's ablation).
- That any intervention "fixes" wrong decisions in general.
- That reasoning or verification models solve this, or fail at it, today. Nothing here tests current models.
- That coding agents misreport test results at some rate, or more often than other agents.
- That τ-bench's 25% "wrong decision" share applies to other models, domains or the updated tasks.
- That the context-retention mitigation hedge was a decision failure. It was an ambiguous requirement.
- That a model's explanation of its error shows why it erred.

## Before writing

- **Read in full anything cited for specifics.** S7 and S8 numbers, S11 ablations, and S3's error analysis if used.
- **Read the gemini-cli#4586 attachment** if the article mentions that incident. Otherwise leave it out.
- **Re-check every quote** against the primary source; the quotes were transcribed by a fetch tool.
- **Check whether newer versions of the guides or papers supersede the ones cited** (P1, P2, S1).
- **Confirm that T1's trial and turn numbers still hold** at the pinned commit (see the reproduction steps in
  `TRANSCRIPTS.md`).
