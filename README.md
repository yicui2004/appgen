# AppGen

LLM-driven front-end code generation agent for WebKit-based mobile runtime.

## Overview

AppGen generates complete, functional HTML/CSS/JavaScript mini-apps from one-sentence natural language descriptions. It uses a multi-phase pipeline:

1. **User Journey Generation** - Creates user flows from the prompt
2. **Runtime Test Generation** - Creates executable tests from journeys
3. **Code Generation** - Generates HTML/CSS/JS with iterative refinement
4. **Static Analysis** - Validates syntax and API compliance
5. **Runtime Execution** - Tests code in jsdom environment
6. **LLM Judge** - Scores code quality and correctness

## Features

- **Multi-provider LLM support** via LiteLLM (Gemini, OpenAI, Anthropic, etc.)
- **User preferences** learned and stored in ChromaDB vector store
- **Pattern retrieval** from successful past generations
- **Iterative refinement** based on test failures
- **RESTful API** with FastAPI

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt
npm install

# Set API key
export GEMINI_API_KEY=your_key_here

# Run server
python run.py
```

Server starts at http://localhost:8000

## API Usage

### Authentication (fake)

```bash
# Register
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "password"}'

# Login
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "password"}'
# Returns: {"token": "...", "user_id": "...", "email": "..."}
```

### Generate App

```bash
# Start generation
curl -X POST http://localhost:8000/api/generate \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Build a reaction-speed game that gets harder over time"}'

# Check status
curl http://localhost:8000/api/generate/GENERATION_ID \
  -H "Authorization: Bearer YOUR_TOKEN"

# View generated app
open http://localhost:8000/app/GENERATION_ID
```

### List Apps

```bash
curl http://localhost:8000/api/apps \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Preferences

```bash
# Get preferences
curl http://localhost:8000/api/preferences \
  -H "Authorization: Bearer YOUR_TOKEN"

# Set preference
curl -X POST http://localhost:8000/api/preferences \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"preference_type": "theme", "value": "dark"}'
```

## Project Structure

```
appgen/
├── src/
│   ├── agent/           # Agent core and tools
│   │   ├── core.py      # Main agent orchestration
│   │   ├── prompts.py   # LLM prompts
│   │   └── tools/       # Pipeline tools
│   ├── api/             # FastAPI routes
│   ├── providers/       # LiteLLM wrapper
│   ├── memory/          # ChromaDB vector store
│   ├── db/              # SQLite database
│   └── runtime/         # jsdom runner
├── config.yaml          # Model configuration
├── requirements.txt
├── package.json
└── run.py
```

## Configuration

Edit `config.yaml` to change models:

```yaml
models:
  code_gen: "gemini/gemini-3-pro-preview"  # or "gpt-4o"
  judge: "gemini/gemini-3-pro-preview"
  fast: "gemini/gemini-3-pro-preview"  # for runtime textGen
```

## Runtime APIs

Generated apps have access to these async global functions:

```javascript
// Persistence
const value = await getState(key);
await saveState(key, value);

// AI Generation
const text = await textGen({ prompt, systemPrompt?, maxTokens? });
const imageUrl = await imageGen({ prompt, size? });
```

Forbidden APIs: `fetch`, `localStorage`, `eval`, `new Function`

## License

MIT
