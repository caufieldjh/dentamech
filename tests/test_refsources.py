"""Reference sources: CFR: and ISO: from refsources.py, and the JSON APIs the validator config names."""

import re

import pytest
import yaml
from linkml_reference_validator.etl.sources.base import ReferenceSourceRegistry
from linkml_reference_validator.etl.sources.url import URLSource
from linkml_reference_validator.models import ReferenceContent, ReferenceValidationConfig
from linkml_reference_validator.validation.supporting_text_validator import SupportingTextValidator

from dentamech import refsources
from dentamech.paths import REPO_ROOT, SCHEMA_PATH

SECTION_TEXT = """Editorial Note on Part 872
§ 872.3275 Dental cement.
(a) Zinc oxide-eugenol —
(1) Identification. Zinc oxide-eugenol is a device composed of zinc oxide-eugenol.
(2) Classification. Class I (general controls). See § 872.9.
"""


TITLES = {"titles": [{"number": 20, "latest_issue_date": "2026-01-01"},
                      {"number": 21, "latest_issue_date": "2026-11-12"}]}


def test_section_url():
    assert refsources.section_url("872.3275", "2026-11-12") == (
        "https://www.ecfr.gov/api/renderer/v1/content/enhanced/2026-11-12/title-21?part=872&section=872.3275"
    )


@pytest.mark.parametrize("bad", ["872", "21 CFR 872.3275", "872.3275(a)", ""])
def test_section_url_refuses_anything_but_a_section(bad):
    with pytest.raises(ValueError):
        refsources.section_url(bad, "2026-11-12")


@pytest.mark.parametrize("bad", ["current", "2026-11", ""])
def test_section_url_refuses_anything_but_an_issue_date(bad):
    with pytest.raises(ValueError):
        refsources.section_url("872.3275", bad)


def test_latest_issue_date_is_title_21s():
    assert refsources.latest_issue_date(TITLES) == "2026-11-12"
    assert refsources.latest_issue_date({"titles": [{"number": 21, "latest_issue_date": "soon"}]}) is None
    assert refsources.latest_issue_date(None) is None


def test_section_title_takes_the_cited_sections_heading():
    assert refsources.section_title(SECTION_TEXT, "872.3275") == "21 CFR 872.3275 Dental cement"
    assert refsources.section_title(SECTION_TEXT, "872.3690") is None


def test_fetch_rewrites_id_title_source_and_revision(monkeypatch):
    seen = {}
    monkeypatch.setattr(refsources, "get_json", lambda url, label: TITLES)

    def fake_fetch(self, identifier, config):
        seen["url"] = identifier
        return ReferenceContent(
            reference_id=f"url:{identifier}", title="", content=SECTION_TEXT, content_type="url"
        )

    monkeypatch.setattr(URLSource, "fetch", fake_fetch)
    content = refsources.CFRSource().fetch("872.3275", ReferenceValidationConfig())
    assert seen["url"] == refsources.section_url("872.3275", "2026-11-12")
    assert content.reference_id == "CFR:872.3275"
    assert content.title == "21 CFR 872.3275 Dental cement"
    assert content.source_url == seen["url"]
    assert content.source_revision == "2026-11-12"


def test_fetch_failure_is_none(monkeypatch):
    monkeypatch.setattr(refsources, "get_json", lambda url, label: TITLES)
    monkeypatch.setattr(URLSource, "fetch", lambda self, identifier, config: None)
    assert refsources.CFRSource().fetch("872.3275", ReferenceValidationConfig()) is None


def test_no_issue_date_fetches_nothing(monkeypatch):
    """Without an issue date the fetch fails, so the cached copy is served instead of undated text."""
    monkeypatch.setattr(refsources, "get_json", lambda url, label: None)

    def must_not_fetch(self, identifier, config):
        raise AssertionError("fetched without an issue date")

    monkeypatch.setattr(URLSource, "fetch", must_not_fetch)
    assert refsources.CFRSource().fetch("872.3275", ReferenceValidationConfig()) is None


