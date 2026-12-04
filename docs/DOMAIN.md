# The DentaMech domain model

This file is the design record for what DentaMech knows. mechmaker
wrote the skeleton. mechmaker's `design-mech-schema` skill fills it in, and every
later schema change updates it. Sections marked TODO are not done.
Where DentaMech adapts mechmaker's
[design decisions](https://monarch-initiative.github.io/mechmaker/design/), this file says how, and why.

## What a record is

One record is one dental material.

A dental material is a material used in dentistry, whatever it is for:
restorative, preventive or auxiliary (see Classification by purpose). Where OHD
has a term for the material, the record is keyed by it; so far those terms all
sit under `OHD:0000000` *dental restoration material*. Where OHD has none, the
record gets a minted id, whether the material is commercial or experimental:
denture base resins (ISO 20795-1), impression materials, bone grafting materials
(21 CFR 872.3930), or an antibacterial composite reported in one study. OHD is not comprehensive, and curating a
material it lacks is how this knowledge base finds the terms to request from
OHD or another ontology. A record says what the material is
made of, how it sets, what it is used for, how it performs, what can go wrong,
and how regulators classify it.

Not every material used in the mouth is a dental material here: dentifrices,
autologous biomaterials and active agents on their own are out of scope (see
Scope check, below). Equipment such as curing lights and handpieces, procedures
as such, and clinical guidance are not records. A specific brand is not a record either: it is an item
under `products` on the record of its material. The knowledge base describes
materials. It does not tell anyone what to put in a tooth.

## Identity

Records are keyed by OHD CURIEs where a term exists, descending from `OHD:0000000`.
Where none exists, the record gets a minted id, `dentamech:<uuid>`
(`just new-record` mints one when given no `--id`), and can be re-grounded
later.

An id never changes when a record is renamed, and no two records share one.

The filename stem is derived from `name`: lowercase, runs of non-alphanumerics
become one underscore.

One OHD term is one record, so OHD's granularity is this Mech's where OHD has
the material. A subtype gets its own record exactly when OHD gives it a term, and
`parents` mirrors OHD's `is_a` links as record ids (for a minted record, see
below). `just seed` writes a stub for each term in the restoration branch;
materials outside it are curated by hand. Report a class at the level of its term, naming subtypes without
describing them in full.

A material with no OHD term still gets a record, under a minted id. This holds
for any purpose and for commercial materials as well as experimental ones: a
commercial impression material with no OHD term gets a record. Search OHD first
(`just search-term OHD "l~..."`); if a term fits, bind it instead. A minted
record is made at the grain you would propose as a term. It leaves
`record_term` unset, and carries a `CURATION_TODO` discussion proposing the
term to OHD, or to another ontology where it fits better. Its `parents` are
the curator's choice of the closest record, OHD-keyed where one fits (an
experimental composite under resin-based composite, `OHD:0000036`), not an
OHD `is_a` link. The `ohd-term-request` skill turns the proposal into a New
Term Request on OHD's issue tracker. When the term exists, the record is
re-grounded to it.

The identity rule accepts an OHD term only under `OHD:0000000`. OHD has no
material terms for impressions, gypsum, sealants, varnishes or waxes (searched
2026-11-19), so this does not bite yet. The first time a non-restorative
material has an OHD term outside that branch, the identity root in the schema
must be widened (the `extend-schema` skill) before the record can bind it.

## Classification by purpose

Alongside `category`, a record can carry the two-level classification proposed
by the project's dental materials expert (issue #50):

1. `purpose`: `PREVENTIVE`, `AUXILIARY` or `RESTORATIVE`.
2. `restorative_class`, for a `RESTORATIVE` material only: `CERAMIC`,
   `COMPOSITE`, `POLYMER` or `METAL`.

