"""Fetch Newsreader and Inter (SIL Open Font License) from the google/fonts repository, subset them to
Latin text, and write self-hosted WOFF2 files to docs/assets/fonts/. Run in GitHub Actions (the sandbox
has no network). The site then loads no font from any external host. Writes docs/assets/fonts/MANIFEST.json."""
import hashlib, json, pathlib, urllib.parse, urllib.request
from fontTools import subset
from fontTools.ttLib import TTFont

BASE = "https://github.com/google/fonts/raw/main/ofl/"
FONTS = {
    "Newsreader-Variable.woff2": "newsreader/Newsreader[opsz,wght].ttf",
    "Newsreader-Italic-Variable.woff2": "newsreader/Newsreader-Italic[opsz,wght].ttf",
    "Inter-Variable.woff2": "inter/Inter[opsz,wght].ttf",
}
LICENSES = {"OFL-Newsreader.txt": "newsreader/OFL.txt", "OFL-Inter.txt": "inter/OFL.txt"}
# Basic Latin, Latin-1, general punctuation, arrows, minus, plus-minus, checkmark, geometric shapes used in the UI
UNICODES = list(range(0x20, 0x7F)) + list(range(0xA0, 0x180)) + list(range(0x2010, 0x2030)) + [0x2032, 0x2033, 0x2039, 0x203A, 0x2190, 0x2191, 0x2192, 0x2193, 0x2212, 0x00B1, 0x2713, 0x25B6, 0x25B2, 0x25BC, 0x25CF, 0x25A0, 0x2264, 0x2265, 0x2248, 0x2022, 0x2026, 0x20AC]
out = pathlib.Path("docs/assets/fonts")
out.mkdir(parents=True, exist_ok=True)
manifest = {"source": BASE, "files": {}}

def get(path):
    url = BASE + urllib.parse.quote(path, safe="/")
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()

for name, path in FONTS.items():
    raw = pathlib.Path("/tmp") / (name + ".ttf")
    raw.write_bytes(get(path))
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga", "calt", "tnum", "lnum", "onum", "case", "ccmp", "locl", "mark", "mkmk"]
    opts.notdef_outline = True
    font = TTFont(str(raw))
    sub = subset.Subsetter(opts)
    sub.populate(unicodes=UNICODES)
    sub.subset(font)
    font.flavor = "woff2"
    font.save(str(out / name))
    data = (out / name).read_bytes()
    manifest["files"][name] = {"from": path, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    print(name, len(data))
for name, path in LICENSES.items():
    (out / name).write_bytes(get(path))
    manifest["files"][name] = {"from": path}
(out / "MANIFEST.json").write_text(json.dumps(manifest, indent=1))
