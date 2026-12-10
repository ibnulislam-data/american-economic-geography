"""Background notes: allowed tags, https sources, no causal wording, valid mappings."""
import json, re
from pathlib import Path
P = Path(__file__).resolve().parent.parent / "docs" / "data" / "context_notes.json"
D = json.loads(P.read_text(encoding="utf-8"))
KINDS = ("Documented fact", "Research finding", "Where to look next")
CAUSAL = re.compile(r"\b(because|caused|causes|due to|drove|driven by|led to|results? in)\b", re.I)

def test_notes_have_allowed_kind_and_https_sources():
    assert len(D["notes"]) >= 10
    ids = set()
    for n in D["notes"]:
        assert n["id"] not in ids; ids.add(n["id"])
        assert n["kind"].startswith(KINDS), n["id"]
        assert n["sources"], n["id"]
        for s in n["sources"]:
            assert s["url"].startswith("https://") and s["title"], n["id"]

def test_no_causal_wording():
    for n in D["notes"]:
        assert not CAUSAL.search(n["text"] + " " + n.get("limits", "")), n["id"]

def test_mappings_point_to_real_notes():
    ids = {n["id"] for n in D["notes"]}
    for k in ("by_family", "by_chapter"):
        for key, lst in D[k].items():
            assert lst and set(lst) <= ids, (k, key)
    assert set(D["by_family"]) >= {"pop", "qcew", "acs"}
    assert len(D["by_chapter"]) == 6