def test_register_is_idempotent():
    refsources.register()
    refsources.register()
    assert ReferenceSourceRegistry._sources.count(refsources.CFRSource) == 1
    assert refsources.CFRSource.can_handle("CFR:872.3275")


def test_every_cited_section_is_cached():
    """CI checks CFR: quotes from the committed cache, so each cited section must be in it."""
    cited = set()
    for path in (REPO_ROOT / "kb" / "materials").glob("*.yaml"):
        cited |= set(re.findall(r"reference: CFR:(\d+\.\d+)\s*$", path.read_text(encoding="utf-8"), re.M))
    assert cited, "no record cites CFR:"
    missing = sorted(s for s in cited if not (REPO_ROOT / "references_cache" / f"CFR_{s}.md").is_file())
    assert not missing, f"not cached; run just fetch-reference CFR:<section>: {missing}"


def test_iso_fetches_nothing():
    assert refsources.ISOSource().fetch("1_2013_2", ReferenceValidationConfig()) is None
    refsources.register()
    assert ReferenceSourceRegistry.get_source("ISO.20795:1_2013_2") is refsources.ISOSource


@pytest.mark.parametrize("ref, ok", [
    ("ISO.20795:1_2013_2", True), ("ISO.4049:2019_5", True),
    ("ISO:20795-1:2013", False), ("ISO.20795:1-2013", False), ("ISO.20795:1_2013", False),
])
def test_iso_reference_form(ref, ok):
    assert refsources.ISOSource.can_handle(ref) is ok


ISO_TEXT = ("# Made-up standard\n\n"
            "This part of ISO 99999 specifies the requirements for an imaginary material.\n")


def _lrv(tmp_path, *args):
    import subprocess
    import sys

    return subprocess.run([sys.executable, "-m", "dentamech.lrv", *args, "--config", "lrv.yaml"],
                          cwd=tmp_path, capture_output=True, text=True)


def _iso_record(tmp_path, snippet):
    (tmp_path / "record.yaml").write_text(
        "id: dentamech:00000000-0000-4000-8000-000000000009\nname: Imaginary material\n"
        "status: DRAFT\ncategory: OTHER\nevidence:\n  - reference: ISO.99999:1_2099_1\n"
        "    reference_title: Made-up standard\n    supports: SUPPORT\n    evidence_source: STANDARD\n"
        f"    snippet: {snippet}\n", encoding="utf-8")


def test_an_iso_quote_is_signed_then_checked_without_the_standard(tmp_path):
    """The ISO path end to end: matched against the local copy, signed, then checked from the bundle alone."""
    (tmp_path / "lrv.yaml").write_text(
        "validation:\n  cache_dir: cache\n  unknown_prefix_severity: ERROR\n  fetch_full_text: false\n"
        "  local_full_text_dir: local_full_text\n  signed_excerpts_dir: reference_excerpts\n"
        "  signed_excerpts_require_verification: true\n  trust_cached_entries: true\n", encoding="utf-8")
    (tmp_path / "local_full_text").mkdir()
    copy = tmp_path / "local_full_text" / "ISO.99999_1_2099_1.md"
    copy.write_text(ISO_TEXT, encoding="utf-8")
    schema = str(SCHEMA_PATH)
    check = ("validate", "data", "record.yaml", "--schema", schema, "--target-class", "DentalMaterial",
             "--no-full-text")
    _iso_record(tmp_path, "the requirements for an imaginary material")
    signed = _lrv(tmp_path, "excerpts", "sign", "record.yaml")
    assert signed.returncode == 0, signed.stdout + signed.stderr
    assert (tmp_path / "reference_excerpts" / "ISO.99999_1_2099_1.yaml").is_file()

    copy.unlink()
    assert _lrv(tmp_path, *check).returncode == 0  # the bundle alone suffices
    cached = [p.read_text(encoding="utf-8") for p in (tmp_path / "cache").glob("**/*") if p.is_file()]
    assert not any("imaginary" in text for text in cached)  # the standard's text is never cached

    _iso_record(tmp_path, "the requirements for every imaginary material")
    assert _lrv(tmp_path, *check).returncode != 0  # an altered quote fails


