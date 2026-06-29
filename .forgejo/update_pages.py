import re, os

version = os.environ['VERSION']
hash_   = os.environ['HASH']
date    = os.environ['DATE']
url     = os.environ['URL']

path = "/tmp/pages/index.yml"
with open(path) as f:
    content = f.read()

entry = (
    "- id: sceneTagCleaner\n"
    "  name: Scene Tag Cleaner\n"
    "  metadata:\n"
    "    description: Removes unwanted tags (and their descendants) from all scenes.\n"
    f"  version: {version}\n"
    f'  date: "{date}"\n'
    f"  path: {url}\n"
    f"  sha256: {hash_}"
)

if "id: sceneTagCleaner" in content:
    content = re.sub(
        r'- id: sceneTagCleaner\b.*?(?=\n- |\Z)',
        entry,
        content, flags=re.DOTALL
    )
else:
    content = content.rstrip('\n') + '\n' + entry + '\n'

with open(path, "w") as f:
    f.write(content)
