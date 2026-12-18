# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository Purpose

This is a personal collection of Claude Code plugins. Plugins extend Claude Code's functionality through custom tools, hooks, and integrations via the Claude Code plugin system.

## Development Commands

Most plugins are markdown-only and need no build step, but `obsidian-excalidraw` and `devpod-supervisor` ship Python with their own test suites. Key operations:

- **Validate marketplace structure**: Ensure `.claude-plugin/marketplace.json` is valid JSON
- **Test plugin locally**: Use `/plugin marketplace add <path-to-this-repo>` to add this marketplace
- **Install plugin**: Use `/plugin install <plugin-name>@sjungling-plugins` to test installation
- **Validate agent/command syntax**: Check YAML frontmatter in markdown files is properly formatted
- **Bump plugin version**: Always increment `version` in `plugins/<plugin-name>/.claude-plugin/plugin.json` when making any changes to a plugin. Claude Code won't detect updates on reinstall without a version bump.
- **Run devpod-supervisor tests**: `PYTHONDONTWRITEBYTECODE=1 uv run --python 3.12 --with pytest python -m pytest plugins/devpod-supervisor/tests -p no:cacheprovider`
- **Run plugin tests**: `cd plugins/obsidian-excalidraw && uv run --python 3.12 --with pytest --with excaligen==0.11.14 python -m pytest tests/ -v` (obsidian-excalidraw only; must run unsandboxed)

## Architecture

### Plugin Marketplace Structure

The repository uses a marketplace configuration (`.claude-plugin/marketplace.json`) that:
- Defines the plugin root location (`plugins/` directory at repository root)
- Lists each plugin by `name` and `source`; version, description, and components live in the plugin's own `.claude-plugin/plugin.json` and directories
- Enables plugin installation via `/plugin install <name>@sjungling-plugins`

### Plugin Component Types

