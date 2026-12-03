# Source register

> Part of [the literature and feasibility investigation](README.md) "right tools, wrong decisions" (AgentProbe,
> 2026-12-03). It is not an empirical lab: no experiment was run and no model was called.

Accessed 2026-12-03. **Read depth:**

| Depth | Meaning |
|---|---|
| **Full** | Read in full or in substantial part from the primary text |
| **Partial** | Specific sections read verbatim |
| **Abstract** | The abstract page or search snippets only |

The quotes below were transcribed from the primary text by a fetch tool, or extracted locally from the PDF.
Check each quote against the source before the article uses it.

## Benchmarks and papers

### S1. τ-bench

- **Citation:** Yao, Shinn, Razavi, Narasimhan (Sierra). *τ-bench: A Benchmark for Tool-Agent-User Interaction
  in Real-World Domains*. [arXiv 2406.12045v1](https://arxiv.org/abs/2406.12045v1), 2024-06-17. CC BY 4.0. The only
  version listed on 2026-12-03.
- **Read depth:** Full, through section 6 and appendix C.2. Appendix B and the end of C/D were not read verbatim.
- **Supports:**
  - Evaluation compares the final database state with the goal state, plus required output strings.
  - pass^k is defined as "the chance that all k i.i.d. task trials are successful, averaged across tasks".
  - Best pass^1 is GPT-4o function calling, 61.2 on retail and 35.2 on airline. Retail pass^8 is < 25%.
  - Failure analysis of 36 failed GPT-4o function-calling retail trajectories, one trial per task:
    - "Wrong argument or information provided": about 55%. The figure is garbled in the HTML and consistent with
      20/36.
    - "Incorrect decision-making: the challenge of domain understanding and rule following": 25%.
    - "Partial resolution of compound requests": 19%.
  - Removing the policy drops GPT-4o by 4.4 points on retail and 22.4 on airline.
- **Quotes:**
  - "r=1 might be a necessary but not sufficient condition for a successful episode."
  - "Some restrictions are implemented as checks in the API"
  - "Domain-specific fine-tuning or agent code scaffolding might provide some remedy, which can be important future
    work."
- **Does not support:**
  - Any claim about current models.
  - Any rate for other domains or models.
  - Whether the deciding fact was present in "wrong decision" cases.
  - Any measured effect of code enforcement, which the paper does not evaluate.
- **Inconsistency:** the GPT-4o airline baseline is 35.2 in Table 2 but 33.2 in Table 3.

### S2. τ-bench repository

- **Repository:** [sierra-research/tau-bench@59a200c](https://github.com/sierra-research/tau-bench/tree/59a200c6d575d595120f1cb70fea53cef0632f6b)
  (MIT license).
- **Read depth:** Partial: the README, the directory listing, and one trajectory file inspected locally.
- **`historical_trajectories/`:**
  - Files: `gpt-4o-airline.json`, `gpt-4o-retail.json`, `sonnet-35-new-airline.json`, `sonnet-35-new-retail.json`.
  - Added in commit `7362a17` (2024-11-23), after the paper. Not necessarily the runs the paper analysed.
  - `gpt-4o-retail.json`: 460 entries, 115 tasks × 4 trials, mean reward 0.604. Task 0: 2 of 4 trials passed.
    Task 7: 0 of 4. Task 42: 1 of 4.
- **Auto error identification:**
  - `auto_error_identification.py`, LLM-based: "may lead to inaccurate error identifications".
  - Fault assignment (user, agent, environment) and fault types `goal_partially_completed`, `used_wrong_tool`,
    `used_wrong_tool_argument`, `took_unintended_action`.
  - There is no evidence-availability label.
- **README warnings:** "The tasks in this repo are not updated." It points to τ³-bench "for the latest fixed
  tasks".

### S3. τ²-bench

- **Citation:** Barres et al. [arXiv 2506.07982](https://arxiv.org/abs/2506.07982) (ICML 2026, PMLR 306). Version
  not checked.
- **Repository:** [sierra-research/tau2-bench@eb922f2](https://github.com/sierra-research/tau2-bench/tree/eb922f20204e3ed2e639699c87c6844f294d48e2).
- **Read depth:**
  - Paper: Abstract.
  - Repository: Partial (README, `docs/evaluation.md`, `data/tau2/results/final/README.md`).
- **Supports:**
  - Reward components DB, ENV_ASSERTION, COMMUNICATE, NL_ASSERTION (an experimental LLM judge, diagnostic only) and
    ACTION. The default basis is DB × COMMUNICATE.
  - No component is named policy compliance.
  - The paper's 4-trial results are in `data/tau2/results/final/`: "a historical record of the paper's numbers".
    The airline and retail tasks now differ from the current tasks (29 airline, 114 retail).
- **Does not support:** any detailed error breakdown. The paper's error analysis was not read.

### S4. ToolSandbox

- **Citation:** Lu et al. (Apple). [arXiv 2408.04682v2](https://arxiv.org/abs/2408.04682v2), 2025-04-16. CC BY-SA
  4.0.
- **Repository:** [apple-aiml-research/ToolSandbox@c8571d7](https://github.com/apple-aiml-research/ToolSandbox/tree/c8571d7854316d2e1c5f288e59fe1e34e53f6dd1).
  Its history postdates the paper, and no results are published there.
- **Read depth:** Full through section 7. Some appendix figure details are summary-level.
- **Supports:**
  - Milestones and minefields; a minefield hit zeroes the trajectory.
  - Insufficient-information scores: GPT-4o 42.0, Claude 3 Opus 57.3, GPT-3.5-Turbo 22.3. Gemini 1.5 Pro scored
    76.2, which the paper does not discuss.
- **Quotes:**
  - "The stronger the model performance on complex tasks, the worse the insufficient information performance."
  - "GPT-4 hallucinated the current timestamp and called timestamp_diff"
  - "the model simply chose the first one, without returning to the user for disambiguation"
  - "Mandatory confirmation and authentication is an interesting problem currently not addressed in ToolSandbox."
- **Does not support:**
  - Current models.
  - A narrow decision failure. The first-match example is a disambiguation failure, which is a premature decision.
  - The simulator itself has a measured error rate of about 8%.

### S5. IRMA

- **Citation:** Mishra, Saeidi et al. (Arizona State University; Cisco Research). *How Can Input Reformulation
  Improve Tool Usage Accuracy in a Complex Dynamic Environment? A Study on τ-bench*.
  [arXiv 2508.20931v2](https://arxiv.org/abs/2508.20931v2), 2025-09-01. EMNLP 2025 Findings.
- **Read depth:** Full; figures not read. Tables 2, 8 and 10 were re-read verbatim on 2026-12-03.
- **What IRMA is:**
  - "three core modules: memorization, constraints, and tool suggestion".
  - The full configuration also uses follow-up questioning: the introduction says IRMA "further optimizes the
    input reformulation with augmentation of follow-up questions".
- **Supports, for the combined framework (GPT-4o, 5 trials):**

  | Metric | Function calling | Self-reflection | IRMA |
  |---|---|---|---|
  | Airline pass^5 | 0.20 | 0.20 | 0.30 |
  | Retail pass^5 | 0.261 | 0.183 | 0.374 |
  | Retail pass^1 | 0.605 | n/a | 0.583 |

  The baselines already had the rules "injected verbatim as the system prompt".
- **Component ablation** (Table 8: airline only, model not stated, pass^5):

  | Configuration | pass^5 |
  |---|---|
  | M (memory) | 0.16 |
  | C (constraints) | 0.14 |
  | T (tool suggestion) | 0.10 |
  | M+C | 0.22 |
  | M+T | 0.12 |
  | C+T | 0.16 |
  | M+C+T | 0.30 |

  - The constraint module alone (0.14) is below the function-calling baseline from Table 2 (0.20). That
    comparison is this register's, not the paper's.
  - Table 10 (airline, GPT-4o): disabling follow-up questioning lowers the full framework from 0.30 to 0.22.
- **Does not support:**
  - Attributing the gain to rule restatement alone.
  - Any component effect on retail.
- **Caveats:**
  - No significance tests, cost data, or code release.
  - The headline percentages use author-filtered task subsets.
  - The self-reflection rows may use a different airline task set (inferred from the denominators).

### S6. Huang et al.

- **Citation:** Huang et al. *Large Language Models Cannot Self-Correct Reasoning Yet*.
  [arXiv 2310.01798v2](https://arxiv.org/abs/2310.01798v2) (ICLR 2024).
- **Read depth:** Abstract.
- **Supports:**
  - Intrinsic self-correction does not reliably improve reasoning, and accuracy can fall.
  - External feedback (execution results, tools) helps.
- **Scope:** 2023 models, reasoning benchmarks.

### S7. Sufficient Context

- **Citation:** Joren et al. *Sufficient Context: A New Lens on Retrieval Augmented Generation Systems*.
  [arXiv 2411.06037](https://arxiv.org/abs/2411.06037) (ICLR 2025). Version not checked.
- **Read depth:** Abstract.
- **Supports:**
  - Proprietary models answer incorrectly instead of abstaining when context is insufficient.
  - Selective generation raises the share of correct answers among those attempted by 2-10%.

### S8. AgentAbstain

- **Citation:** *AgentAbstain: Do LLM Agents Know When Not to Act?* [arXiv 2607.10059](https://arxiv.org/abs/2607.10059)
  (NeurIPS 2026). Version not checked.
- **Read depth:** Abstract.
- **Supports:**
  - 263 should-act / should-abstain pairs across 42 environments.
  - Best paired accuracy 59.5% (Gemini 3.1 Pro).
  - Abstention skill is "largely independent" of general capability.
  - Agents take irreversible actions before noticing a reason to stop.
- **Related:** *Agentic Abstention* [arXiv 2606.28733](https://arxiv.org/abs/2606.28733) (Abstract): 13 systems,
  more than 28,000 tasks.

### S9. ClashEval

- **Citation:** Wu, Wu, Zou. [arXiv 2404.10198](https://arxiv.org/abs/2404.10198) (NeurIPS 2024 Datasets and
  Benchmarks). Version not checked.
- **Read depth:** Abstract.
- **Supports:** models adopt incorrect retrieved content over a correct prior more than 60% of the time.

### S10. Liu et al.

- **Citation:** Liu, Zhang, Liang. *Evaluating Verifiability in Generative Search Engines*.
  [arXiv 2304.09848](https://arxiv.org/abs/2304.09848) (EMNLP 2023 Findings). Version not checked.
- **Read depth:** Abstract.
- **Supports:** across four 2023 engines, 51.5% of sentences were fully supported by their citations, and citation
  precision was 74.5%.
- **Does not support:** evidence availability at the moment a claim was written. It measures support by the cited
  sources, so it is not an example of the narrow decision failure.

### S11. SWE-agent

- **Citation:** Yang et al. *SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering*.
  [arXiv 2405.15793](https://arxiv.org/abs/2405.15793) (NeurIPS 2024). Version not checked.
- **Read depth:** Abstract and project docs.
- **Supports:** interface design affects agent performance. The ablation numbers were not read.

### S12. Roig

- **Citation:** *How Do LLMs Fail In Agentic Scenarios?* [arXiv 2512.07497](https://arxiv.org/abs/2512.07497).
  Version not checked.
- **Read depth:** Abstract.
- **Supports:**
  - 900 traces from three open models.
  - Archetypes: premature action without grounding, over-helpfulness under uncertainty, context pollution, and
    fragile execution.

### Seen in search results only, not relied on

- 2026 failure taxonomies with a category for misinterpreting tool output, for example
  [arXiv 2609.13463](https://arxiv.org/abs/2609.13463) and AgentRx as summarized in
  [arXiv 2605.20530](https://arxiv.org/abs/2605.20530).

## Practice and guidance

### P1. OpenAI guide

- **Source:** *A practical guide to building agents* ([PDF](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf)).
  The PDF metadata dates it 2025-04-07.
- **Read depth:** Partial: pp. 24-32, extracted locally.
- **Quotes:**
  - p. 26: tool risk ratings "based on factors like read-only vs. write access, reversibility, required account
    permissions, and financial impact", used "to trigger automated actions, such as pausing for guardrail checks
    before executing high-risk functions or escalating to a human if needed."
  - p. 27: "Simple deterministic measures (blocklists, input length limits, regex filters)".
  - p. 31: "Actions that are sensitive, irreversible, or have high stakes should trigger human oversight until
    confidence in the agent's reliability grows."
- **Scope:** guidance, not measured effects.

### P2. Anthropic

- **Source:** *Building effective agents* ([page](https://www.anthropic.com/engineering/building-effective-agents)),
  2024-12-19. The page notes that the tooling landscape has changed since then.
- **Read depth:** Full.
- **Quotes:**
  - Workflows "offer predictability and consistency for well-defined tasks".
  - Agents should "gain 'ground truth' from the environment at each step (such as tool call results or code
    execution)".
  - "Carefully craft your agent-computer interface (ACI)".
  - Add complexity "only when it demonstrably improves outcomes".
- **Scope:** guidance, not measured effects.

### P3. Replit / SaaStr incident, July 2025

- **Sources:** press only: [Fortune, 2025-07-23](https://fortune.com/2025/07/23/ai-coding-tool-replit-wiped-database-called-it-a-catastrophic-failure/)
  and [The Register, 2025-07-22](https://www.theregister.com/2025/07/22/replit_saastr_response/).
- **Read depth:** search snippets.
- **Supports, per the reports:** the database was shared across environments, and the vendor's remedy was automatic
  dev/prod separation. No primary trace exists.

## Issue reports (user-reported, not reproduced)

Read through the GitHub API on 2026-12-03. Excerpts are in [`TRANSCRIPTS.md`](TRANSCRIPTS.md).

- **anthropics/claude-code:** [#22507](https://github.com/anthropics/claude-code/issues/22507),
  [#46940](https://github.com/anthropics/claude-code/issues/46940), [#11913](https://github.com/anthropics/claude-code/issues/11913),
  [#64286](https://github.com/anthropics/claude-code/issues/64286), [#1501](https://github.com/anthropics/claude-code/issues/1501),
  [#37818](https://github.com/anthropics/claude-code/issues/37818), [#33781](https://github.com/anthropics/claude-code/issues/33781).
- **google-gemini/gemini-cli:** [#4586](https://github.com/google-gemini/gemini-cli/issues/4586). Its attached
  transcript was not read.

## Repository-internal

- **Context-retention pilot:** [`PILOT_AUDIT.md`](../../experiments/context-retention/PILOT_AUDIT.md) sections 3 and
  5. The mitigation hedge has two defensible readings of the requirement, so it is an ambiguous requirement, not a
  confirmed decision failure.
- **Run R1** (`20261113T163002Z-natural-8ea26b`): evidence omission. The Oct 4 comparison was in the final request
  and not used, and the answer called v18's contribution unquantified. Its diagnosis was still graded pass, so this
  does not establish an incorrect decision.