`experimental: true` marks a formulation made in a laboratory and reported in
research, with no commercial product behind it. Set it only when the source
describes the material that way. An experimental record must give `purpose`,
and `restorative_class` too when it is restorative; `just validate` enforces
both, and refuses `restorative_class` under any other purpose. For other
records the classification is optional, and existing records were not
reclassified.

This classification is separate from `category` on purpose. `category` says what
a material is made of, on every record, and has places for cements, adhesives
and hybrids. `purpose` says what it is for. `restorative_class` is a second,
coarser answer to what a restorative material is made of, so it overlaps
`category`, and the two must agree where they name the same class:

| `category` | allows `restorative_class` |
|---|---|
| `METAL` | `METAL` only |
| `CERAMIC` | `CERAMIC` only |
| `RESIN_COMPOSITE` | `COMPOSITE` only |
| `POLYMER` | `POLYMER` only |
| `CEMENT`, `ADHESIVE`, `HYBRID`, `OTHER` | any (a resin cement or a compomer may be `COMPOSITE`) |

`just validate` enforces the table. How far the two slots should overlap at all,
and what each means exactly, is issue #56. Whether the classification should cover every
record is an open question (`docs/explanation/design-decisions.md`, section 10).

## Sections

| Section | Ontology | Purpose |
|---|---|---|
| `category` | none | Broad material class, set without needing an ontology. Example: `METAL` |
| `experimental`, `purpose`, `restorative_class` | none | Experimental marker and the two-level classification by purpose. Example: `RESTORATIVE`, `COMPOSITE` |
| `parents` | OHD | Parent records, mirroring `is_a`; for a minted record, the closest record by the curator's choice. Example: `OHD:0000048` |
| `setting_mechanisms` | none | How it hardens or is formed. Example: `AMALGAMATION` |
| `composition` | CHEBI under `CHEBI:24431`, checked with `ols:chebi` | Components, roles and proportions. Example: mercury, `LIQUID` |
| `properties` | PATO under `PATO:0000001`, checked with `ols:pato` | Reported values with unit, method and conditions. Example: flexural strength in MPa |
| `clinical_uses` | OHD procedures under `OHD:0000002`; UBERON under `UBERON:0001062`, checked with `ols:uberon` | What it is used for, and where. Example: `DIRECT_RESTORATION` |
| `clinical_performance` | none | Survival and failure outcomes, with populations |
| `adverse_effects` | HP under `HP:0000118`, checked with `ols:hp`; MONDO under `MONDO:0000001`, checked with `ols:mondo` | What can go wrong. Example: oral lichenoid lesion |
| `regulatory_status` | none | Classification of the device type, FDA first. See `docs/regulatory.md` |
| `products` | none | Specific brands, their other names (`synonyms`) and their 510(k) or PMA submissions. One brand per entry. A brand that belongs to several material types is listed on each of those records; `just products` joins them by name and synonym into `kb/product_dictionary.tsv`, and the record browser's Products page lists them by type |
| `standards` | none | Standards it is tested or specified against. Example: ISO 4049 |
| `mappings` | NCIT, MeSH, ChEBI and others; each prefix declared in the schema | Terms in other vocabularies, in SSSOM's fields (`predicate_id`, `object_id`, `mapping_justification`). `just export` writes them as one SSSOM mapping set. An agent's mapping is `semapv:UnspecifiedMatching`. See the `curate-mappings` skill |
| `evidence` | PMID, DOI, url | Record-level citations |
| `discussions` | none | Open questions and knowledge gaps (mech_shared) |
| `datasets` | accessions | Public datasets (mech_shared) |

The regulatory model has two levels. Classification of the material as a device
type goes in `regulatory_status`. A specific brand's 510(k) goes in
`products[].submissions`. `docs/explanation/design-decisions.md` gives the reasons
for this and the other decisions.

## Sources

