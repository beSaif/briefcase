"""Suva's example summaries, the Excel label list, case-number normalisation, and llm.parse_json."""
from __future__ import annotations

import pytest

from suva import examples, llm


@pytest.mark.parametrize("raw,want", [
    ("8C_178/2025", "8C_178/2025"),
    ("BGer-Urteil 8C 178/2025 vom 9. Juli 2025", "8C_178/2025"),
    ("Export_8C_178_2025", None),                 # file names are handled by parse_example, not norm_case
    ("Urteil 9C_12/2026 und 8C_1/2026", "9C_12/2026"),   # the first one wins
    ("kein Aktenzeichen", None),
])
def test_norm_case(raw, want):
    assert examples.norm_case(raw) == want


def test_examples_parse():
    ex = examples.load_examples()
    assert len(ex) >= 50
    for e in ex:
        assert e["case_number"] and "/" in e["case_number"], e["source_file"]
        assert e["text_de"] and e["text_fr"], e["source_file"]   # 8C_21/2025 is a one-sentence summary
        assert "<" not in e["text_de"] and "&nbsp;" not in e["text_fr"]
    lengths = sorted(len(e["text_de"]) for e in ex)
    assert lengths[len(lengths) // 2] > 800                        # typical summary: a page of text
    one = {e["case_number"]: e for e in ex}["8C_178/2025"]
    assert one["source_file"] == "Export_8C_178_2025.html" and one["title"]


def test_labels_parse():
    lab = examples.load_labels()
    assert len(lab) == 60
    assert {l["quarter"] for l in lab} == {"2025 Q4", "2026 Q1"}
    assert sum(1 for l in lab if l["case_number"]) >= 50
    assert all(l["created"] is None or l["created"][:2] == "20" for l in lab)


@pytest.mark.parametrize("reply,want", [
    ('{"a": 1}', {"a": 1}),
    ('```json\n{"a": [1, 2]}\n```', {"a": [1, 2]}),
    ('Hier ist das Ergebnis:\n{"text": "Klammer } in einem String", "n": {"m": 2}} Danke.',
     {"text": "Klammer } in einem String", "n": {"m": 2}}),
    ('{"q": "zitiert \\"Suva\\" {x}"} trailing', {"q": 'zitiert "Suva" {x}'}),
])
def test_parse_json(reply, want):
    assert llm.parse_json(reply) == want


@pytest.mark.parametrize("reply", ["keine Antwort", '{"a": 1'])
def test_parse_json_errors(reply):
    with pytest.raises(ValueError):
        llm.parse_json(reply)


def test_chat_without_key_fails_fast_and_offline():
    with pytest.raises(llm.LLMError, match="LLM_API_KEY"):
        llm.chat([{"role": "user", "content": "test, never sent"}], cache=False)


def test_original_ruling_markup_becomes_plain_runs():
    from suva.api import original
    html = """<html><body><div class="content">
      <div class="para"><b>8C_1/2026</b></div><div class="para"> </div><div class="para"> </div>
      <div class="para"><img src="https://search.bger.ch/logo.png"></div>
      <div class="para"> <img src="https://search.bger.ch/ext/eurospider/live/de/php/aza/http/img/bger_logo.png" width="95"> </div>
      <div class="para"><b>Sachverhalt:</b></div>
      <div class="para"><b>A.a.</b> Die Versicherte <script>alert(1)</script>stürzte.</div>
      <div class="para"><b>Erwägungen:</b></div>
      <div class="para"><b>2.</b></div>
      <div class="para"><b>2.1.</b> Nach <span class="artref"><artref id="x" type="start"></artref>Art. 6 UVG</span>
        und <a class="bgeref_id" href="/php/aza/http/index.php?highlight_docid=atf%3A%2F%2F143-II-77%3Ade">BGE 143 II 77</a>
        sowie <a href="javascript:alert(1)">hier</a>, 1<sup>er</sup> mai.</div>
      <div class="para">Demnach erkennt das Bundesgericht:</div>
      <div class="para">1.</div>
    </div></body></html>"""
    ps = original.parse(html)
    assert [p.get("gap", 0) for p in ps].count(1) == 1                 # blank lines collapse to one gap
    assert [p["sec"] for p in ps if p.get("head")] == ["facts", "considerations", "dispositive"]
    assert next(p for p in ps if p.get("fact"))["fact"] == "A.a"
    assert "alert" not in str(ps) and "img" not in str(ps)             # no scripts, no images, no javascript: links
    assert [p["sec"] for p in ps if p.get("logo")] == ["header"]       # only the court's own logo is kept, as a mark
    assert [p["n"] for p in ps if "n" in p] == ["2", "2.1"]           # the dispositive's "1." is not a consideration
    runs = next(p for p in ps if p.get("n") == "2.1")["runs"]
    assert {"t": "Art. 6 UVG", "ref": "art"} in runs
    bge = next(r for r in runs if r.get("ref") == "bge")
    assert bge["t"] == "BGE 143 II 77"
    assert bge["href"].startswith("https://search.bger.ch/ext/eurospider/live/de/php/aza/http/index.php?")
    assert {"t": "er", "sup": 1} in runs and not any(r["t"] == "hier" and "href" in r for r in runs)
