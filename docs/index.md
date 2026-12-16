# DentaMech

DentaMech records dental materials, restorative and otherwise: composition, setting, clinical use, performance, adverse effects, regulatory status and standards, one record per material, grounded to OHD where it has a term, with every claim quoted from its source.

DentaMech is a **Mech**: a knowledge base where AI agents do most of
the curation and people review their work. It keeps one record per
dental material, and every record follows the same rules.

- **One file per dental material**, validated against a
  [LinkML schema](elements/index.md).
- **Standard vocabulary.** Records bind terms from established ontologies,
  and each term's identifier and label are checked against the ontology.
- **Every claim has a source.** Each claim cites a paper and quotes it word
  for word, and a program checks that the quote is really in the paper.
- **A full history.** Every change records who made it, human or AI, and why.
- **People review.** Changes arrive as pull requests, and people accept them.

## Explore

| | |
|---|---|
| [Records](records/index.html) | Browse every dental material record |
| [The domain](DOMAIN.md) | What a record is, how records are keyed, what they contain |
| [Curation](CURATION.md) | How records are written and checked |
| [Schema](elements/index.md) | Every class, slot and enum, with diagrams |
| [Record structure](structure.md) | Everything a record can contain, in one diagram |
| [Corpus](corpus.md) | How many records there are, and in what state |
| [Downloads](downloads.md) | The records in every format this Mech exports |
| [Workflows](WORKFLOWS.md) | The automation that checks and curates the records |

## Download

- Records: the [repository](https://github.com/oral-health-and-disease-ontologies/dentamech/tree/main/kb/materials), or [downloads](downloads.md) in every format DentaMech exports.
- Schema: [dentamech.yaml](schema/dentamech.yaml) with its imports merged, and [JSON Schema](schema/dentamech.schema.json).

## What the checks do not check

Validation checks that citations exist, quotes are exact, and ontology
terms are real. It does not check that the science is right. Treat
DentaMech as a curated draft reviewed by people, not as an authority.

## Contribute and cite

Issues and reviews are welcome on
[GitHub](https://github.com/oral-health-and-disease-ontologies/dentamech). See
[CONTRIBUTING.md](https://github.com/oral-health-and-disease-ontologies/dentamech/blob/main/CONTRIBUTING.md).

Records are released under CC-BY-4.0. Code is released under
BSD-3-Clause.
