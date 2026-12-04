# DentaMech: Dental Materials Knowledge Base
#
# These recipes are the repository's real interface. CI calls recipes, not
# inlined shell. `just qc` is the one executable definition of green.

set positional-arguments := true

slug := "dentamech"
schema := "src/dentamech/schema/dentamech.yaml"
history_schema := "src/dentamech/schema/history.yaml"
record_class := "DentalMaterial"
records := "kb/materials"
oak_config := "conf/oak_config.yaml"
ref_config := ".linkml-reference-validator.yaml"

# In a git worktree with no .venv of its own, recipes use the primary
# checkout's environment, so each worktree does not build its own. Only while
# pyproject.toml and uv.lock match the primary's: a branch that changes
# dependencies needs its own (`just install` there). The shared environment is
# never synced from here, and the worktree's own src/ is imported first.
shared_env := ```
    common="$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" || exit 0
    [ "$common" != "$(git rev-parse --path-format=absolute --git-dir)" ] || exit 0
    primary="$(dirname "$common")"
    same() { if [ -e "$1" ]; then cmp -s "$1" "$2"; else [ ! -e "$2" ]; fi; }
    if [ ! -d .venv ] && [ -d "$primary/.venv" ] \
        && same pyproject.toml "$primary/pyproject.toml" && same uv.lock "$primary/uv.lock"; then
        echo "$primary/.venv"
    fi
```
export UV_PROJECT_ENVIRONMENT := env("UV_PROJECT_ENVIRONMENT", if shared_env != "" { shared_env } else { ".venv" })
export UV_NO_SYNC := env("UV_NO_SYNC", if shared_env != "" { "1" } else { "false" })
export PYTHONPATH := if shared_env != "" { justfile_directory() / "src" + if env("PYTHONPATH", "") != "" { ":" + env("PYTHONPATH") } else { "" } } else { env("PYTHONPATH", "") }

default:
    @just --list --unsorted

# Install the package and dev tools. In a worktree that shares the primary
# checkout's environment, this does nothing: install there instead.
install:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ -n "{{shared_env}}" ]; then
        echo "This worktree uses {{shared_env}}; run just install in the primary checkout."
        exit 0
    fi
    uv sync --extra dev

# ---------------------------------------------------------------- validation

# Full validation of one record: closed schema, ontology terms, identity,
# verbatim quotes. Network on first use of a term or reference; cached after.
validate file:
    uv run python -m {{slug}}.validate "$1"
    @just validate-terms "$1"
    @just check-identity "$1"
    @just validate-references "$1"

# Closed-schema validation of one record. Unknown fields are errors.
validate-schema file:
    uv run python -m {{slug}}.validate "$1"

# Every bound CURIE exists, sits under its enum root, and carries its real label.
validate-terms *files:
    uv run python -m {{slug}}.termcheck validate-data "$@" -s {{schema}} -t {{record_class}} --labels -c {{oak_config}}

# Same, from the term cache only. Never touches the network.
validate-terms-offline *files:
    uv run python -m {{slug}}.termcheck validate-data "$@" -s {{schema}} -t {{record_class}} --labels -c {{oak_config}} --offline

# Every snippet appears verbatim in its cited source.
validate-references *files:
    uv run python -m {{slug}}.lrv validate data "$@" --schema {{schema}} --target-class {{record_class}} --no-full-text --config {{ref_config}}

# Pass record files; --reference ID signs one source, --check reports bundles
# that are out of date without writing. Commit bundles, never the papers.
# Sign quotes from closed papers in local_full_text/ into reference_excerpts/.
sign-excerpts *args:
    uv run python -m {{slug}}.lrv excerpts sign "$@" --config {{ref_config}}

# Closed-schema validation of every record.
validate-all:
    uv run python -m {{slug}}.validate

