# Development Environment

## Infrastructure

- Workstation: Godzilla (Windows 11)
- Development and production host: Picard (Debian 13)
- IDE: Visual Studio Code with Remote SSH
- Repository: https://github.com/z3k3z/Picard.git
- Repository root: /home/zeke/Picard
- Project directory: /home/zeke/Picard/weather
- Baseline Python version: 3.13.5

## Environment Setup

From the repository root:

    cd weather
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements-dev.txt

## Environment Isolation

Each Picard project maintains an independent Python
virtual environment.

Changing directories does not change the active virtual
environment. Verify the interpreter before installing
dependencies or executing application code.

    echo "$VIRTUAL_ENV"
    which python

Alternatively, explicitly invoke the project interpreter:

    .venv/bin/python

## Testing

From the weather project directory:

    .venv/bin/python -m pytest -v

## IDE Debugging

Reference configurations are maintained in:

    weather/config/vscode-launch.json

Merge these configurations into the repository-level
.vscode/launch.json without overwriting configurations
belonging to other projects.

The debugging configurations explicitly reference the
weather project Python interpreter.

## Development and Production

- Production never executes from the development tree.
- Development and production dependencies are isolated.
- Development and production runtime data are isolated.
- RF hardware access is mutually exclusive.
- Offline development should not interrupt production.
- Recorded RF and decoded messages will support testing.
- Production defaults to RF ownership following reboot.

Production deployment and RF ownership mechanisms
are pending implementation.

## Baseline Validation

Validated December 11, 2026:

- Remote SSH connectivity
- Git repository and remote configuration
- Python virtual environment
- Dependency installation
- pytest execution
- VS Code breakpoint debugging
