---
name: curate-record
description: >-
  Create or improve one DentaMech dental material record end to end:
  scaffold, research, bind terms, quote evidence, validate, record history.
  Use when asked to add, curate, fill in, expand or fix a dental material
  record in kb/materials/. Not for read-only audits (use review-record)
  or for schema changes (use extend-schema).
---

# Curate one dental material record

A record is one dental material. Read `docs/DOMAIN.md` first if you have
not this session. It says what counts as a record and what does not.

## 1. Find or scaffold the record

```bash
ls kb/materials/ | grep -i <word>
just new-record [--id <CURIE>] --name "<name>" --category <CATEGORY>            # dry run
just new-record [--id <CURIE>] --name "<name>" --category <CATEGORY> --model <model-id> --apply
```

Find the id first, below. An id with the OHD prefix also
takes `--term-label "<its label>"`; `new-record` refuses it without one.
`--category` is required, one of `MaterialCategoryEnum` (what the material
is made of). For an experimental material add `--experimental` and
`--purpose`, and `--restorative-class` when the purpose is RESTORATIVE;
`new-record` refuses an experimental record without them.

The id is the OHD CURIE when a term exists. Look it up;
never guess it:

```bash
just search-term OHD "l~<part of the name>"
just term-info OHD <CURIE>
```

OHD's adapter matches whole labels only, so a plain search for a word
that is only part of a label (`"composite"`) finds nothing and still
exits 0. The `l~` prefix makes it a partial match. Search with `l~` before
concluding that no term exists.

A record keyed by a term names it again in `record_term`, with the
ontology's label. `new-record` writes it from `--term-label`, and
`just validate` refuses an id with the OHD prefix without it. The term
check reaches `OHD:0000000` through `record_term`, so this is what
holds the id to the root:

```bash
just new-record --id <CURIE> --name "<name>" --term-label "<label from term-info>" --category <CATEGORY> --apply
```

If no term fits, leave out `--id`: the record gets a minted
`dentamech:<uuid>`. Open a `CURATION_TODO` discussion that says a term
is missing. The `ohd-term-request` skill turns it into a request to OHD.

Check for duplicates by id and by synonym before creating anything.

## 2. Research

Gather sources before writing. Before reading a paper, check the paper log
(`curation/paper_log.tsv`); a paper already rejected or deferred is skipped
unless what blocked it has changed:

```bash
just lookup-paper <DOI|PMID:NNN>        # exit 1: never considered
```

For each source you intend to cite:

```bash
just fetch-reference PMID:<n>
```

Read what came back. If only the abstract is cached, you may quote only the
abstract, unless a local copy of the paper is in `local_full_text/`; then
quote the full text and sign the quotes (see the `evidence-references`
skill). A claim you cannot tie to fetched text is not written. It becomes a
`KNOWLEDGE_GAP` discussion.

## 3. Write

Work section by section. For every descriptor:

- `preferred_term`: your words, as specific as the evidence allows.
- `term`: the ontology binding, found with the `ontology-terms` skill. Leave
  it out rather than guess.
- `evidence`: one or more items, added with `just add-evidence` (see the
  `evidence-references` skill). It fetches the source, checks the quote,
  fills the title and logs the change, so no one hand-writes evidence YAML.

Write the `description` last, from what the sections and sources say: two
or three sentences a newcomer can read. Every fact in it needs a quote.
Quote it at the description, where no section states the fact with
evidence already:

```bash
just add-evidence kb/materials/<stem>.yaml --at description --ref PMID:<n> --snippet "..."
```

A fact you cannot quote does not go in the description.

Set `status: PROPOSED` when the record is complete and valid. Never
`REVIEWED`.

## 4. Validate

```bash
just fill-titles kb/materials/<stem>.yaml --apply   # titles from the cache, for items written by hand
just validate kb/materials/<stem>.yaml
```

`fill-titles` lists any reference that is not cached yet. Fetch it with
`just fetch-reference` and run it again.

Fix every error. Do not change a correct term to silence a lookup outage.
Do not weaken a quote to make it pass. Find the real text.

## 5. Record

Append one event to the record's `curation_history`:

```yaml
  - timestamp: "<ISO-8601 UTC>"
    curator: <harness or login>
    llm_assisted: true
    model: <model-id>
    action: EDIT
    description: <what changed, one or two sentences>
```

Log every paper you considered this session in the paper log, including the
ones you rejected or deferred. The note is your reason in your own words,
never text from the paper:

```bash
just log-paper <DOI|PMID:NNN> ACCEPT --note "..." --record <stem> --apply
just log-paper <DOI|PMID:NNN> REJECT --note "Out of scope: ..." --apply
just log-paper <DOI|PMID:NNN> DEFER  --note "Blocked by ..." --apply
```

For every paper the record cites, the newest row naming the record must be
`ACCEPT`, or `just qc` fails (`just paper-log-cited`). A paper with no DOI is logged as
`PMID:NNN`.

Then one history record for the session:

