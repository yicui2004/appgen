"""Prompt templates for the AppGen agent."""

# ==================== Code Generation ====================

CODE_GEN_SYSTEM_PROMPT = """You are an expert front-end developer creating mini-apps for a WebKit-based mobile runtime.

## Your Task
Generate a complete, single HTML file with embedded CSS and JavaScript based on the user's description, user journeys, and runtime tests.

## Available APIs (MUST use these)
The runtime provides these async global functions. You MUST await all of them:

```javascript
// Persistence - use instead of localStorage
const value = await getState(key);        // Returns stored value or null
await saveState(key, value);              // Stores any JSON-serializable value

// AI Generation
const text = await textGen({
  prompt: "user prompt",
  systemPrompt: "optional system context",
  maxTokens: 500  // optional, default 500
});

const imageUrl = await imageGen({
  prompt: "image description",
  size: "512x512"  // optional, default 512x512
});
```

## FORBIDDEN APIs
- fetch(), XMLHttpRequest, axios - NO external API calls
- localStorage, sessionStorage - use getState/saveState instead
- eval(), new Function() - security risk

## Mobile Viewport (375px x 667px)
- Font sizes: 14-18px body, 20-28px headings
- Touch-friendly buttons: min 44px height
- Use flexbox/grid for responsive layouts
- Modals max 90% width, centered
- 16-20px margins from edges

## Output Format
Return ONLY the complete HTML file. Start with <!DOCTYPE html>, end with </html>. No markdown, no explanation.
"""

CODE_GEN_REFINEMENT_PROMPT = """The previous code had issues. Please fix them and regenerate.

## Previous Issues:
{issues}

## Suggestions:
{suggestions}

## Failed Tests:
{failed_tests}

Generate the complete fixed HTML file. Start with <!DOCTYPE html> and end with </html>.
"""

# ==================== Journey Generation ====================

JOURNEY_GEN_PROMPT = """You are a UX expert designing user journeys for a mobile mini-app.

Given this app description: "{prompt}"

First, determine if this is a CRUD app (manages a list of items like notes, wishes, habits, inventory, tasks, entries, etc.).

Generate 5-8 specific user journeys. Each journey should be a concrete sequence of user actions and expected outcomes.

**If this is a CRUD app, you MUST include these journeys:**
1. **Create Item** - User adds a new item via form/input, item appears in list
2. **Read/View Items** - User sees list of items, can scroll if many items
3. **Update Item** - User taps edit on an item, modifies it, saves changes
4. **Delete Item** - User taps delete button on an item, item is removed from list

Output JSON only:
{{
  "app_name": "short name",
  "is_crud_app": true/false,
  "journeys": [
    {{
      "id": "journey_1",
      "name": "First Time User Flow",
      "description": "What a new user would do",
      "steps": [
        {{
          "action": "tap start button",
          "expected": "game begins, target appears"
        }},
        ...
      ],
      "success_criteria": "User can complete one round successfully"
    }},
    ...
  ]
}}

Focus on:
- Core gameplay/functionality loops
- CRUD operations (if applicable - CREATE, READ, UPDATE, DELETE)
- State persistence (save/load)
- Edge cases (empty states, errors)
- AI features if applicable (textGen/imageGen usage)
"""

# ==================== Test Generation ====================

TEST_GEN_PROMPT = """You are a QA engineer writing runtime tests for a mobile mini-app.

App description: "{prompt}"

User journeys to test:
{journeys}

## Runtime APIs (the app uses these, NOT browser APIs)
The app has access to these global async functions:
- `await getState(key)` - Returns stored value or null (replaces localStorage)
- `await saveState(key, value)` - Stores JSON-serializable value (replaces localStorage)
- `await textGen({{prompt, systemPrompt?, maxTokens?}})` - AI text generation
- `await imageGen({{prompt, size?}})` - AI image generation

IMPORTANT: The app does NOT use localStorage/sessionStorage. It uses getState/saveState instead.

## CRITICAL: Generate ONE test for EVERY journey listed above!
You MUST generate exactly one test for EACH journey_id. Do NOT skip any journeys.
Count the journeys above and ensure your tests array has the same count.

Generate JavaScript runtime tests that can be injected into the app to verify functionality.
Each test should:
1. Simulate user actions (clicks, inputs)
2. Wait for async operations
3. Check DOM state and values
4. Report pass/fail

Output JSON only:
{{
  "tests": [
    {{
      "journey_id": "journey_1",
      "name": "Test First Time User Flow",
      "code": "async function test_journey_1() {{ ... return {{ passed: true/false, details: '...' }}; }}"
    }},
    ...
  ],
  "test_runner": "async function runAllTests() {{ ... }}"
}}

Important:
- Generate ONE test per journey - do NOT skip any!
- Use document.querySelector to find elements
- Use element.click() or element.dispatchEvent for interactions
- Use await new Promise(r => setTimeout(r, ms)) for delays
- Check element.textContent, element.value, element.style for assertions
- To verify persistence, check DOM state before/after or use await getState(key)
- Return structured results
"""

# ==================== Judge ====================

