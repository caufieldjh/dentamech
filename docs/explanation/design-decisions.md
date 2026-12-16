# Design decisions

The decision register, in the style of [DisMech's](https://github.com/monarch-initiative/dismech/blob/main/docs/explanation/design-decisions.md). It records why the project is built the way it is. Change a decision by opening an issue, then updating this page and the schema in the same pull request.

## 1. Scope

**Decision.** One entry per dental material, whatever its purpose (restorative, preventive or auxiliary), keyed by its OHD term where OHD has one and by a minted id where it does not. The knowledge base covers composition, setting, clinical use, performance, safety, regulatory status, standards, and commercial products.

**In scope.** Any material under `OHD:0000000`. Any other dental material, restorative or not, commercial or experimental, with or without an OHD term: denture base materials (ISO 20795-1; issue #51), impression materials, sealants, an experimental formulation reported in research, marked `experimental` (issue #50). Manufactured bone grafting materials for the oral and maxillofacial region (21 CFR 872.3930); the maintainer confirmed these in scope on 2026-11-23 (#69), and they are under review again (see below). Product-level records are in scope when they carry a regulatory decision worth recording.

**Rationale for the widening.** The project's dental materials expert answered issues #50 and #51: denture base materials are a class of materials specified by their own ISO standard, and experimental materials should be recorded, labelled as experimental and placed in a classification by purpose (section 11). Deferring every paper about a material OHD lacks left real literature unusable. The maintainer then widened the scope deliberately, in review of #53: the project is still in development, OHD is not comprehensive, and curating materials OHD lacks is how DentaMech will find the terms to request from OHD or elsewhere. The scope is broad on purpose; narrowing it later is a decision to record here.

**Out of scope.** Dentifrices and other oral care products a patient uses, remineralising pastes included (#92). Autologous biomaterials, prepared from the patient's own tissue or blood: platelet concentrates (#93), and grafts made from the patient's own tooth or bone. The tooth-derived bone graft record, which #69 had admitted, was removed on 2026-12-04 (#102), so curators would not take it as a model. Antimicrobial, phytochemical and other active agents as records of their own (#94); a material that contains one is still a record. Equipment, instruments and devices that are not materials (curing lights, handpieces), procedures as such, and clinical guidance. Purpose is not a boundary. The knowledge base describes materials; it does not tell anyone what to put in a tooth.

**Narrowing, 2026-12-03.** After a meeting with the project's dental materials expert, the maintainer narrowed the scope. Toothpastes are cosmetics in the expert's view, not dental materials. Autologous biomaterials, and most other biomaterials, fall outside a dental materials knowledge base. Antimicrobials are not in scope by themselves. Adhesives are in scope, although OHD has no term for them yet; one may be added to OHD soon. A material an ISO standard specifies, or one FDA classifies as a dental device type, is more likely to be in scope: a heuristic, not a rule. The evidence centres on instructions for use, FDA decisions and standards, alongside the literature; wider clinical observation, such as how grading systems and standards of care change over time, is not being added under the current plan.

**Rationale for the narrowing.** The widening above was deliberate, and so is this. The scope was already wide, and some of the questions it raised (#92 to #97) were about things that are not dental materials in the expert's sense: a consumer product, a preparation from the patient's own blood, a drug-like agent. Restricting the scope now keeps curation on materials that standards, regulators and manufacturers describe as dental materials.

**Under review.** Barrier membranes (#96), resorbable scaffolds and meshes (#97), and the manufactured bone grafting materials curated since #69 (#99) are with the expert. Until they answer, papers on membranes and scaffolds stay `DEFER`, the bone graft records stay as they are, and no new bone graft record is added. `docs/DOMAIN.md`, Scope check, is the working list.

## 2. Anchor ontology

**Decision.** OHD is the anchor. Every entry whose material OHD has binds exactly one OHD term, and the parent links mirror OHD's subclass hierarchy. An entry whose material OHD lacks gets a minted `dentamech:<uuid>` id, leaves `record_term` unset, and is re-grounded when OHD adds the term. Its parent links are the curator's choice of the closest record, not OHD links. The seeder and the identity root (`OHD:0000000`) still cover the restoration branch only; an OHD term for a non-restorative material elsewhere in OHD needs the identity root widened first.

**Rationale.** OHD is the OBO Foundry ontology for oral health, its materials branch already has definitions for the classes clinicians recognize, and it is small enough to validate locally. Where OHD lacks a material, request the term upstream, and meanwhile record the material under a minted id rather than leave its literature unused. A minted id is a placeholder for a term, never a term: nothing outside this knowledge base should treat it as an ontology class.

**Consequence.** The seeder derives the whole tree from OHD, and a new OHD release can add entries without touching curated files.

## 3. Schema framework

**Decision.** LinkML, for the same reasons DisMech chose it: YAML authoring, ontology-bound dynamic enums validated by `linkml-term-validator`, verbatim-quote validation by `linkml-reference-validator`, and generated Python, JSON Schema, and documentation from one source.

## 4. Regulatory model

**Decision.** Two levels. Device-type classification (`regulatory_status`) is separated from product-level decisions (`products[].submissions`).

**Rationale.** FDA's classification regulations describe device *types* and their intended uses; 510(k) clearances belong to *products*. Folding them together would force a choice between duplicating the regulation on every product or losing the product-level indications statement. Keeping both levels means the "what is it approved for" question can be answered at the level the source answers it.

**Decision.** `regulation_number`, `product_codes`, and `submission_number` are validated by pattern, and `identification` is the regulation's own text quoted verbatim.

**Rationale.** These are the join keys to FDA's public databases. A malformed one is worse than a missing one.

**Decision.** Agencies other than FDA are in the enum from the start.

**Rationale.** Cheap now, painful later.

## 5. Evidence policy

**Decision.** The DisMech evidence model, unchanged: reference, verbatim snippet, support level, source type, explanation. Snippets from literature are machine-checked, and so are those from CFR sections (eCFR), FDA product codes and 510(k) records (openFDA), MeSH scope notes, ontology definitions and EU acts, each through an official API, and those from other web pages and PDFs (`url:`). No prefix is skipped. A page that refuses automated readers is quoted through a signed excerpt.

## 6. Ontology set

**Decision.** OHD (materials and procedures), CHEBI (chemistry), UBERON (anatomy), HP and MONDO (adverse effects), PATO (qualities), NCIT (mappings only). The list is enforced by `conf/oak_config.yaml`.

**Deferred.** SNOMED CT and CDT codes as mappings; MeSH for literature retrieval; ISO 1942 vocabulary alignment.

## 7. Categories as a slot, not just ancestry

**Decision.** `category` is an explicit required slot even though it could be derived from OHD ancestry.

**Rationale.** The browser needs it without an ontology in the loop, and some materials (compomers, resin-modified glass ionomers) belong to a category the ontology's tree does not express as a single branch.

## 8. Built on mechmaker

**Decision.** The project was converted to a [mechmaker](https://github.com/monarch-initiative/mechmaker) Mech. It started from `linkml-project-copier`, so `sync-mech` could not follow it. The domain schema, the OHD seeder, and the FDA rules were kept; mechmaker supplies the record contract, the gates, the site, and the workflows.

**Consequences.**

- Records are keyed by `id` and named in `record_term`. `curation_status` became `status`, and all 57 records converted as `DRAFT`. `just compliance` now shows how complete a record is.
- Filenames are lowercase, derived from `name`, and `parents` hold ids.
- `pages/` is no longer committed, and the faceted `app/` browser is replaced by the filterable table on the site's Records page.
- `.copier-answers.yml` names mechmaker, so `sync-mech` works from here on.

## 9. Quote checks: abstracts, plus signed excerpts from closed papers

**Decision.** `linkml-reference-validator` runs with full-text fetching off and with cached entries trusted, so fetched sources are checked against their abstracts. Quotes from the full text of a closed paper are allowed when a curator holds a copy: the quote is checked against that local copy, and the quotes that match are written as signed excerpts to `reference_excerpts/`, which is committed. The paper itself never is.

**Rationale.** By default the validator fetches publisher full text and rewrites the committed cache, so a quote from outside the abstract could pass with nothing a reviewer can see. Many dental materials papers are closed, and their abstracts leave out the composition and setting details records need. Signed excerpts keep those quotes checkable in CI without redistributing the paper.

**Consequences.**

- Local copies go in `local_full_text/`, named by cache stem (e.g. `DOI_10.1016_j.x.2025.11.017.md`). It is gitignored, as are DOI-named folders at the repo root. Since linkml-reference-validator 0.8.0, a local file's text is never written to `references_cache/`.
- `just sign-excerpts` writes a bundle per reference. Each excerpt carries a `verification` record with the SHA-256 of the text it matched. `signed_excerpts_require_verification: true` makes validation ignore entries without one, so a hand-typed excerpt fails.
- The record is an attestation, not a cryptographic signature. Anyone who can edit a bundle can edit its record. Review is the safeguard: a bundle change should add only quotes that appear as snippets in the same pull request.
- Fair-use caps, in non-whitespace characters of quoted text (#55): 1,000 for one quote (`max_excerpt_length`), 600 for one unbroken part between `...` (`max_excerpt_part_length`), and 6,000 for all quotes from one source (`max_total_chars_per_reference`). They are generous on purpose: a record may quote a whole requirement or a paragraph of method, but not reproduce a source; 6,000 is under 10% of ISO 20795-1:2013. In the corpus of 2026-11-19 the longest quote was 364 and the most from one source 2,601.
- The validator has one set of caps for every source, so these bind abstracts and CFR sections too. The total counts every record checked in one run: `just validate-references-all` (in `just qc-full` and the weekly sweep) checks it for the corpus, while the check on a pull request's changed records sees only those, so a record can pass alone and the corpus fail. `tests/test_refsources.py` also sums each source's distinct quotes across `kb/materials/`, offline, so `just qc` catches that on the pull request.
- `max_reference_fraction` stays 0. The validator takes the fraction of the fetched text, and abstracts are quoted at up to half their length, short CFR sections at more. A signed bundle records the length of the local copy it was signed from, and `tests/test_refsources.py` holds every bundle to 10% of it, and to the caps above, in `just qc` on every pull request. Signing refuses any quote over the caps, or that would take its bundle over the total, writes the rest, and exits with an error.
- ISO standards take the same path. They are sold, not published, so an `ISO.` reference is never fetched: it is checked against the curator's local copy and signed, and without the copy only signed excerpts pass (`ISOSource` in `src/dentamech/refsources.py`). The citation is `ISO.<number>:<part>_<year>_<edition>`, one prefix per standard, after bioregistry's `iso.3166` and `iso.639-3`. Readable, and specific to one edition, unlike ISO's catalogue numbers, which name an edition without saying which. Each prefix expands to `https://standards.iso.org/iso/<number>/`, modelled on bioregistry's address for ISO 15926 (`http://standards.iso.org/iso/15926/part14/$1`) rather than taken from a registry; it is a namespace, and an expanded IRI does not resolve to a page.

## 10. Open questions

- Whether the classification by purpose (section 11) should be set on every record, and how it relates to `category` once it is.
- What evidence an experimental record needs: whether one in vitro or animal study is enough, or whether there is a minimum.
- Whether `purpose` should allow more than one value, for a material that is, say, both restorative and preventive.
- How to record a material's move from experimental to commercial: when a formulation reported in research becomes a product, whether its experimental record gains `products` and drops `experimental`, or a new record is made, and how the change is dated.
- How to represent when a term or a class came into use. Some terms have a date of their own ("bioactive" spread around 2017 to 2018), and following them would show how much earlier literature describes what is now called by that name, and how many of those materials became products.

- Whether product records should live in their own files once there are many.
- Whether to model *material systems* (a bonding agent plus its composite) as a separate class.
- How to represent regional restrictions such as amalgam phase-down commitments under the Minamata Convention. For now they go in `restrictions` and `notes`.

## 11. Classification by purpose, beside category

**Decision.** Three optional slots: `experimental` (boolean), `purpose` (`PREVENTIVE`, `AUXILIARY`, `RESTORATIVE`) and `restorative_class` (`CERAMIC`, `COMPOSITE`, `POLYMER`, `METAL`, for a restorative material only). An experimental record must give `purpose`, and `restorative_class` when it is restorative. `just validate` enforces this.

**Rationale.** This is the hierarchy the project's dental materials expert proposed for experimental materials (issue #50): first what the material is for, then, for a restorative material, what class of material it is. It is kept separate from `category` (section 7) because the two answer different questions, and because `category` has places for cements, adhesives and hybrids that the restorative classes do not. Folding one into the other would have meant re-sorting every record on a scheme proposed for experimental materials.

**Consequence.** No existing record changed. A record outside the experimental set may carry the classification; none is required to. `restorative_class` overlaps `category`, so the two must agree where they name the same class (category `METAL`, `CERAMIC`, `RESIN_COMPOSITE` or `POLYMER` allows only the matching restorative class; the other categories allow any), and `just validate` enforces it. The overlap itself is a sign that the meaning of each slot needs stating more precisely; that is issue #56.