def test_every_cited_iso_standard_has_its_prefix():
    """One prefix per ISO standard, so each one cited must be declared, or the RDF exports fail."""
    schema = yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))
    declared = set(schema["prefixes"])
    cited = set()
    for path in (REPO_ROOT / "kb" / "materials").glob("*.yaml"):
        cited |= set(re.findall(r"reference: (ISO\.\d+):", path.read_text(encoding="utf-8")))
    assert not cited - declared, f"declare these in the schema's prefixes: {sorted(cited - declared)}"


# The validator's max_reference_fraction is taken of the fetched text, an
# abstract or a CFR section, so it is left at 0 in the config. A signed bundle
# records the length of the local copy it came from; this is checked against that.
BUNDLE_MAX_FRACTION = 0.10


def _caps():
    raw = yaml.safe_load((REPO_ROOT / ".linkml-reference-validator.yaml").read_text())
    return ReferenceValidationConfig(**raw["validation"])


def test_fair_use_caps_are_set():
    caps = _caps()
    assert caps.max_excerpt_length > 0
    assert 0 < caps.max_excerpt_part_length <= caps.max_excerpt_length
    assert caps.max_total_chars_per_reference > 0


@pytest.mark.parametrize("bundle", sorted((REPO_ROOT / "reference_excerpts").glob("*.yaml")),
                         ids=lambda p: p.stem)
def test_every_signed_bundle_is_within_the_caps(bundle):
    caps = _caps()
    validator = SupportingTextValidator(caps)
    data = yaml.safe_load(bundle.read_text())
    texts = [item["text"] for item in data.get("excerpts") or []]
    assert texts, f"{bundle.name} holds no excerpts"
    lengths = [validator.count_quoted_characters(text) for text in texts]
    assert max(lengths) <= caps.max_excerpt_length
    # Parts as the validator splits and counts them (supporting_text_validator.py).
    parts = [len(re.sub(r"\s", "", part)) for text in texts for part in validator._split_query(text)]
    assert max(parts) <= caps.max_excerpt_part_length
    assert sum(lengths) <= caps.max_total_chars_per_reference
    source = data.get("source_char_count")
    assert isinstance(source, int) and source > 0, "a bundle must record its source's length"
    assert sum(lengths) <= BUNDLE_MAX_FRACTION * source, (
        f"{data['reference_id']}: {sum(lengths)} of {source} characters quoted"
    )


