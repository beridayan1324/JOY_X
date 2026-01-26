# AI Agent - Phase 1

A secure local AI agent that can control a PC through explicit, whitelisted tools with filesystem, git, and safe web access capabilities.

## Features

### 🔒 Security First
- **No free-form shell execution** - All actions through explicit tools only
- **Whitelisted directories** - Filesystem access restricted to approved paths
- **Domain whitelisting** - Web access limited to approved domains
- **Request rate limiting** - Prevents excessive HTTP requests
- **Size limits** - File and response size restrictions
- **Comprehensive logging** - All actions logged with timestamps

### 🛠️ Available Tools

#### Filesystem Tools
- `read_file(path)` - Read text files within allowed directories
- `create_file(path, content, overwrite)` - Create/update files safely
- `list_dir(path)` - List directory contents

#### Git Tools
- `git_status(repo_path)` - Get repository status
- `git_commit(repo_path, message)` - Commit changes
- `git_push(repo_path, confirmed)` - Push to remote (requires confirmation)

#### Web Tools
- `web_search(query)` - Search the web via DuckDuckGo
- `fetch_url(url)` - Fetch webpage content
- `scrape_text(url)` - Extract clean text from webpages

## Installation

### Prerequisites
- Python 3.11 or higher
- pip

### Setup

1. **Clone or create the project directory:**
```bash
mkdir ai_agent
cd ai_agent
```

2. **Create virtual environment:**
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies:**
```bash
pip install gitpython requests beautifulsoup4 python-dotenv
```

4. **Configure permissions:**

Edit `permissions.json` to set your allowed directories and domains:

```json
{
  "allowed_base_dirs": [
    "/absolute/path/to/your/workspace"
  ],
  "max_file_size_kb": 1024,
  "allowed_git_repos": [
    "/absolute/path/to/your/repo"
  ],
  "allowed_domains": [
    "python.org",
    "docs.python.org",
    "example.com",
    "github.com"
  ],
  "max_http_requests_per_run": 10,
  "user_agent": "AI-Agent/1.0"
}
```

**Important:** Use absolute paths in `permissions.json`.

5. **Create logs directory:**
```bash
mkdir logs
```

## Usage

### Starting the Agent

```bash
python agent.py
```

### Example Commands

The agent uses a simple REPL interface:

```
ai> Search for the latest Python version
[LLM Processing...]
[Tool Selected]: web_search
[Arguments]: {"query": "latest Python version"}
[Result]: {...}

ai> Read the Python documentation homepage
[LLM Processing...]
[Tool Selected]: fetch_url
[Arguments]: {"url": "https://docs.python.org"}
[Result]: {...}

ai> Scrape the main content of example.com
[LLM Processing...]
[Tool Selected]: scrape_text
[Arguments]: {"url": "https://example.com"}
[Result]: {...}
```

### Exiting

Type `quit` or `exit` to stop the agent.

## Security Features

### What is BLOCKED:
- ❌ Filesystem access outside whitelisted directories
- ❌ Git operations on non-whitelisted repositories
- ❌ Web access to non-whitelisted domains (when whitelist configured)
- ❌ Access to localhost and internal IP addresses
- ❌ Binary file downloads
- ❌ JavaScript execution
- ❌ Files larger than configured size limit
- ❌ Excessive HTTP requests beyond limit
- ❌ Shell command execution
- ❌ eval/exec operations

### What is ALLOWED:
- ✅ Reading/writing text files in approved directories
- ✅ Git operations on approved repositories
- ✅ HTTP GET requests to whitelisted domains
- ✅ Web searching via DuckDuckGo
- ✅ Text scraping from approved websites
- ✅ All actions with comprehensive logging

## Architecture

```
ai_agent/
├── agent.py              # Main REPL and orchestration
├── tools/
│   ├── __init__.py       # Tools module
│   ├── filesystem.py     # Filesystem operations
│   ├── git_tools.py      # Git operations
│   └── web_tools.py      # Web access and scraping
├── permissions.json      # Security configuration
├── logs/
│   └── actions.log       # Action audit log
├── .env                  # Environment variables
├── .gitignore           # Git ignore rules
└── README.md            # This file
```

## LLM Integration

The current implementation includes a **mock LLM** for demonstration purposes. To integrate a real LLM:

### Option 1: OpenAI API

```python
import openai

def _call_llm(self, user_input: str) -> Dict[str, Any]:
    response = openai.ChatCompletion.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": user_input}
        ]
    )
    return json.loads(response.choices[0].message.content)
```

### Option 2: Anthropic Claude API

```python
import anthropic

def _call_llm(self, user_input: str) -> Dict[str, Any]:
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    response = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=1024,
        system=self.SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_input}]
    )
    return json.loads(response.content[0].text)
```

### Option 3: Local LLM (Ollama)

```python
import requests

def _call_llm(self, user_input: str) -> Dict[str, Any]:
    response = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": "llama2",
            "prompt": f"{self.SYSTEM_PROMPT}\n\nUser: {user_input}\n\nAssistant:",
            "stream": False
        }
    )
    return json.loads(response.json()["response"])
```

## Logging

All actions are logged to `logs/actions.log` in JSON format:

```json
{
  "timestamp": "2025-01-26T10:30:00",
  "user_input": "search for python",
  "tool": "web_search",
  "arguments": {"query": "python"},
  "result": {"success": true, ...},
  "success": true
}
```

## Testing

### Test Successful Operations:

```python
# After starting the agent, try:
ai> Search for the latest Python version
ai> List files in current directory
ai> Read README.md
```

### Test Security Blocks:

```python
# These should be blocked:
ai> Access /etc/passwd
ai> Fetch http://localhost:8000
ai> Download binary file
```

## Extending the Agent

### Adding New Tools

1. Create a new tool class in `tools/your_tool.py`
2. Add permissions in `permissions.json`
3. Register tool in `agent.py` tool registry
4. Update system prompt with new tool

### Modifying Permissions

Edit `permissions.json` and restart the agent. Changes take effect immediately.

## Troubleshooting

### "Permission denied" errors
- Check that paths in `permissions.json` are absolute
- Ensure directories exist and are readable
- Verify domain is in `allowed_domains` list

### "Request limit exceeded"
- Increase `max_http_requests_per_run` in `permissions.json`
- Or restart the agent to reset counter

### Import errors
- Ensure virtual environment is activated
- Run `pip install -r requirements.txt`

## Requirements

Create `requirements.txt`:
```
gitpython>=3.1.40
requests>=2.31.0
beautifulsoup4>=4.12.0
python-dotenv>=1.0.0
```

## License

This is educational software demonstrating secure AI agent architecture.

## Contributing

This is Phase 1 - a foundation for secure local AI agents. Future phases may include:
- Phase 2: Process management and system monitoring
- Phase 3: Database interactions
- Phase 4: Advanced workflows and multi-step tasks