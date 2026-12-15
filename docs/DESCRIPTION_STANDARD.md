# App Description Standard (`metadata/description.md`)

All apps in `murktipi-app-store` should follow this Umbrel-inspired structure so descriptions are clean, scannable, and user-friendly.

## Template

```markdown
# <App Name>

<1–2 sentence plain-language summary of what the app does and why it is useful.>

## ✨ Key Features

- **<Feature 1>:** <Short, clear benefit.>
- **<Feature 2>:** <Short, clear benefit.>
- **<Feature 3>:** <Short, clear benefit.>

## 🔌 Quick Start

<Brief instructions on how to access or connect to the app (port, URL, or minimal code snippet).>

## ⚙️ Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `EXAMPLE_VAR` | What it controls | `default` |

## 💾 Persistent Data

<1 sentence explaining what is stored in `${APP_DATA_DIR}/data/...` across restarts.>
```

## Guidelines

1. **Keep the intro short:** 1–2 sentences max. Avoid listing internal Dockerfile details in the opening paragraph.
2. **Use emoji section headers:** `✨ Key Features`, `🔌 Quick Start`, `⚙️ Configuration`, `💾 Persistent Data`.
3. **Scannable bullets:** Bold the feature name, followed by a concise explanation.
4. **Configuration table:** Document only the user-facing `form_fields` from `config.json`.
