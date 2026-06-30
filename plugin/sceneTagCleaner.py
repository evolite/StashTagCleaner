import json
import sys

import stashapi.log as log
from stashapi.stashapp import StashInterface

PLUGIN_ID = "sceneTagCleaner"
PAGE_SIZE = 100

TAG_HIERARCHY = """
query ($name: String!) {
  findTags(tag_filter: { name: { value: $name, modifier: EQUALS } }) {
    tags {
      id
      name
      children {
        id
        name
        children {
          id
          name
        }
      }
    }
  }
}
"""


def resolve_blocked_ids(stash: StashInterface, tag_names: list[str]) -> set[str]:
    """Expand each configured tag name to itself + children + grandchildren."""
    blocked: set[str] = set()
    for name in tag_names:
        result = stash.call_GQL(TAG_HIERARCHY, {"name": name})
        tags = (result or {}).get("findTags", {}).get("tags", [])
        if not tags:
            log.warning(f"Tag not found: '{name}'")
            continue
        for tag in tags:
            blocked.add(tag["id"])
            for child in tag.get("children", []):
                blocked.add(child["id"])
                for grandchild in child.get("children", []):
                    blocked.add(grandchild["id"])
        log.info(f"Resolved '{name}' → {len(blocked)} blocked tag ID(s) so far")
    return blocked


def clean_scenes(stash: StashInterface, blocked_ids: set[str], dry_run: bool) -> None:
    page = 1
    total_scenes = stash.find_scenes(
        filter={"page": 1, "per_page": 1}, fragment="id", get_count=True
    )
    # find_scenes with get_count=True returns (count, items)
    total = total_scenes[0] if isinstance(total_scenes, tuple) else 0
    processed = 0
    removed_count = 0

    while True:
        scenes = stash.find_scenes(
            filter={"page": page, "per_page": PAGE_SIZE},
            fragment="id tags { id name }",
        )
        if not scenes:
            break

        for scene in scenes:
            scene_tag_ids = {t["id"] for t in scene.get("tags", [])}
            to_remove = scene_tag_ids & blocked_ids
            if to_remove:
                tag_names = [t["name"] for t in scene["tags"] if t["id"] in to_remove]
                if dry_run:
                    log.info(
                        f"[dry-run] Scene {scene['id']}: would remove {tag_names}"
                    )
                else:
                    stash.update_scenes(
                        {
                            "ids": [scene["id"]],
                            "tag_ids": {"mode": "REMOVE", "ids": list(to_remove)},
                        }
                    )
                    log.info(f"Scene {scene['id']}: removed {tag_names}")
                removed_count += 1

        processed += len(scenes)
        if total > 0:
            log.progress(min(processed / total, 1.0))

        if len(scenes) < PAGE_SIZE:
            break
        page += 1

    action = "would remove" if dry_run else "removed"
    log.info(f"Done. Tags {action} from {removed_count} scene(s).")


def clean_one_scene(stash: StashInterface, scene_id: str, blocked_ids: set[str]) -> None:
    """Remove blocked tags from a single scene (used by the Scene.Update.Post hook)."""
    scene = stash.find_scene(scene_id, fragment="id tags { id name }")
    if not scene:
        return
    scene_tag_ids = {t["id"] for t in scene.get("tags", [])}
    to_remove = scene_tag_ids & blocked_ids
    if not to_remove:
        return
    tag_names = [t["name"] for t in scene["tags"] if t["id"] in to_remove]
    # ponytail: our own update re-fires the hook, but the second pass finds no
    # blocked tags and makes no update, so it terminates after one no-op.
    stash.update_scenes(
        {"ids": [scene_id], "tag_ids": {"mode": "REMOVE", "ids": list(to_remove)}}
    )
    log.info(f"Scene {scene_id}: removed {tag_names}")


def main() -> None:
    payload = json.loads(sys.stdin.read())
    stash = StashInterface(payload["server_connection"])

    settings = stash.get_configuration().get("plugins", {}).get(PLUGIN_ID, {})
    raw_tags: str = settings.get("blocked_tags", "")
    raw_dry = payload.get("args", {}).get("dry_run", False)
    dry_run = raw_dry if isinstance(raw_dry, bool) else str(raw_dry).lower() not in ("false", "0", "no", "")

    tag_names = [n.strip() for n in raw_tags.split(",") if n.strip()]
    if not tag_names:
        log.warning("No blocked tags configured. Add tag names in plugin settings.")
        return

    blocked_ids = resolve_blocked_ids(stash, tag_names)
    if not blocked_ids:
        log.info("No matching tags found in Stash. Nothing to clean.")
        return

    hook_context = payload.get("args", {}).get("hookContext")
    if hook_context:
        clean_one_scene(stash, str(hook_context["id"]), blocked_ids)
        return

    log.info(f"Blocked tag names: {tag_names} | dry_run={dry_run}")
    log.info(f"Total blocked tag IDs (incl. children/grandchildren): {len(blocked_ids)}")
    clean_scenes(stash, blocked_ids, dry_run)


if __name__ == "__main__":
    main()