```bash
just new-history --kind record --slug <stem> --event EDIT --outcome changed \
  --summary "..." --details "..." --actor <harness> --agent-tool <harness> \
  --model <model-id> --apply
```

## Dental rules

Materials are seeded from OHD, so the record usually exists. If it doesn't,
search OHD (`just search-term OHD "l~..."`) before deciding OHD lacks it. Don't
invent a term. A dental material is in scope whatever its purpose and
whether it is commercial or experimental, within the limits in
`docs/DOMAIN.md`, Scope check: dentifrices, autologous biomaterials (including
grafts from the patient's own tooth or bone) and active agents on their own are
out, and membranes, scaffolds and manufactured bone grafts are under review
(log those papers `DEFER`). A material OHD lacks gets a minted
id (`just new-record --name "..." --category ...`, no `--id`), at the grain you would propose
as a term: leave `record_term` unset, put the closest record in `parents`
(OHD-keyed where one fits), and add a `CURATION_TODO` discussion proposing the
term to OHD or another ontology (the `ohd-term-request` skill files it with OHD). An experimental record sets
`experimental: true`, `purpose`, and `restorative_class` when it is
restorative; see `docs/DOMAIN.md`, Classification by purpose. Set
`experimental` only when the source describes the material that way.

Check that nobody else is on it, and continue on an open PR that covers it:

```bash
gh pr list --state all --search "\"<Material name>\"" --json number,title,state,url,headRefName --limit 50
```

Fill sections in this order: `composition`, `setting_mechanisms`,
`clinical_uses`, `regulatory_status`, `properties`, `clinical_performance`,
`adverse_effects`, `standards`, `products`, `synonyms`, `mappings`. Keep the
seeded `id`, `record_term`, `category` and `parents`.

**Verify regulatory facts (required for FDA records).** The research report's
regulatory section is a lead, not a source. Use these:

- Regulation text: `just fetch-reference CFR:872.NNNN`, then read `references_cache/CFR_872.NNNN.md`. Cite it as `CFR:872.NNNN`; its quotes are machine-checked. Quote paragraph (a) into `identification`, and read paragraph (b) for class, special controls and 510(k) exemption.
- Product codes under a regulation: `https://api.fda.gov/device/classification.json?search=regulation_number:"872.NNNN"&limit=50`. Cite each code as `FDA_PRODUCT_CODE:<code>`.
- 510(k) records: `just fetch-reference FDA_PMN:Kxxxxxx`, and cite them the same way.

Already verified regulations are in `docs/regulatory.md`. Reuse them, and add a
row when you verify a new one.

```yaml
regulatory_status:
- agency: FDA
  status: CLEARED            # CLEARED | EXEMPT | APPROVED | UNKNOWN ...
  regulation_number: '872.3690'
  regulation_title: Tooth shade resin material
  device_class: CLASS_II
  product_codes: [EBF, OFW]
  pathways: [PREMARKET_NOTIFICATION_510K]
  identification: <paragraph (a), verbatim>
  approved_uses:
  - name: <use as the regulation states it>
    use_context: DIRECT_RESTORATION
  source_url: https://www.ecfr.gov/current/title-21/section-872.3690
  evidence:
  - reference: CFR:872.3690
    reference_title: 21 CFR 872.3690 Tooth shade resin material
    supports: SUPPORT
    evidence_source: REGULATORY_DOCUMENT
    snippet: <verbatim from paragraph (b)>
    explanation: Classification paragraph.
```

Use one entry per applicable regulation. If no regulation names the material,
record `status: UNKNOWN` with `notes` explaining that, rather than guessing a
class. A specific brand's K-number goes under `products`, not `regulatory_status`.
One brand per `products` entry; its other names go in the entry's `synonyms`.
After adding or renaming a product, run `just products --apply` and commit
`kb/product_dictionary.tsv`, or QC fails.

`evidence_source` describes the cited source: `HUMAN_CLINICAL`, `IN_VITRO`,
`IN_SILICO`, `SYSTEMATIC_REVIEW`, `REGULATORY_DOCUMENT`, `STANDARD`,
`MANUFACTURER` or `TEXTBOOK`.

Useful term anchors: calcareous tooth `UBERON:0001091`, tooth crown
`UBERON:0003675`, tooth root `UBERON:0003677`, dental pulp `UBERON:0001754`,
dentine `UBERON:0001751`, enamel `UBERON:0001752`, jaw skeleton `UBERON:0001708`,
gingiva `UBERON:0001828`, carious teeth `HP:0000670`, oral lichenoid lesion
`HP:0031453`, allergic contact dermatitis `MONDO:0006525`.

Common mistakes: citing a PMID from memory, guessing a product code by analogy,
putting a brand's 510(k) under `regulatory_status`, and editing
`record_term.label`.

## 6. Hand off

Run `just qc`. Open a pull request with the record, the history record, and
any new files under `cache/` and `references_cache/`. List in the pull
request what you could not source.