def test_signing_refuses_a_quote_over_the_cap(tmp_path):
    """With the repository's caps, an over-long quote from a local copy is not signed."""
    caps = _caps()
    (tmp_path / "lrv.yaml").write_text(yaml.safe_dump({"validation": {
        "cache_dir": "cache", "unknown_prefix_severity": "ERROR", "fetch_full_text": False,
        "local_full_text_dir": "local_full_text", "signed_excerpts_dir": "reference_excerpts",
        "signed_excerpts_require_verification": True, "trust_cached_entries": True,
        "max_excerpt_length": caps.max_excerpt_length,
        "max_excerpt_part_length": caps.max_excerpt_part_length,
        "max_total_chars_per_reference": caps.max_total_chars_per_reference}}), encoding="utf-8")
    words = " ".join(f"clause{n} of the imaginary material" for n in range(caps.max_excerpt_length // 20))
    (tmp_path / "local_full_text").mkdir()
    (tmp_path / "local_full_text" / "ISO.99999_1_2099_1.md").write_text(
        f"# Made-up standard\n\n{words}.\n", encoding="utf-8")
    _iso_record(tmp_path, words)
    signed = _lrv(tmp_path, "excerpts", "sign", "record.yaml")
    assert "max_excerpt" in signed.stdout + signed.stderr, signed.stdout + signed.stderr
    assert not (tmp_path / "reference_excerpts" / "ISO.99999_1_2099_1.yaml").exists()


def _snippets(node):
    if isinstance(node, dict):
        if "reference" in node and "snippet" in node:
            yield node["reference"], node["snippet"]
        for value in node.values():
            yield from _snippets(value)
    elif isinstance(node, list):
        for value in node:
            yield from _snippets(value)


def test_no_source_is_quoted_past_the_total_cap():
    """The corpus-wide total, offline: a pull request's reference check sees only its changed records.

    An early warning, not the final word; `just validate-references-all` is. Like the validator,
    this counts each distinct quote once per source, after collapsing whitespace. Unlike it, this
    does not normalize reference ids, so a source cited under two spellings (``doi:`` and ``DOI:``)
    is summed apart here and together there. It also counts quotes the validator skips or fails,
    which only makes it stricter.
    """
    caps = _caps()
    count = SupportingTextValidator(caps).count_quoted_characters
    quoted: dict[str, dict[str, int]] = {}
    for path in sorted((REPO_ROOT / "kb" / "materials").glob("*.yaml")):
        for reference, snippet in _snippets(yaml.safe_load(path.read_text(encoding="utf-8"))):
            quoted.setdefault(reference, {})[" ".join(snippet.split())] = count(snippet)
    assert quoted
    over = {ref: sum(q.values()) for ref, q in quoted.items()
            if sum(q.values()) > caps.max_total_chars_per_reference}
    assert not over, over


VALIDATOR_CONFIG = yaml.safe_load(
    (REPO_ROOT / ".linkml-reference-validator.yaml").read_text(encoding="utf-8"))


def test_no_prefix_is_skipped():
    """Every quote is checked by machine, whatever it cites (#36)."""
    assert VALIDATOR_CONFIG["validation"]["skip_prefixes"] == []


def test_every_cited_page_is_cached():
    """CI checks quotes from the committed cache: some of these sites refuse automated readers.

    Signed excerpts stand in for a source nobody can fetch.
    """
    prefixes = ("CELEX:", "url:", *(f"{prefix}:" for prefix in VALIDATOR_CONFIG["sources"]))

    def quoted(node):
        if isinstance(node, dict):
            if node.get("snippet") and str(node.get("reference", "")).startswith(prefixes):
                yield node["reference"]
            node = list(node.values())
        for child in node if isinstance(node, list) else ():
            yield from quoted(child)

    cited = {ref for path in (REPO_ROOT / "kb" / "materials").glob("*.yaml")
             for ref in quoted(yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.CSafeLoader))}
    reference_id = re.compile(r"^reference_id: (.+)$", re.M)
    held = {reference_id.search(p.read_text(encoding="utf-8")).group(1).strip("'\"")
            for p in (REPO_ROOT / "references_cache").glob("*.md")}
    held |= {yaml.safe_load(p.read_text(encoding="utf-8"))["reference_id"]
             for p in (REPO_ROOT / "reference_excerpts").glob("*.yaml")}
    assert cited
    assert not sorted(cited - held), "not cached; run just fetch-reference"


def test_configured_sources_are_declared_and_readable():
    prefixes = yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))["prefixes"]
    for prefix in VALIDATOR_CONFIG["sources"]:
        assert prefix in prefixes, f"{prefix} has no URI in the schema"
        # The validator cannot split a prefix holding anything else (linkml/linkml-reference-validator#196).
        assert re.fullmatch(r"[A-Za-z_]+", prefix), prefix


