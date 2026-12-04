"""The product dictionary: products joined across records by name and synonym."""

import csv
import io

from dentamech import products, render


def rec(stem, rid, name, prods=(), parents=()):
    data = {"id": rid, "name": name, "parents": list(parents), "products": list(prods)}
    return {"stem": stem, "data": data}


RECORDS = [
    rec("ceramic", "X:1", "Ceramic", [{"name": "Glaze Max", "manufacturer": "Acme, Inc."}]),
    rec("glass", "X:2", "Glass ceramic", [{"name": "glaze  max", "manufacturer": "Acme"},
                                          {"name": "Other Block"}], parents=["X:1"]),
    rec("adhesive", "X:3", "Adhesive", [{"name": "ToothGlueX", "synonyms": ["TGX"]}]),
    rec("universal", "X:4", "Universal adhesive", [{"name": "TGX", "manufacturer": "Glue Co"}],
        parents=["X:3", "X:missing"]),
]


def test_one_product_many_types_joined_by_name_or_synonym():
    found, mats = products.build(RECORDS)
    by_name = {p.name: p for p in found}
    assert set(by_name) == {"Glaze Max", "Other Block", "ToothGlueX"}
    assert by_name["Glaze Max"].materials == ["X:1", "X:2"]  # case and spacing do not split a product
    assert by_name["Glaze Max"].manufacturers == ["Acme", "Acme, Inc."]
    tgx = by_name["ToothGlueX"]  # a synonym on one record matches a name on another
    assert tgx.materials == ["X:3", "X:4"] and tgx.synonyms == ["TGX"]


def test_a_product_under_two_unrelated_types_is_direct_under_both():
    records = [rec("cement", "Y:1", "Cement", [{"name": "Duo"}]),
               rec("liner", "Y:2", "Liner", [{"name": "DUO", "synonyms": ["Duo Plus"]}])]
    found, _ = products.build(records)
    assert [(p.name, p.materials, p.synonyms) for p in found] == [("Duo", ["Y:1", "Y:2"], ["Duo Plus"])]
    page = render.products_page(records)
    for t in page["types"]:
        assert [p.name for p in t["direct"]] == ["Duo"] and t["via"] == []


def test_ancestors_skip_parents_with_no_record():
    _, mats = products.build(RECORDS)
    assert products.ancestors("X:4", mats) == ["X:3"]
    assert products.ancestors("X:1", mats) == []


def test_tsv_has_a_row_per_name_and_type():
    found, mats = products.build(RECORDS)
    table = list(csv.DictReader(io.StringIO(products.to_tsv(products.rows(found, mats))), delimiter="\t"))
    tgx = [(r["name"], r["name_type"], r["material_id"]) for r in table if r["product"] == "ToothGlueX"]
    assert sorted(tgx) == [("TGX", "synonym", "X:3"), ("TGX", "synonym", "X:4"),
                           ("ToothGlueX", "name", "X:3"), ("ToothGlueX", "name", "X:4")]
    other = next(r for r in table if r["product"] == "Other Block")
    assert other["broader_material_ids"] == "X:1" and other["broader_material_names"] == "Ceramic"


def test_products_page_lists_direct_then_via_narrower_types():
    page = render.products_page(RECORDS)
    types = {t["material"].id: t for t in page["types"]}
    ceramic = types["X:1"]
    assert [p.name for p in ceramic["direct"]] == ["Glaze Max"]
    # Glaze Max is direct on Ceramic, so it is not repeated there as via Glass ceramic.
    assert [(p.name, [m.id for m in subs]) for p, subs in ceramic["via"]] == [("Other Block", ["X:2"])]
    assert page["multi"] == 2


def test_committed_dictionary_is_current():
    assert products.main(["--check"]) == 0