Each plugin can contain:
- **Agents** (`agents/` subdirectory): Custom agent definitions with specialized prompts and behaviors
- **Commands** (`commands/` subdirectory): Slash command implementations that execute workflows
- **Skills** (`skills/` subdirectory): Reusable prompt templates that Claude automatically invokes based on context
- Components are defined in markdown files with YAML frontmatter (skills and agents require frontmatter, commands don't)

### Current Plugins

**swift-engineer** (`plugins/swift-engineer/`):
- Skill: `ios-swift-expert` - Elite iOS and macOS development expertise that automatically activates when working with Swift, SwiftUI, UIKit, Xcode projects, or Apple frameworks
- Command: `/build-and-run [scheme] [destination]` - Builds, fixes build errors, launches, and verifies the app started (console-output check). Prefers Apple's Xcode MCP server (`mcp__xcode__*`, Xcode 26+) over `xcodebuild`/`simctl`, falling back to the CLI when it's unavailable. Simulator vs. macOS is purely a run-destination choice. Verified tool list, behaviours, and CLI fallback table live in `commands/references/xcode-mcp.md`.
- Command: `swift-lint.md` - Runs swift-format for code formatting and linting
- Command: `generate-docs.md` - Builds symbol graph documentation via xcodebuild docbuild, extracts .symbolgraph.json files to .build/symbol-graphs/, and updates the target project's CLAUDE.md with jq query examples for LLM-friendly API discovery

**cli-developer** (`plugins/cli-developer/`):
- Agent: `cli-ux-designer.md` - Expert CLI/TUI design consultant for command structure, visual design, accessibility, and UX patterns

**technical-writer** (`plugins/technical-writer/`):
- Skill: `technical-writer` - Expert in technical documentation (README, API docs, guides, tutorials, quickstarts, specs, release notes) that automatically activates when working with .md files in docs/ directories or README files
- Skill: `pdf-generation` - Generate a PDF book from a directory of ordered markdown chapters using pandoc and weasyprint. Includes print-optimized CSS, table of contents, and inter-chapter link resolution.
- Command: `/technical-overview [output-dir]` - Create or update a comprehensive Beej's-Guide-style technical manual with parallel chapter writing via teammates, then generate a PDF
- Command: `/walkthrough [path-to-source]` - Generate a code walkthrough using showboat
- Command: `/save-to-obsidian [vault] [topic]` - Save the current spec/plan/session summary to Obsidian as a design note. Auto-discovers superpowers specs/plans or a Claude plan file (falls back to a conversation summary), resolves the target vault/folder/tag conventions from existing notes, then writes through `write-markdown-to-vault.js` (never the `Write` tool) since iCloud-synced vaults are TCC-protected against direct filesystem access.
- Agent: `technical-writer.md` - Legacy agent implementation (prefer skill for automatic activation)
- Skill: `obsidian-vault-manager` - iCloud-safe, verified writes into Obsidian vaults. Layers on the official `obsidian:obsidian-cli` and `obsidian:obsidian-markdown` skills, which own general CLI and syntax guidance.
- Script: `skills/obsidian-vault-manager/scripts/write-markdown-to-vault.js` - Reliable CLI-based writer for markdown notes into iCloud-synced (or any) vault: chunks payloads under the CLI's ~10KB IPC ceiling, filters banner noise, retries transient errors, verifies via read-back. Must run unsandboxed.

**git-tools** (`plugins/git-tools/`):
- Skill: `git-bisect-debugging` - Systematic workflow for using git bisect to identify which commit introduced a bug. Supports automated test scripts, manual verification, and hybrid approaches with subagent architecture for isolated execution. Integrates with superpowers:systematic-debugging for root cause analysis.

**obsidian-excalidraw** (`plugins/obsidian-excalidraw/`):
- Skill: `obsidian-excalidraw` - Generate `.excalidraw` diagrams programmatically and embed them in Obsidian notes. Writes a throwaway Python script per diagram using the `excaligen` SDK (pinned, PEP 723 self-invoking via `uv`), then writes to the vault via the Obsidian CLI.
- Script: `skills/obsidian-excalidraw/scripts/obsidian_preset.py` - Obsidian-safe scene defaults and status palettes; `fit(label)` sizes a shape to hold its label (excaligen neither wraps nor grows shapes); rejects labels the Obsidian CLI would corrupt.
- Reference: `skills/obsidian-excalidraw/references/element-format.md` - The element shape behind a diagram (bound text, arrow bindings, positive arrow sizes, text-size estimates, layout rules) with a `jq` sanity check.
- Script: `skills/obsidian-excalidraw/scripts/write_to_vault.py` - Writes diagrams into any vault (required for iCloud vaults, which are TCC-blocked). Chunks under the CLI's ~10KB limit and verifies by read-back. Must run unsandboxed.

**devpod-supervisor** (`plugins/devpod-supervisor/`):
- Command: `/devpod-supervisor:devpod review|research|factory|factory recipes|dependabot <target>` - launch a devpod
- Commands: `/devpod-supervisor:start` (become the supervisor, adopt a handoff, start the watcher), `:check` (handle what changed), `:handoff` (write state to `~/.local/state/devpod-supervisor/HANDOFF.md`)
- Agent: `devpod-inspector` - read-only pod summary and unpushed-work check
- Script: `scripts/watch.py` - polls pods and watched PRs and exits only when something changed
- Rules live in `references/playbook.md`; commands reference it via `${CLAUDE_PLUGIN_ROOT}`

**workflow** (`plugins/workflow/`):
- Command: `/spotlight [on|off|status]` - Spotlight worktree changes into main worktree for testing (like Conductor Spotlight). Merges committed worktree changes via `git merge --no-commit` so you can test in the main worktree's environment, then cleanly abort when done.
- Command: `/review-unstaged` - Review unstaged changes for code quality, style, and potential issues
- Command: `/create-issue [file-path]` - Create a GitHub issue from session context. Auto-discovers superpowers specs/plans, Claude plan files, or generates a conversation summary. Uses `gh` CLI with `--body-file`.
- Command: `/post-pr-comments` - Post inline code review comments from conversation onto the current branch's PR. Writes a comments JSON file, then uses `gh api` to post a pull request review with targeted line comments.
- Command: `/monitor-prs` - Monitor open PRs on a recurring basis: review changes, post validated comments, resolve merge conflicts in worktrees, and surface new reviewer feedback. Designed for use with `/loop` (e.g., `/loop 5m /monitor-prs`).
- Command: `/review-and-fix [pr-number]` - Run a review-and-fix cycle on an existing PR: dispatches a code-review subagent, applies high-confidence fixes (>=80), runs build verification, asks for confirmation, then commits and pushes. Mandatory build gate before commit.
- Command: `/issue-status` - Move an issue to a column on GitHub project 8.
- Command: `/rebase-main` - Rebase the current branch onto main, handling worktrees and stashing.
- Command: `/enrich-issue <issue-number>` - Enrich a GitHub issue with codebase triage, pinned code permalinks (to `origin/main` HEAD SHA), and an optional Mermaid sequence diagram illustrating where the flow breaks down. Dispatches a research subagent to map the issue to code locations, then a review subagent to verify quality before posting. Never prescribes solutions. Ends with an optional prompt to refine the issue title/description based on research.
- Command: `/teleport-tmux [session-name]` - Teleport the current Claude session into a new tmux window so you can close the terminal you accidentally started Claude outside of tmux in. macOS can't move a live process's terminal, so it arms a new tmux window to `claude --resume <session-id>` the moment the old process exits (detected via the ancestor PID + `kill -0`), avoiding concurrent transcript writes. Falls back to a pre-typed manual launch if the old PID can't be detected.
- Hook: SessionStart - Emits worktree context (cwd, git toplevel, branch, worktree detection) so subagents stay in the correct working tree and don't accidentally edit the main repo.

**data-tools** (`plugins/data-tools/`):
- Skill: `structured-logging` - Use SQLite for structured data during complex workflows, debugging, and data analysis instead of temp files or stdout parsing. Automatically activates when parsing large output (>100 lines), tracking state across operations, correlating events, or analyzing structured data. Databases stored in `~/.claude-logs/<project-name>.db` persist across sessions.

**tmux-tools** (`plugins/tmux-tools/`):
- Skill: `tmux-aware` - TMUX session awareness and process management. Automatically activates when running in a TMUX session (detected by SessionStart hook). Manages services in dedicated panes within a `claude-controlled` window, captures pane output, detects errors, and finds panes by name.
- Hook: SessionStart - Detects TMUX environment and provides session context

**flow** (`plugins/flow/`):
- Command: `/flow` - Interactive flow/diagram viewer using React Flow; renders a JSON graph in the browser with live two-way sync between the LLM and user.

**obsidian** (`plugins/obsidian/`):
- Command: `/add-to-daily-note` - Quick-capture summaries into today's Obsidian daily note via the Obsidian CLI.

**obsidian-plans** (`plugins/obsidian-plans/`):
- Hook: opens Claude Code plan files in Obsidian when presented for review.

**token-tracker** (`plugins/token-tracker/`):
- Hook: PostToolUse - reports estimated token usage and cost per tool call. Pricing synced via `scripts/sync-pricing.sh`.

**tailscale-notify** (`plugins/tailscale-notify/`):
- Hook: Notification - Sends Claude Code notifications to a Tailscale endpoint via HTTP POST. Configurable via `TAILSCALE_NOTIFY_URL` environment variable.

**output-styles** (`plugins/output-styles/`):
- Output style: `laconic` - Fewest words that keep the full meaning. Adapted from zieka/ike (MIT); edit `output-styles/laconic.md` to customize reply format.

## Creating New Plugins

When adding a new plugin to the marketplace:

1. **Create plugin structure:**
   ```
   plugins/<plugin-name>/
   ├── agents/           # Optional: custom agents
   ├── commands/         # Optional: slash commands
   ├── skills/           # Optional: reusable skills (auto-discovered from skills/<name>/SKILL.md)
   └── README.md         # Plugin documentation
   ```

2. **Register in marketplace:**
   - Add plugin entry to `.claude-plugin/marketplace.json` under `plugins` array
   - Minimal required fields: `name`, `source`
   - The `source` path must use relative prefix `./` (e.g., `"./plugins/swift-engineer"`)
   - Plugin metadata is stored in individual plugin directories, not in marketplace.json

3. **Bump plugin version:**
   - Increment `version` in `plugins/<plugin-name>/.claude-plugin/plugin.json`
   - Required for Claude Code to detect new components on reinstall

4. **Update CLAUDE.md:**
   - Add plugin description to "Current Plugins" section
   - Document any special usage instructions

5. **Agent file format** (`agents/<name>.md`):
   ```markdown
   ---
   name: agent-name
   description: Agent description with usage examples
   model: inherit
   color: green
   ---

   [Agent system prompt content]
   ```

6. **Command file format** (`commands/<name>.md`):
   ```markdown
   ---
   description: Brief explanation shown in /help
   argument-hint: [expected-arguments]
   allowed-tools:
     - Tool1
     - Tool2
   ---

   [Command prompt content with $1, $2 for positional args or $ARGUMENTS for all args]
   ```
   - YAML frontmatter is optional but strongly recommended for best practices
   - Use `description` for help text, `argument-hint` for auto-completion, `allowed-tools` for explicit permissions
   - Content is the command's prompt/workflow that executes when invoked

7. **Skill file format** (`skills/<name>/SKILL.md`):
   ```markdown
   ---
   name: skill-name
   description: Detailed description including when to use this skill and specific triggers
   ---

   [Skill prompt content]
   ```

## Bundled File Paths

Commands, agents, and shell commands run from the user's project, not the plugin directory. A bare relative path (`references/x.md`, `scripts/x.sh`, `./scripts/x`) to a bundled file will not resolve there.

- In commands, agents, and hooks, write bundled paths as `${CLAUDE_PLUGIN_ROOT}/<path-from-plugin-root>`.
- In any `bash`/`node`/`python` invocation, including inside a `SKILL.md`, use the full `${CLAUDE_PLUGIN_ROOT}/...` path.
- Prose links inside a `SKILL.md` to its own `references/` files may stay relative; the skill loads with a base directory.
- Never reference another plugin's files by path. Invoke its skill and use its base directory.
- When adding or editing a plugin, check for violations: `grep -nE "(references|scripts|assets|templates)/" plugins/*/commands/*.md plugins/*/agents/*.md | grep -v CLAUDE_PLUGIN_ROOT`, then scan `SKILL.md` command lines. Fix them in the same change.

## Installing Plugins from This Marketplace

Add this marketplace to Claude Code:
```
/plugin marketplace add <path-to-this-repo>
```

Install a plugin:
```
/plugin install <plugin-name>@sjungling-plugins
```

## Documentation Reference

Claude Code plugin documentation: https://docs.claude.com/en/docs/claude-code
