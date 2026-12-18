# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository Purpose

This is a personal collection of Claude Code plugins. Plugins extend Claude Code's functionality through custom tools, hooks, and integrations via the Claude Code plugin system.

## Development Commands

Most plugins are markdown-only and need no build step. Some ship scripts, and only `devpod-supervisor` and `obsidian-excalidraw` have tests. Key operations:

- **Validate marketplace structure**: Ensure `.claude-plugin/marketplace.json` is valid JSON
- **Test plugin locally**: Use `/plugin marketplace add /Users/scott.jungling/Work/sjungling-claude-plugins` to add this marketplace
- **Install plugin**: Use `/plugin install <plugin-name>@sjungling-plugins` to test installation
- **Validate agent/command syntax**: Check YAML frontmatter in markdown files is properly formatted
- **Bump plugin version**: Always increment `version` in `plugins/<plugin-name>/.claude-plugin/plugin.json` when making any changes to a plugin. Claude Code won't detect updates on reinstall without a version bump.
- **Run devpod-supervisor tests**: `PYTHONDONTWRITEBYTECODE=1 uv run --python 3.12 --with pytest python -m pytest plugins/devpod-supervisor/tests -p no:cacheprovider`
- **Run plugin tests**: `cd plugins/obsidian-excalidraw && uv run --python 3.12 --with pytest --with excaligen==0.11.14 python -m pytest tests/ -v` (obsidian-excalidraw only; must run unsandboxed)

## Architecture

### Plugin Marketplace Structure

The repository uses a marketplace configuration (`.claude-plugin/marketplace.json`) that:
- Defines the plugin root location (`plugins/` directory at repository root)
- Lists each plugin by `name` and `source`; version and description live in each plugin's `plugin.json`
- Enables plugin installation via `/plugin install <name>@sjungling-plugins`

### Plugin Component Types

Each plugin can contain:
- **Agents** (`agents/` subdirectory): Custom agent definitions with specialized prompts and behaviors
- **Commands** (`commands/` subdirectory): Slash command implementations that execute workflows
- **Skills** (`skills/` subdirectory): Reusable prompt templates that Claude automatically invokes based on context
- Components are defined in markdown files with YAML frontmatter (skills and agents require frontmatter, commands don't)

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

## Documentation Reference

Claude Code plugin documentation: https://docs.claude.com/en/docs/claude-code