PubMed for literature, with quotes checked against abstracts, or against a local copy of a closed paper through signed excerpts. The Code of Federal
Regulations and FDA's product classification and 510(k) databases for regulatory
facts, cited as `url:` and verified by a person or agent, because those sites
block automated checks. ISO and ADA catalogs for standards, and the text of an
ISO standard itself, cited as `ISO.<number>:<part>_<year>_<edition>` and quoted
from a local copy through signed excerpts. OHD for the record
set. Each source goes in `curation/source_queue.tsv` with its license.

## Scope check

The scope was narrowed on 2026-12-03, after a meeting with the project's
dental materials expert (`docs/explanation/design-decisions.md`, section 1).
Before accepting a paper about a material that has no record yet, check it
against this list. If none of it decides the case, log the paper `DEFER`
and open a scope question with the `question`, `curation` and `needs-human`
labels, as #92 to #97 did.

**In scope.**

- Materials a dentist places, bonds, cements, casts or forms in or for the
  mouth: restorative materials, cements, adhesives and bonding agents,
  denture base materials, impression materials, sealants and varnishes.
  Commercial or experimental, with or without an OHD term.
- Adhesives specifically, though OHD has no term for them yet; one may be
  added to OHD soon. Until then, adhesive records use minted ids, as
  `universal_adhesive` does, and are re-grounded when the term exists.
- A material that contains an antimicrobial or other active agent, such as
  a chlorhexidine-releasing composite. The record is the material; the agent
  is a `composition` component.

**A strong sign.** A material that an ISO standard specifies, or that FDA
classifies as a dental device type (21 CFR part 872; see `docs/regulatory.md`),
is likely in scope. This is a heuristic, not a rule: either one strengthens
the case, and a material with neither may still be in scope.

**Out of scope.**

- Dentifrices, toothpastes and other oral care products a patient uses,
  including remineralising pastes, even when a trial applies one in the
  clinic (#92). The project's expert treats them as cosmetics, outside a
  dental materials knowledge base.
- Autologous biomaterials, prepared from the patient's own tissue or blood,
  whether processed or not:
  - blood preparations such as platelet-rich fibrin, injectable PRF and
    concentrated growth factor (#93), modified with an additive or not;
  - grafts made from the patient's own tooth or bone, such as autogenous
    demineralized dentin matrix or particulate autogenous bone. The
    tooth-derived bone graft record was removed for this reason (#102).

  A manufactured graft record may still report an outcome measured with one,
  as a comparator or mixed in, as long as the outcome is the manufactured
  graft's. A paper whose material is autologous is `REJECT`ed, not
  `DEFER`red.
- Antimicrobial, phytochemical and other active agents as records of their
  own: curcumin, chlorhexidine, antibiotics, photosensitizers (#94). They
  may appear in the `composition` of a material that is in scope.
- Equipment, instruments and devices that are not materials (curing lights,
  handpieces), procedures as such, and clinical guidance, because the
  knowledge base describes materials.
- Brand-level detail beyond a regulatory decision worth recording.

**Under review.** Barrier membranes (#96), resorbable scaffolds and meshes
(#97), and manufactured bone grafting materials (synthetic, or from animal
or human donor tissue), which #69 put in scope (#99), are with the project's
expert. Leave papers on membranes and
scaffolds as `DEFER` until the expert answers, and do not add new bone graft
records meanwhile.

**Kinds of evidence.** For now the knowledge base centres on what
manufacturers, regulators and standards bodies say about a material:
instructions for use, FDA classifications and clearances, and ISO and ADA
standards (cited as `docs/CURATION.md` says: an ISO text as `ISO.`, an ADA
standard as `url:` to its catalogue entry), alongside the literature. Wider clinical observation, such as how
clinical grading systems, standards of care or a material's share of use
change over time, is not being added under the current plan.
`clinical_performance` and `adverse_effects` stay as they are.

Purpose is still not a boundary: preventive and auxiliary materials are in
scope, as restorative ones are.

## Related Mechs

None yet. See
https://monarch-initiative.github.io/mechregistry/.
