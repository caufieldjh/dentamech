"""The product dictionary: every curated product name, linked to its material types.

    python -m <slug>.products            # what would change (dry run)
    python -m <slug>.products --apply    # write kb/product_dictionary.tsv
    python -m <slug>.products --check    # fail if the file is out of date (QC runs this)

Products are curated on the records, in each record's `products`. One product
may be listed on several records, one per material type it belongs to (IPS
e.max CAD on both the lithia-based glass ceramic and the ceramic records).
This module joins those entries into one product wherever a name or synonym
matches, after casefolding and collapsing whitespace. It does not split,
guess or merge names any other way: a product the records spell two ways is
fixed on the records, by adding a synonym.

Each product's material types are the records that list it ("direct"). The
records above them through `parents` are its broader types: the dictionary
carries them so a lookup of "Single Bond Universal" also reaches whatever
record sits above universal adhesive.

The TSV has one row per (name, material type) pair, so a lookup by any name
or synonym finds every type the product is listed under.
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .paths import REPO_ROOT
from .validate import iter_records, load

DICTIONARY_PATH = REPO_ROOT / "kb" / "product_dictionary.tsv"
COLUMNS = [
    "product",
    "name",
    "name_type",
    "material_id",
    "material_name",
    "material_term_label",
    "category",
    "manufacturers",
    "broader_material_ids",
    "broader_material_names",
]
SEP = "|"  # joins several values in one cell


def normalize(name: str) -> str:
    """The key two names must share to be the same product."""
    return re.sub(r"\s+", " ", str(name)).strip().casefold()


@dataclass
class Material:
    id: str
    name: str
    stem: str
    term_label: str = ""
    category: str = ""
    parents: list[str] = field(default_factory=list)


@dataclass
class Product:
    name: str  # the name shown: the one most entries use; on a tie, the first in record file order
    names: list[str]  # every name and synonym, name first
    synonyms: list[str]
    manufacturers: list[str]
    materials: list[str]  # ids of the records that list it, sorted by material name
    entries: list[dict]  # (record id, the entry as curated)


def materials_and_entries(records: list[dict]) -> tuple[dict[str, Material], list[tuple[str, dict]]]:
    """Every record as a Material, and every curated product entry with its record's id."""
    mats: dict[str, Material] = {}
    entries: list[tuple[str, dict]] = []
    for r in records:
        data, stem = r["data"], r["stem"]
        rid = str(data.get("id") or stem)
        term = data.get("record_term") or {}
        mats[rid] = Material(
            id=rid,
            name=str(data.get("name") or stem),
            stem=stem,
            term_label=str(term.get("label") or "") if isinstance(term, dict) else "",
            category=str(data.get("category") or ""),
            parents=[str(p) for p in data.get("parents") or []],
        )
        for p in data.get("products") or []:
            if isinstance(p, dict) and p.get("name"):
                entries.append((rid, p))
    return mats, entries


def ancestors(rid: str, mats: dict[str, Material]) -> list[str]:
    """Record ids above rid through parents, nearest first. Parents with no record are skipped."""
    out: list[str] = []
    todo = list(mats[rid].parents) if rid in mats else []
    while todo:
        pid = todo.pop(0)
        if pid in out or pid == rid or pid not in mats:
            continue
        out.append(pid)
        todo.extend(mats[pid].parents)
    return out


def group(entries: list[tuple[str, dict]], mats: dict[str, Material]) -> list[Product]:
    """Join entries that share a normalized name or synonym into products."""
    parent = list(range(len(entries)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    seen: dict[str, int] = {}
    for i, (_, p) in enumerate(entries):
        for n in [p["name"], *(p.get("synonyms") or [])]:
            key = normalize(n)
            if key in seen:
                parent[find(i)] = find(seen[key])
            else:
                seen[key] = i
    groups: dict[int, list[int]] = {}
    for i in range(len(entries)):
        groups.setdefault(find(i), []).append(i)

    products = []
    for idx in groups.values():
        es = [entries[i] for i in idx]
        counts: dict[str, int] = {}
        for _, p in es:
            counts[str(p["name"]).strip()] = counts.get(str(p["name"]).strip(), 0) + 1
        order = list(counts)  # first seen, in record file order
        name = sorted(counts, key=lambda n: (-counts[n], order.index(n)))[0]
        names, keys = [name], {normalize(name)}
        for _, p in es:
            for n in [p["name"], *(p.get("synonyms") or [])]:
                n = str(n).strip()
                if normalize(n) not in keys:
                    keys.add(normalize(n))
                    names.append(n)
        manufacturers = sorted({str(p["manufacturer"]).strip() for _, p in es if p.get("manufacturer")},
                               key=str.casefold)
        materials = sorted({rid for rid, _ in es}, key=lambda m: (mats[m].name.casefold(), m))
        products.append(Product(name=name, names=names, synonyms=names[1:], manufacturers=manufacturers,
                                materials=materials, entries=[(rid, p) for rid, p in es]))
    products.sort(key=lambda p: (p.name.casefold(), p.name))
    return products


def load_records() -> list[dict]:
    out = []
    for path in iter_records():
        data = load(path) or {}
        if isinstance(data, dict):
            out.append({"stem": path.stem, "data": data})
    return out


def build(records: list[dict] | None = None) -> tuple[list[Product], dict[str, Material]]:
    mats, entries = materials_and_entries(load_records() if records is None else records)
    return group(entries, mats), mats


def rows(products: list[Product], mats: dict[str, Material]) -> list[dict[str, str]]:
    out = []
    for p in products:
        for mid in p.materials:
            m = mats[mid]
            up = ancestors(mid, mats)
            for i, n in enumerate(p.names):
                out.append({
                    "product": p.name,
                    "name": n,
                    "name_type": "name" if i == 0 else "synonym",
                    "material_id": m.id,
                    "material_name": m.name,
                    "material_term_label": m.term_label,
                    "category": m.category,
                    "manufacturers": SEP.join(p.manufacturers),
                    "broader_material_ids": SEP.join(up),
                    "broader_material_names": SEP.join(mats[a].name for a in up),
                })
    return out


def to_tsv(table: list[dict[str, str]]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="write the dictionary")
    mode.add_argument("--check", action="store_true", help="exit 1 if the dictionary is out of date")
    parser.add_argument("--out", type=Path, default=DICTIONARY_PATH, help="where the dictionary lives")
    args = parser.parse_args(argv)

    products, mats = build()
    text = to_tsv(rows(products, mats))
    old = args.out.read_text(encoding="utf-8") if args.out.exists() else ""
    shown = args.out.relative_to(REPO_ROOT) if args.out.is_relative_to(REPO_ROOT) else args.out
    multi = [p for p in products if len(p.materials) > 1]
    print(f"{len(products)} products, {sum(len(p.names) for p in products)} names, "
          f"{len(multi)} listed under more than one material type.")
    for p in multi:
        print(f"  {p.name}: " + "; ".join(mats[m].name for m in p.materials))
    if text == old:
        print(f"{shown} is up to date.")
        return 0
    if args.check:
        print(f"{shown} is out of date. Run `just products --apply` and commit it.")
        return 1
    if not args.apply:
        print(f"{shown} would change. Dry run: --apply writes it.")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(f"Wrote {shown}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