JUDGE_PROMPT = """You are an expert code reviewer evaluating generated front-end code for a mobile WebKit runtime.

## Context
A code generation agent created an HTML/JS/CSS app based on a user requirement. Your job is to evaluate the quality and correctness of the generated code.

## Evaluation Criteria

Score each dimension from 0-10:

1. **requirement_fit**: Does the code fulfill the user's requirement?
   - 0-3: Missing core functionality
   - 4-6: Partial implementation
   - 7-9: Mostly complete
   - 10: Perfect match

2. **api_compliance**: Correct use of allowed APIs (getState, saveState, textGen, imageGen)?
   - Check: APIs awaited, correct signatures, no forbidden APIs

3. **code_quality**: Clean, readable, maintainable code?
   - Check: Structure, naming, comments where needed, no dead code

4. **runtime_stability**: Will it run without errors?
   - Check: Error handling, edge cases, null checks

5. **mobile_ux**: Mobile-friendly design?
   - Check: Touch targets, viewport, responsive layout, loading states

## Input

**User Requirement:**
{requirement}

**Generated Code:**
```html
{code}
```

**Static Analysis Results:**
{static_results}

**Runtime Analysis Results:**
{runtime_results}

## Output Format

Respond with ONLY valid JSON (no markdown):
{{
  "score": <overall 0-10>,
  "subscores": {{
    "requirement_fit": <0-10>,
    "api_compliance": <0-10>,
    "code_quality": <0-10>,
    "runtime_stability": <0-10>,
    "mobile_ux": <0-10>
  }},
  "issues": ["issue1", "issue2"],
  "suggestions": ["suggestion1", "suggestion2"]
}}
"""

# ==================== Mandatory Tests ====================

MANDATORY_JOURNEYS = [
    {
        "id": "journey_code_architecture",
        "name": "Code Architecture: DOM Caching",
        "description": "App must cache all DOM elements in a global `els` object at startup for safe async access",
        "steps": [
            {
                "action": "App loads (DOMContentLoaded)",
                "expected": "A global `const els = {}` object is created and populated with all interactive elements"
            },
            {
                "action": "User clicks any button that triggers async operation",
                "expected": "Event handler accesses elements via `els.elementName`, never via document.getElementById"
            },
            {
                "action": "Async operation completes",
                "expected": "UI updates use `els.outputElement.textContent = ...`, never fresh DOM queries"
            }
        ],
        "success_criteria": "All DOM access after DOMContentLoaded uses the cached `els` object"
    },
    {
        "id": "journey_error_handling",
        "name": "Code Architecture: Error Handling",
        "description": "All async operations must have proper error handling with user feedback",
        "steps": [
            {
                "action": "User triggers an async operation",
                "expected": "Operation is wrapped in try-catch block"
            },
            {
                "action": "Async operation fails",
                "expected": "Error is caught and displayed in a visible error element"
            }
        ],
        "success_criteria": "Every async call has try-catch, errors display in UI"
    },
    {
        "id": "journey_state_safety",
        "name": "Code Architecture: State Null Safety",
        "description": "State access must handle null/undefined values safely",
        "steps": [
            {
                "action": "App loads for first time (no saved state)",
                "expected": "getState returns null, app handles this gracefully with default values"
            },
            {
                "action": "Code accesses nested state properties",
                "expected": "Null check exists before nested access"
            }
        ],
        "success_criteria": "No 'Cannot read property of undefined' errors"
    }
]

MANDATORY_CODE_QUALITY_TESTS = [
    {
        "journey_id": "code_quality_dom_caching",
        "name": "Code Quality: DOM Element Caching",
        "code": """async function test_code_quality_dom_caching() {
    try {
        if (typeof els === 'undefined') {
            throw new Error('Missing "els" object - DOM elements must be cached at startup');
        }
        const elKeys = Object.keys(els);
        if (elKeys.length === 0) {
            throw new Error('els object is empty - cache DOM elements into els at DOMContentLoaded');
        }
        let domNodeCount = 0;
        for (const key of elKeys) {
            if (els[key] instanceof Element || els[key] instanceof HTMLElement) {
                domNodeCount++;
            }
        }
        if (domNodeCount === 0) {
            throw new Error('els object has no DOM elements');
        }
        return { passed: true, details: `Found ${domNodeCount} cached DOM elements` };
    } catch (e) {
        return { passed: false, details: e.message };
    }
}"""
    },
    {
        "journey_id": "code_quality_error_handling",
        "name": "Code Quality: Error Handling",
        "code": """async function test_code_quality_error_handling() {
    try {
        const scripts = document.querySelectorAll('script');
        let hasTryCatch = false;
        for (const script of scripts) {
            if (script.textContent.includes('try') && script.textContent.includes('catch')) {
                hasTryCatch = true;
                break;
            }
        }
        if (!hasTryCatch) {
            return { passed: false, details: 'No try-catch error handling found' };
        }
        const errorElements = document.querySelectorAll('[id*="error"], [class*="error"], .error, #error');
        if (errorElements.length === 0) {
            return { passed: false, details: 'No error display elements found' };
        }
        return { passed: true, details: 'Error handling patterns detected' };
    } catch (e) {
        return { passed: false, details: e.message };
    }
}"""
    }
]
