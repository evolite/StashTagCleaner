import os
import re

version = os.environ['VERSION']
hash_   = os.environ['HASH']
date    = os.environ['DATE']
url     = os.environ['URL']

path = "/tmp/pages/index.yml"
with open(path) as f:
    content = f.read()

entry = (
    "- id: StashTagCleaner\n"
    "  name: Stash Tag Cleaner\n"
    "  metadata:\n"
    "    description: Removes unwanted tags (and their descendants) from all scenes and images.\n"
    f"  version: {version}\n"
    f'  date: "{date}"\n'
    f"  path: {url}\n"
    f"  sha256: {hash_}"
)

if "id: StashTagCleaner" in content:
    content = re.sub(
        r'- id: StashTagCleaner\b.*?(?=\n- |\Z)',
        entry,
        content, flags=re.DOTALL
    )
else:
    content = content.rstrip('\n') + '\n' + entry + '\n'

with open(path, "w") as f:
    f.write(content)
