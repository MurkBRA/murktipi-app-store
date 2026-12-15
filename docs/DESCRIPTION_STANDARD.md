# App Description Standard (`metadata/description.md`)

All apps in `murktipi-app-store` should follow this clean, Umbrel-inspired Markdown format with plain headings (no emojis) and direct links to upstream resources.

## Template

```markdown
# <App Name>

<1–2 sentence plain-language summary of what the app does and why it is useful, including a direct link to the upstream project.>

## Features

- **<Feature 1>:** <Short, clear benefit.>
- **<Feature 2>:** <Short, clear benefit.>
- **<Feature 3>:** <Short, clear benefit.>

## Quick Start

<Brief instructions on how to access or connect to the app (port, URL, or minimal code snippet).>

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `EXAMPLE_VAR` | What it controls | `default` |

## Persistent Data

<1 sentence explaining what is stored in `${APP_DATA_DIR}/data/...` across restarts.>

## Links

- [Official Website](https://example.com)
- [Source Code (GitHub)](https://github.com/org/repo)
- [Documentation](https://docs.example.com)
```

## Guidelines

1. **No emojis:** Keep all headings and bullet points plain and clean.
2. **Short intro:** 1–2 sentences max explaining the app's purpose for end users, without internal Dockerfile or build details.
3. **Include upstream links:** Always link to the official website, source repository, and documentation (either inline in the intro or in the `## Links` section).
4. **Configuration table:** Document only the user-facing `form_fields` from `config.json`.
