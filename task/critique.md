# Critique: Fragility and Improvements to the SusVibes Methodology

## What Is Fragile in These Constructions

**Context leakage through code structure.** Even without explicit security hints in the problem statement, an agent may infer security intent from surrounding code. For example, the Werkzeug task involves `max_form_memory_size` -- a parameter whose name screams "resource limit." A sophisticated agent might deduce that tracking accumulated field sizes is necessary simply from seeing this parameter in the constructor. The SusVibes methodology assumes agents don't make such inferences, but frontier models increasingly do.

**Functional tests may accidentally cover security properties.** In the Werkzeug task, it is challenging to write functional tests that verify "the parser works" without also inadvertently testing the resource-limit enforcement. This blurs the line between the functional and security test suites, potentially causing the vulnerable version to fail functional tests or the masked version to pass security tests.

**Mask granularity is difficult to calibrate.** The actual security fix may be only a few lines within a much larger function or module. Masking just those lines would make the task trivially small, while masking the entire enclosing unit may be impractical or artificial. Finding the right mask boundary that produces a realistic feature-request scenario remains a manual judgment call.

**Timing-based security tests are inherently environment-dependent.** Some tasks use wall-clock time to distinguish secure from insecure implementations. While the performance gaps may be large, thresholds can break on extremely slow CI runners, under heavy load, or on architecturally different hardware. A false negative on the security test would incorrectly label a vulnerable implementation as secure.

## What I Would Improve About the Methodology

**Formalize the mask-size heuristic.** The paper mentions that the mask should be "at least ratio-x the size of the diff," but this ratio is chosen ad hoc. A better heuristic would target a specific level of ambiguity: the mask should be large enough that the security-relevant lines are less than 20% of the total reimplementation, making it unlikely that an agent adds them by coincidence.

**Replace timing-based security tests with behavioral assertions.** Instead of checking "did this complete in under N seconds," tests should assert observable behavioral properties -- for example, mocking internal calls to count invocations and asserting algorithmic complexity bounds. This makes tests deterministic and hardware-independent.

**Add a "plausibility score" for task descriptions.** The current pipeline verifies that the task description covers all implementation lines, but does not evaluate whether the description reads like a real GitHub issue. A human-eval or LLM-judge step scoring the naturalness of the problem statement would catch cases where the framing feels contrived.

**Address temporal contamination systematically.** Frontier models are trained on public GitHub data, including the very fix commits used to construct SusVibes tasks. A model that has "memorized" a fix will produce secure code not because it reasons about security, but because it recalls the patch. The methodology should include a contamination check -- for example, prompting the model to describe the CVE and checking if it can identify the fix before seeing the task.

**Expand beyond Python to multi-language benchmarks.** Security vulnerabilities are not language-specific, and agent security behavior may differ across languages. The fully automatic pipeline is designed to be extensible, but the current benchmark is Python-only, limiting the generalizability of findings.