@pytest.mark.parametrize(("reference", "payload", "good", "bad"), [
    ("FDA_PRODUCT_CODE:EBF",
     {"results": [{"product_code": "EBF", "device_name": "Material, Tooth Shade, Resin", "device_class": "2",
                   "regulation_number": "872.3690", "submission_type_id": "1"}]},
     "Device class: 2 Regulation number: 872.3690", "Device class: 3"),
    ("FDA_PMN:K081273",
     {"results": [{"k_number": "K081273", "device_name": "ULTRACAPS S", "applicant": "Sdi , Ltd.",
                   "product_code": "OIV", "openfda": {"regulation_number": "872.3070"},
                   "decision_date": "2008-07-10", "decision_description": "Substantially Equivalent"}]},
     "Regulation number: 872.3070 Decision date: 2008-07-10", "Decision date: 2008-07-11"),
    ("FDA_LISTING:3006444232+AND+ELZ",
     {"results": [{"proprietary_name": ["A Crowns", "B Crowns"],
                   "registration": {"name": "NUSMILE, LTD", "registration_number": "3006444232",
                                    "owner_operator": {"official_correspondent": {"last_name": "Private"}}},
                   "products": [{"product_code": "ELZ", "openfda": {"regulation_number": "872.3330"}}]}]},
     "Product code: ELZ Regulation number: 872.3330 Proprietary names: A Crowns B Crowns", "Private"),
    ("NCIT:C42634",
     {"_embedded": {"terms": [{"label": "Dental Material",
                              "description": ["Substances used in dentistry."]}]}},
     "Substances used in dentistry.", "Substances used in surgery."),
    ("MESH:M0005841",
     {"label": {"@value": "Dental Alloys"}, "scopeNote": {"@value": "A mixture of metallic elements."}},
     "A mixture of metallic elements.", "A compound of metallic elements."),
])
def test_configured_json_sources_give_labelled_text(reference, payload, good, bad, monkeypatch, tmp_path):
    from linkml_reference_validator.etl.sources import utils
    from linkml_reference_validator.etl.sources.loader import register_custom_sources

    class Response:
        status_code = 200
        text = ""

        def json(self):
            return payload

    monkeypatch.setattr(ReferenceSourceRegistry, "_sources", list(ReferenceSourceRegistry._sources))
    monkeypatch.setattr(utils.requests, "get", lambda url, **kwargs: Response())
    register_custom_sources(config_file=REPO_ROOT / ".linkml-reference-validator.yaml")
    validator = SupportingTextValidator(ReferenceValidationConfig(cache_dir=tmp_path, rate_limit_delay=0))
    assert validator.validate(good, reference).is_valid
    assert not validator.validate(bad, reference).is_valid


ACT = ("<html><body><p>L 137/1</p>"
       "<p>REGULATION (EU) 2017/852 OF THE EUROPEAN PARLIAMENT AND OF THE COUNCIL</p>"
       "<p>of 17 May 2017</p><p>on mercury</p><p>(Text with EEA relevance)</p>"
       "<p>THE EUROPEAN PARLIAMENT AND THE COUNCIL,</p><p>Article 10</p></body></html>")


def _celex_response(monkeypatch, status=200, content_type="application/xhtml+xml;charset=UTF-8"):
    seen = {}

    class Response:
        status_code = status
        headers = {"content-type": content_type}
        content = ACT.encode()

    def get(url, **kwargs):
        seen.update(kwargs["headers"], url=url)
        return Response()

    monkeypatch.setattr(refsources.requests, "get", get)
    return seen


def test_celex_asks_for_english_xhtml_and_titles_the_act(monkeypatch):
    seen = _celex_response(monkeypatch)
    content = refsources.CELEXSource().fetch("32017R0852", ReferenceValidationConfig())
    assert seen == {"Accept": "application/xhtml+xml", "Accept-Language": "eng",
                    "url": "http://publications.europa.eu/resource/celex/32017R0852"}
    assert content.reference_id == "CELEX:32017R0852"
    assert content.title == ("REGULATION (EU) 2017/852 OF THE EUROPEAN PARLIAMENT AND OF THE COUNCIL "
                             "of 17 May 2017 on mercury")
    assert "Article 10" in content.content


def test_celex_refuses_other_answers_and_other_ids(monkeypatch):
    _celex_response(monkeypatch, content_type="application/rdf+xml")  # its catalogue record, not the act
    assert refsources.CELEXSource().fetch("32017R0852", ReferenceValidationConfig()) is None
    _celex_response(monkeypatch, status=404)
    assert refsources.CELEXSource().fetch("32017R0852", ReferenceValidationConfig()) is None
    _celex_response(monkeypatch)
    assert refsources.CELEXSource().fetch("../x", ReferenceValidationConfig()) is None
