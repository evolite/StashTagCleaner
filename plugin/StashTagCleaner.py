import json
import sys

import stashapi.log as log
from stashapi.stashapp import StashInterface

PLUGIN_ID = "StashTagCleaner"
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


def _clean_entities(stash, find_fn, update_fn, entity_label, blocked_ids, dry_run):
    page = 1
    total = find_fn(filter={"page": 1, "per_page": 1}, fragment="id", get_count=True)[0]
    processed = 0
    removed_count = 0

    while True:
        items = find_fn(
            filter={"page": page, "per_page": PAGE_SIZE},
            fragment="id tags { id name }",
        )
        if not items:
            break

        for item in items:
            item_tag_ids = {t["id"] for t in item.get("tags", [])}
            to_remove = item_tag_ids & blocked_ids
            if to_remove:
                tag_names = [t["name"] for t in item["tags"] if t["id"] in to_remove]
                if dry_run:
                    log.info(f"[dry-run] {entity_label} {item['id']}: would remove {tag_names}")
                else:
                    update_fn({"ids": [item["id"]], "tag_ids": {"mode": "REMOVE", "ids": list(to_remove)}})
                    log.info(f"{entity_label} {item['id']}: removed {tag_names}")
                removed_count += 1

        processed += len(items)
        if total > 0:
            log.progress(min(processed / total, 1.0))

        if len(items) < PAGE_SIZE:
            break
        page += 1

    action = "would remove" if dry_run else "removed"
    log.info(f"Done. Tags {action} from {removed_count} {entity_label.lower()}(s).")


def clean_scenes(stash: StashInterface, blocked_ids: set[str], dry_run: bool) -> None:
    _clean_entities(stash, stash.find_scenes, stash.update_scenes, "Scene", blocked_ids, dry_run)


def clean_images(stash: StashInterface, blocked_ids: set[str], dry_run: bool) -> None:
    _clean_entities(stash, stash.find_images, stash.update_images, "Image", blocked_ids, dry_run)


def _clean_one(stash, find_fn, update_fn, entity_id: str, blocked_ids: set[str], label: str) -> None:
    entity = find_fn(entity_id, fragment="id tags { id name }")
    if not entity:
        return
    entity_tag_ids = {t["id"] for t in entity.get("tags", [])}
    to_remove = entity_tag_ids & blocked_ids
    if not to_remove:
        return
    tag_names = [t["name"] for t in entity["tags"] if t["id"] in to_remove]
    # ponytail: our own update re-fires the hook, but the second pass finds no
    # blocked tags and makes no update, so it terminates after one no-op.
    update_fn({"ids": [entity_id], "tag_ids": {"mode": "REMOVE", "ids": list(to_remove)}})
    log.info(f"{label} {entity_id}: removed {tag_names}")


def main() -> None:
    payload = json.loads(sys.stdin.read())
    stash = StashInterface(payload["server_connection"])

    settings = stash.get_configuration().get("plugins", {}).get(PLUGIN_ID, {})
    raw_dry = payload.get("args", {}).get("dry_run", False)
    dry_run = raw_dry if isinstance(raw_dry, bool) else str(raw_dry).lower() not in ("false", "0", "no", "")

    def parse_tags(key):
        return [n.strip() for n in settings.get(key, "").split(",") if n.strip()]

    scene_tag_names = parse_tags("blocked_tags_scenes")
    image_tag_names = parse_tags("blocked_tags_images")

    if not scene_tag_names and not image_tag_names:
        log.warning("No blocked tags configured. Add tag names in plugin settings.")
        return

    scene_blocked = resolve_blocked_ids(stash, scene_tag_names) if scene_tag_names else set()
    image_blocked = resolve_blocked_ids(stash, image_tag_names) if image_tag_names else set()

    hook_context = payload.get("args", {}).get("hookContext")
    if hook_context:
        entity = payload.get("args", {}).get("entity", "scene")
        entity_id = str(hook_context["id"])
        if entity == "image":
            if image_blocked:
                _clean_one(stash, stash.find_image, stash.update_images, entity_id, image_blocked, "Image")
        else:
            if scene_blocked:
                _clean_one(stash, stash.find_scene, stash.update_scenes, entity_id, scene_blocked, "Scene")
        return

    log.info(f"dry_run={dry_run}")
    if scene_blocked:
        log.info(f"Scene blocked tags: {scene_tag_names} ({len(scene_blocked)} IDs)")
        clean_scenes(stash, scene_blocked, dry_run)
    if image_blocked:
        log.info(f"Image blocked tags: {image_tag_names} ({len(image_blocked)} IDs)")
        clean_images(stash, image_blocked, dry_run)


if __name__ == "__main__":
    main()
