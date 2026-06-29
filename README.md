# Scene Tag Cleaner

A Stash plugin that removes unwanted tags from all your scenes in one go.

Pick the tags you want gone — the plugin also catches their children and grandchildren (up to 3 levels deep), so blocking a parent tag blocks everything under it too.

## Requirements

- Stash
- Python 3

`stashapp-tools` is bundled with the official Stash Docker image. If you're running Stash outside Docker, install it with `pip3 install stashapp-tools`.

## Install

Add the package source in Stash under **Settings → Plugins → Add source**:

- Name: `surging9143`
- URL: `https://surging9143.codeberg.page/index.yml`

Then find **Scene Tag Cleaner** in the list and install it.

## Usage

> **Backup your database first.** This plugin removes tags in bulk and cannot be undone.

1. Go to **Settings → Plugins → Scene Tag Cleaner**
2. Enter the tags you want removed in the **Blocked Tags** field as a comma-separated list, e.g. `Violence, Unwanted, SomeParentTag`
3. Children and grandchildren of those tags are removed automatically too
4. Run **Clean Scene Tags (Dry Run)** first to preview what would change
5. Run **Clean Scene Tags** to apply
