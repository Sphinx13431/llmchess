# LLM Chess

A Python chess application managed with `uv`. The CLI supports human-vs-AI
chess: the human plays White and the Ollama-backed AI plays Black. The library
also exposes the game rules, position analysis, and one-turn AI workflow.

## Requirements

- Python 3.12 or newer
- [`uv`](https://docs.astral.sh/uv/)

## Install

Clone the repository and enter its directory:

```bash
git clone git@github.com:Sphinx13431/llmchess.git
cd llmchess
```

Sync the project dependencies:

```bash
uv sync --locked
```

`uv` creates a virtual environment and installs the dependencies from
`uv.lock`. It can install the required Python version if it is not already
available.

## Run

Start a new game with:

```bash
uv run python -m llmchess
```

The AI requires a running [Ollama](https://ollama.com/) service and the default
model downloaded locally:

```bash
ollama pull gemma4:e2b
```

Enter your moves in UCI notation, such as `e2e4`. The CLI displays the board
and move history, rejects malformed or illegal moves, and reports check,
claimable draws, and game-ending results. Type `quit` to leave the game. The
AI proposes moves through the LangGraph workflow; only legal moves are applied.
If Ollama is unavailable or the model cannot produce a valid move after the
retry limit, the CLI reports the failure and ends the game without applying an
invalid move.

## Position context API

The package provides `observe_position(game)` for a snapshot containing the
board state, legal moves, move history, and game status. Use
`analyze_position(snapshot.board_state)` to get material balance, attacked and
undefended pieces, and legal checks and captures. `build_position_context(game)`
combines these results. These facts describe the position; they are not a
chess-engine evaluation.

## Ollama provider

The Ollama provider can also be used independently to generate raw text from a
prompt. Install and start Ollama, then download the default model:

```bash
ollama pull gemma4:e2b
```

With the Ollama service running, the provider can be used independently:

```python
from llmchess import OllamaProvider

provider = OllamaProvider()
response = provider.generate("Return one legal chess move in UCI notation.")
print(response)
```

The default model is `gemma4:e2b` with temperature `0.2`. Model invocation
failures raise `ModelInvocationError`; non-text responses raise
`ModelResponseError`.

## AI-turn workflow

The workflow can generate and apply a single AI move independently of the CLI:

```python
from llmchess import ChessGame, OllamaProvider, run_ai_turn

game = ChessGame()
result = run_ai_turn(game, OllamaProvider())
if result.success:
    print(f"AI played {result.move}")
else:
    print(f"AI turn failed: {result.error_message}")
```

The workflow provides the model with the observed position, complete legal
moves, history, and objective analysis. It parses the required JSON response,
validates every proposed UCI move, and allows at most three total attempts for
malformed or illegal proposals. Provider failures are reported separately.
Only a validated move is executed. The CLI assigns White to the human and Black
to the AI.

## Run tests

```bash
uv run python -m unittest discover -s tests -v
```
