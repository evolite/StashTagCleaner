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
        entity = payload.get("args", {}).get("entity", "scene")
        entity_id = str(hook_context["id"])
        if entity == "image":
            _clean_one(stash, stash.find_image, stash.update_images, entity_id, blocked_ids, "Image")
        else:
            _clean_one(stash, stash.find_scene, stash.update_scenes, entity_id, blocked_ids, "Scene")
        return

    log.info(f"Blocked tag names: {tag_names} | dry_run={dry_run}")
    log.info(f"Total blocked tag IDs (incl. children/grandchildren): {len(blocked_ids)}")
    clean_scenes(stash, blocked_ids, dry_run)
    clean_images(stash, blocked_ids, dry_run)


if __name__ == "__main__":
    main()