# Term validation of every record (network on first run).
validate-terms-all:
    #!/usr/bin/env bash
    set -euo pipefail
    # find, not the ** glob: globstar needs bash 4, and macOS ships bash 3.2.
    files=()
    while IFS= read -r f; do files+=("$f"); done < <(find {{records}} -name '*.yaml' | sort)
    if [ ${#files[@]} -eq 0 ]; then echo "No records under {{records}}."; exit 0; fi
    uv run python -m {{slug}}.termcheck validate-data "${files[@]}" -s {{schema}} -t {{record_class}} --labels -c {{oak_config}}

# Record ids follow the identity enum's rule: direct children only, or not
# the root itself, when the schema says so. linkml-term-validator ignores
# is_direct, so this asks the ontology for each id's parents (network).
check-identity *files:
    uv run python -m {{slug}}.terms check-identity "$@"

# Reference validation of every record (network on first run).
validate-references-all:
    #!/usr/bin/env bash
    set -euo pipefail
    # find, not the ** glob: globstar needs bash 4, and macOS ships bash 3.2.
    files=()
    while IFS= read -r f; do files+=("$f"); done < <(find {{records}} -name '*.yaml' | sort)
    if [ ${#files[@]} -eq 0 ]; then echo "No records under {{records}}."; exit 0; fi
    uv run python -m {{slug}}.lrv validate data "${files[@]}" --schema {{schema}} --target-class {{record_class}} --no-full-text --config {{ref_config}}

# Terms and quotes for some records, for CI on the records a PR changed.
# Cache-first; does not download full text. If the ontology service does not
# answer (exit 2), the terms are checked against the committed cache instead.
validate-changed *files:
    #!/usr/bin/env bash
    set -uo pipefail
    uv run python -m {{slug}}.termcheck validate-data "$@" -s {{schema}} -t {{record_class}} --labels -c {{oak_config}}
    rc=$?
    if [ "$rc" -eq 2 ]; then
        echo "::warning title=Ontology service unreachable::Checking terms against the committed cache only."
        uv run python -m {{slug}}.termcheck validate-data "$@" -s {{schema}} -t {{record_class}} --labels -c {{oak_config}} --offline
        rc=$?
        if [ "$rc" -ne 0 ]; then
            echo "::error title=Terms not checked::The ontology service is down and some terms are not in cache/. Run 'just validate FILE' locally and commit cache/, or re-run this job later."
        fi
    fi
    [ "$rc" -eq 0 ] || exit "$rc"
    uv run python -m {{slug}}.terms check-identity "$@"
    rc=$?
    if [ "$rc" -eq 2 ]; then
        echo "::warning title=Identity not checked::The ontology service did not answer. Run 'just check-identity' locally."
    elif [ "$rc" -ne 0 ]; then
        exit "$rc"
    fi
    uv run python -m {{slug}}.lrv validate data "$@" --schema {{schema}} --target-class {{record_class}} --no-full-text --config {{ref_config}} --no-full-text

# Fetch a reference into references_cache/ and print it. Read it before quoting it.
fetch-reference ref:
    uv run python -m {{slug}}.lrv lookup "$1" --config {{ref_config}}

# Search an ontology. Give an OAK adapter, or a prefix to use the one
# conf/oak_config.yaml gives it: `just search-term GO "cell wall organization"`
search-term adapter query:
    #!/usr/bin/env bash
    set -euo pipefail
    a="$1"; [[ "$a" == *:* ]] || a="$(uv run python -m {{slug}}.terms adapter "$a")"
    # A failed BioPortal request prints its URL, which holds the API key.
    uv run runoak -i "$a" search "$2" 2>&1 | sed -E 's/(apikey=)[^&[:space:]]+/\1***/g'

# Show one term: `just term-info GO GO:0071555` (a prefix or an OAK adapter)
term-info adapter curie:
    #!/usr/bin/env bash
    set -euo pipefail
    a="$1"; [[ "$a" == *:* ]] || a="$(uv run python -m {{slug}}.terms adapter "$a")"
    # A failed BioPortal request prints its URL, which holds the API key.
    uv run runoak -i "$a" info "$2" 2>&1 | sed -E 's/(apikey=)[^&[:space:]]+/\1***/g'

# is-a ancestors of a term, through its prefix's adapter: `just term-ancestors ENVO:00000051`
term-ancestors curie:
    uv run python -m {{slug}}.terms ancestors "$1"

# Direct is-a parents of a term: `just term-parents VBO:0009093`
term-parents curie:
    uv run python -m {{slug}}.terms parents "$1"

# Does a term sit under a root? `just term-under GO:0015979 GO:0008150`
term-under curie root:
    uv run python -m {{slug}}.terms check "$1" --root "$2"

# ---------------------------------------------------------------- curation

# Scaffold a record. Dry-run by default; --apply writes it. Without --id the
# id is minted, {{slug}}:<uuid>. --category is required (MaterialCategoryEnum);
# --experimental, --purpose and --restorative-class set the classification.
# `just new-record --name "Example" --category POLYMER --apply`
new-record *args:
    uv run python -m {{slug}}.records new "$@"

# Add an evidence item to a record: fetches the source, checks the quote,
# fills the title, logs the change. Dry run unless --apply.
# `just add-evidence data/.../x.yaml --at measurements[0] --ref PMID:123 --snippet "..." --apply`
add-evidence file *args:
    uv run python -m {{slug}}.evidence "$@"

# Fill missing reference_title values from references_cache/. No network.
# Dry run unless --apply. `just fill-titles` for every record, or name files.
fill-titles *args:
    uv run python -m {{slug}}.titles "$@"

# Start the schema from an existing one: a LinkML schema, or another format
# through schema-automator (--from json-schema, owl, xsd, ...). Copy mode by
# default; --mode reference imports it unchanged. Dry run unless --apply.
# `just import-schema https://.../schema.yaml --record-class Sample`
import-schema *args:
    uv run python -m {{slug}}.schema_import "$@"

# Run a conversion script, which reads an existing knowledge base and writes
# DRAFT records through validation. Dry run unless --apply; --limit 5 for a trial.
# `just convert scripts/convert_old_kb.py --limit 5`
convert script *args:
    uv run python "$@"

# Stub every OHD dental restoration material that has no record. Never overwrites.
seed *args:
    uv run python -m {{slug}}.seed "$@"

# Scaffold a repository-level history record under history/. Dry-run unless --apply.
# `just new-history --kind record --slug example --event CREATE --outcome changed --summary "..." --details "..."`
new-history *args:
    uv run python -m {{slug}}.history new "$@"

# Validate history records against the vendored history schema.
validate-history target="history":
    uv run python -m {{slug}}.history validate "$1"

# Every time a paper was considered as a source, and the verdict. Exit 1 if never.
# PAPER is a DOI or PMID:NNN. `just lookup-paper 10.1016/j.ajodo.2025.11.017`, `just lookup-paper PMID:6948048`
lookup-paper paper:
    uv run python -m {{slug}}.paper_log lookup "$1"

# Append a row to curation/paper_log.tsv. Dry-run unless --apply. VERDICT is ACCEPT, REJECT or DEFER.
# PAPER is a DOI or PMID:NNN; a PMID whose cached reference has a DOI is logged under that DOI.
# `just log-paper 10.1000/xyz REJECT --note "Why, in your words." [--record <stem>] [--history <path>] --apply`
log-paper *args:
    uv run python -m {{slug}}.paper_log add "$@"

# Validate curation/paper_log.tsv against src/{{slug}}/schema/paper_log.yaml and its rules.
validate-paper-log:
    uv run python -m {{slug}}.paper_log validate

# Fail if a paper-log row present at BASE was edited, reordered or removed, or a row new
# since BASE names a record or history file that does not exist. CI runs it on PRs.
paper-log-append base:
    uv run python -m {{slug}}.paper_log check-append --base "$1"

# Fail unless, for each paper a record cites (DOI: or PMID:), the newest paper-log row naming that record is ACCEPT.
# Offline: a PMID is resolved to its DOI through references_cache/. Part of `just qc`.
paper-log-cited:
    uv run python -m {{slug}}.paper_log check-cited

# Papers newly cited in FILES (since --base REV) with no paper-log row. Advisory: exits 0 unless --base is not a known revision.
# `just paper-log-coverage --base origin/main kb/materials/<stem>.yaml`
paper-log-coverage *args:
    uv run python -m {{slug}}.paper_log coverage "$@"

# Corpus statistics.
report *args:
    uv run python -m {{slug}}.report "$@"

# The product dictionary, kb/product_dictionary.tsv: every curated product
# name and synonym, linked to its material types (dry-run unless --apply;
# --check fails when it is out of date, as QC does).
products *args:
    uv run python -m {{slug}}.products "$@"

# Completeness score per record, lowest first; or what one record lacks.
compliance *files:
    uv run python -m {{slug}}.compliance "$@"

# Load the records into a running database named in conf/load.yaml, through
# linkml-store, and count them back. `just load mongodb`, `just load neo4j --replace`.
load *args:
    uv run python -m {{slug}}.load "$@"

# Export the records in the formats conf/export.yaml names, into build/export/,
# and read each file back. `just export --list` shows the formats.
export *args:
    uv run python -m {{slug}}.export "$@"

# Create or update the GitHub labels listed in .github/labels.yaml.
labels *args:
    uv run --no-project --with pyyaml python .github/scripts/sync_labels.py "$@"

# ---------------------------------------------------------------- research

# Which deep-research providers this machine can use.
research-providers:
    uv run python -m {{slug}}.research providers

# Research one record (its filename stem) or a new name. Costs a provider run.
# `just research claude_code <record stem>`, or `just research falcon <record stem> -- --fallback`
research provider target *args:
    uv run python -m {{slug}}.research run "$@"

# Redo a report's reference and term checks, into the report.
research-validate report:
    uv run python -m {{slug}}.research validate "$1"

# Which records have research, and from which providers.
research-status:
    uv run python -m {{slug}}.research status

# The research prompt's placeholders can be filled; warns if it is still generic.
research-check:
    uv run python -m {{slug}}.research check-template

# ---------------------------------------------------------------- docs

# Build the documentation site into site/ (strict: a broken link fails).
docs-build:
    uv run python -m {{slug}}.docs build

# Serve the documentation at http://127.0.0.1:8000 while you edit.
docs-serve:
    uv run python -m {{slug}}.docs serve

# Check conf/site.yaml and report the text contrast of the chosen colors.
site-check:
    uv run python -m {{slug}}.site check

# ---------------------------------------------------------------- site

# Render the record browser into pages/ to look at locally. Not committed:
# `just docs-build` renders it fresh into the site.
render:
    uv run python -m {{slug}}.render

# ---------------------------------------------------------------- code

# Run the test suite
test *args:
    uv run pytest "$@"

# Lint. Schema warnings print but do not fail; the vendored module carries some.
lint:
    uv run ruff check .
    uv run linkml-lint --config .linkmllint.yaml --ignore-warnings {{schema}}
    uv run linkml-lint --config .linkmllint.yaml --ignore-warnings src/{{slug}}/schema/paper_log.yaml

# Auto-fix lint findings
lint-fix:
    uv run ruff check --fix .

# Generate Pydantic classes from the schema into build/
gen-python:
    mkdir -p build
    uv run gen-pydantic {{schema}} > build/{{slug}}_pydantic.py

# ---------------------------------------------------------------- gates

# The authoritative offline gate. CI runs the same script.
qc:
    uv run python -m {{slug}}.qc

# qc plus the network gates: terms and references for every record.
qc-full:
    uv run python -m {{slug}}.qc --network

# ---------------------------------------------------------------- worktrees

# Start work on a new branch in its own worktree, made from origin's default
# branch, under ~/worktrees/<repository>/ (or $MECH_WORKTREES). The primary
# checkout stays on the default branch.
worktree branch:
    #!/usr/bin/env bash
    set -euo pipefail
    primary="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
    base="$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD || echo origin/main)"
    dest="${MECH_WORKTREES:-$HOME/worktrees}/$(basename "$primary")/${1//\//-}"
    git fetch --quiet origin "${base#origin/}"
    git worktree add --no-track -b "$1" "$dest" "$base"
    echo "Worktree for $1: $dest"

# Remove worktrees, and their branches, once pushed and then merged into
# origin's default branch or deleted on origin. Keeps any with uncommitted
# work, and any branch never pushed.
worktree-clean:
    #!/usr/bin/env bash
    set -euo pipefail
    primary="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
    base="$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD || echo origin/main)"
    git fetch --quiet --prune origin
    git worktree prune
    git worktree list --porcelain | awk '/^worktree /{p=substr($0,10)} /^branch /{print p "\t" substr($0,19)}' |
    while IFS=$'\t' read -r path branch; do
        [ "$path" = "$primary" ] || [ -d "$path/.git" ] && continue
        # Only branches that were pushed: a new one is an ancestor of the base too.
        upstream="$(git for-each-ref --format='%(upstream)' "refs/heads/$branch")"
        [ -n "$upstream" ] || continue
        gone="$(git for-each-ref --format='%(upstream:track)' "refs/heads/$branch")"
        if [ "$gone" = "[gone]" ] || git merge-base --is-ancestor "$branch" "$base"; then
            if [ -n "$(git -C "$path" status --porcelain)" ]; then
                echo "kept $path: uncommitted changes"
                continue
            fi
            git worktree remove "$path"
            git branch -D "$branch"
            echo "removed $path ($branch)"
        fi
    done

# Pull every template change from mechmaker into this repository at once.
# To see each change and choose, use mechmaker's sync-mech skill instead.
update-template:
    uvx copier update --skip-answered
