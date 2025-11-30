# AppGen Design Document

## The Central Challenge

Modern LLMs like Gemini 3 are powerful but unconstrained—they hallucinate APIs, ignore restrictions, and produce code that looks correct but fails at runtime. The central challenge is **restraining this power into functional, compliant code**.

## Solution: Hierarchical Prompt Growth

Rather than asking the LLM to generate code directly from a one-sentence prompt, we grow the prompt through structured stages:

```
User Prompt → User Journeys → Tests → Code Generation
```

### Stage 1: User Journeys
The LLM first interprets the requirement as concrete user interactions:
- "As a user, I tap the target and see my reaction time"
- "As a user, I see the difficulty increase after each round"

This grounds the abstract prompt in testable behaviors.

### Stage 2: Test Generation
Each journey becomes a test specification:
- DOM assertions: "element with class 'score' exists and displays a number"
- Interaction sequences: "click target → verify time displayed"

Tests define the contract before code exists.

### Stage 3: Code Generation
The LLM generates code with full context:
- Original prompt
- User journeys (what to build)
- Test specifications (how success is measured)
- API constraints (what's allowed/forbidden)

This hierarchy transforms a vague request into a well-specified task.

## Dynamic Verification Loop

The runtime verification environment (jsdom + mocked APIs) is expensive to build but provides critical feedback:

```
Generate → Static Analysis → Runtime Execution → LLM Judge → Iterate
```

**Key insight**: Lessons learned during evaluation directly improve prompt design:
- Runtime errors revealed missing `await` patterns → added to prompt constraints
- DOM failures showed missing structure → mandatory element requirements
- API misuse patterns → explicit forbidden API lists

The verification environment isn't just for scoring—it's a learning system that hardens the generation prompts over time.

## Iterative Refinement

When evaluation fails, the agent loops with accumulated context:
- Previous code + what failed
- Static analysis violations
- Runtime errors and console logs
- Judge feedback and suggestions

Each iteration carries forward lessons, typically converging in 2-3 rounds.

## Long-Term Memory Architecture

```
┌─────────────────────────────────────────────────────┐
│                   ChromaDB                          │
├─────────────────────┬───────────────────────────────┤
│   Code Patterns     │     User Preferences          │
│  (successful gens)  │   (learned styles)            │
└─────────┬───────────┴───────────────┬───────────────┘
          │                           │
          ▼                           ▼
    Semantic Search            Preference Lookup
    (prompt → similar          (user → theme,
     past successes)            colors, style)
          │                           │
          └───────────┬───────────────┘
                      ▼
              Context Injection
              (into generation prompt)
```

**Data Flow**:
1. New request arrives
2. Embed prompt → find similar successful patterns
3. Lookup user's learned preferences
4. Inject both as context for code generation
5. After successful generation (score ≥ 7), store new pattern

**Extensibility**: Collections are schema-flexible; new preference types or pattern metadata can be added without migrations.

## Tech Stack

| Requirement | Implementation |
|-------------|----------------|
| LLM Framework with model switching | LiteLLM (config.yaml model strings) |
| Code generation with API constraints | Structured prompts with allowed/forbidden lists |
| Static analysis | Regex-based pattern detection for forbidden APIs, await validation |
| Runtime evaluation | jsdom with mocked getState/saveState/textGen/imageGen |
| LLM-as-Judge | Separate judge prompt with scoring rubric (0-10 + subscores) |
| Short-term memory | Iteration context (previous code, errors, feedback) |
| Long-term memory | ChromaDB vector store (patterns + preferences) |
| Regeneration loop | Up to 3 iterations with accumulated feedback |

## Key Files

- `src/agent/core.py` - Orchestration and iteration loop
- `src/agent/tools/` - Journey, code generation, judge tools
- `src/runtime/jsdom_runner.js` - Runtime verification
- `src/memory/` - Vector store and preference manager
- `src/providers/llm.py` - LiteLLM abstraction

---

See [README.md](README.md) for setup and usage instructions.
