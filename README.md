# Scene Tag Cleaner

A Stash plugin that removes unwanted tags from all your scenes in one go.

Pick the tags you want gone — the plugin also catches their children and grandchildren (up to 3 levels deep), so blocking a parent tag blocks everything under it too.

## Requirements

- Stash
- Python 3
- `stashapp-tools` Python package (`pip3 install stashapp-tools --break-system-packages`)

## Install

1. Drop the `plugin/` folder into your Stash plugins directory (or symlink it).
2. Go to **Settings → Plugins** and hit the reload button.

## Usage

1. Go to **Settings → Plugins → Scene Tag Cleaner**
2. Click in the **Blocked Tags** field — a searchable picker loads your tags.
3. Select all the tags you want removed. Children/grandchildren are included automatically when the task runs.
4. Optionally enable **Dry Run** to preview what would be removed without touching anything.
5. Run **Clean Scene Tags** from the Tasks section.

## Building from source

```bash
pnpm install
pnpm run build
```

Requires Node.js and pnpm. Output goes to `plugin/sceneTagCleaner.js`.
