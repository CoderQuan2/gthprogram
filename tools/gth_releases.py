#!/usr/bin/env python3
"""Release control plane for Geotopological Hydrodynamics (T. Abram).

`releases.json` at the repository root is the single source of truth for the
programme's public records.  This tool, standard library only, does five
things and nothing else:

  validate  schema and rules checks on the manifest, then (unless --offline)
            live public reads of Zenodo comparing DOI, concept DOI, title,
            publication date, and every file's name, size and MD5, and
            confirming each manifest record is still the latest version of
            its concept.
  generate  rewrite the generated record cards in index.html and the
            releases table in README.md from the manifest, and replace every
            previous DOI still printed in those files with the current DOI.
  prepare   check and hash the files for a new version, screen file names
            and text inputs for content that must never go public, and print
            a release plan as JSON.  It touches nothing on Zenodo.
  publish   deposit a prepared plan on Zenodo as a NEW VERSION of the
            existing record.  Dry-run by default; a real deposit requires a
            token in the environment, --publish, and
            --i-have-author-approval, all three.  It never creates a
            brand-new record for any record in the manifest, monograph
            included.
  links     check that DOI and repository URLs resolve.

Which Zenodo API: Zenodo runs on InvenioRDM, but the deposit API documented
at https://developers.zenodo.org is still the deposition API under
/api/deposit/depositions, and that is what this tool uses for writes
(newversion action, bucket file upload, metadata update, publish action).
Public reads use /api/records/<id> and the links that response returns
(links.latest).  Response shapes for the public reads were verified against
the live records on 2026-12-21: a record carries doi, conceptdoi,
metadata.title, metadata.publication_date, and files[] entries with key,
size and checksum of the form "md5:<hex>".  The authenticated draft shape
could not be exercised without a token, so draft handling reads files
defensively (key or filename or name; id when present) and aborts before
publishing if the inherited metadata is not in the documented deposition
form.

Exit codes: 0 success (including a dry-run publish), 1 validation failure,
drift, screening failure, or --check finding changes, 2 usage error
(argparse), 3 network or Zenodo API unavailable (the work could not be
verified; this is deliberately distinct from drift).

The token is read only from the ZENODO_TOKEN environment variable and is
never printed, logged, or written to a file.
"""

from __future__ import annotations

import argparse
import datetime
import difflib
import hashlib
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_BASE_DEFAULT = "https://zenodo.org/api"
USER_AGENT = (
    "gthprogram-release-tool/1.0 "
    "(+https://github.com/CoderQuan2/gthprogram; tabram2000@proton.me)"
)

CARDS_START = "<!-- RELEASES:CARDS:START -->"
CARDS_END = "<!-- RELEASES:CARDS:END -->"
TABLE_START = "<!-- RELEASES:TABLE:START -->"
TABLE_END = "<!-- RELEASES:TABLE:END -->"

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_NETWORK = 3

ZENODO_DOI_RE = re.compile(r"^10\.5281/zenodo\.(\d+)$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MD5_RE = re.compile(r"^[0-9a-f]{32}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

KINDS = {"monograph", "paper", "supplement"}
VERSION_POLICIES = {"version-update-only", "version-update"}

# ---------------------------------------------------------------------------
# Public-content screening
# ---------------------------------------------------------------------------
# Hard failures: content that must never reach a public surface.
#   * the book, in any form;
#   * bracket standing tags such as [F], [D], [CONSISTENCY];
#   * internal laboratory shorthand and internal code labels.
# The list is deliberately specific: ordinary scientific words (fraction,
# closure, kernel, screening, gate) are not banned.
HARD_SCREEN = [
    (re.compile(r"\bbook\b", re.I), "the book is not public"),
    (re.compile(r"\[[A-Z][A-Z0-9_-]{0,20}\]"),
     "bracket standing tag; state the standing in a plain sentence"),
    (re.compile(r"\bgth\d+\b", re.I), "internal programme code"),
    (re.compile(r"\b[A-Z]{1,3}-\d{3}\b"), "internal code label"),
    (re.compile(r"\b(?:synapse|praxis)\b", re.I), "internal working name"),
    (re.compile(r"\bsealed[-_ ]clean\b", re.I), "internal working label"),
    (re.compile(r"\bkill[-_ ]line\b", re.I), "internal shorthand; "
     "say registered falsification condition"),
    (re.compile(r"\btier[-_ ]tags?\b", re.I), "internal shorthand"),
    (re.compile(r"\blab shorthand\b", re.I), "internal shorthand"),
    (re.compile(r"\bprivate\b", re.I), "marked private"),
    (re.compile(r"\bdo[-_ ]not[-_ ](?:publish|release|share)\b", re.I),
     "marked not for publication"),
    (re.compile(r"\bTODO\b"), "unfinished marker"),
]
# Warnings: worth a human look before anything goes public, not a block.
WARN_SCREEN = [
    (re.compile(r"\bfenced\b", re.I), "working shorthand; "
     "prefer a plain statement of the open condition"),
    (re.compile(r"\bsealed\b", re.I), "working label"),
    (re.compile(r"\bdraft\b", re.I), "marked draft"),
    (re.compile(r"\bwedge\b", re.I), "working shorthand"),
    (re.compile(r"\bundischarged\b", re.I), "working shorthand"),
]


def screen_text(label: str, text: str) -> tuple[list[str], list[str]]:
    """Screen one text input. Returns (hard failures, warnings)."""
    hard, warn = [], []
    if not text:
        return hard, warn
    for pattern, why in HARD_SCREEN:
        m = pattern.search(text)
        if m:
            hard.append(f"{label}: {why} (matched {m.group(0)!r})")
    for pattern, why in WARN_SCREEN:
        m = pattern.search(text)
        if m:
            warn.append(f"{label}: {why} (matched {m.group(0)!r})")
    return hard, warn


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

class NetworkError(Exception):
    """Zenodo or the network could not be reached; nothing was verified."""


class ApiError(Exception):
    def __init__(self, status: int, url: str, body: str = ""):
        super().__init__(f"HTTP {status} from {url}" + (f": {body[:400]}" if body else ""))
        self.status = status
        self.url = url


def is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"error: {path} does not exist")
    except json.JSONDecodeError as exc:
        raise SystemExit(f"error: {path} is not valid JSON: {exc}")


def save_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")


def norm_md5(value) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip().lower()
    if value.startswith("md5:"):
        value = value[4:]
    return value or None


def valid_date(value) -> bool:
    if not isinstance(value, str) or not DATE_RE.match(value):
        return False
    try:
        datetime.date.fromisoformat(value)
        return True
    except ValueError:
        return False


def http_request(method: str, url: str, *, token: str | None = None,
                 json_body=None, raw_body: bytes | None = None,
                 timeout: int = 60) -> tuple[int, bytes, str]:
    """One HTTP request. Returns (status, body, final url).

    Raises NetworkError when no answer could be obtained at all, and
    ApiError for an HTTP error status.  A 429 is never retried.
    """
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = raw_body
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), resp.geturl()
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace") if exc.fp else ""
        if exc.code == 429 or exc.code >= 500:
            raise NetworkError(f"HTTP {exc.code} from {url} "
                               f"(rate limited or server error; not retried)") from exc
        raise ApiError(exc.code, url, body) from exc
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
        raise NetworkError(f"could not reach {url}: {exc}") from exc


def http_json(method: str, url: str, **kw) -> dict:
    _, body, _ = http_request(method, url, **kw)
    if not body.strip():
        return {}
    try:
        return json.loads(body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise NetworkError(f"{url} did not return JSON: {exc}") from exc


def file_hashes(path: Path) -> dict:
    md5, sha = hashlib.md5(), hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            md5.update(chunk)
            sha.update(chunk)
            size += len(chunk)
    return {"name": path.name, "size": size,
            "md5": md5.hexdigest(), "sha256": sha.hexdigest()}


# ---------------------------------------------------------------------------
# Manifest validation (schema and rules, no network)
# ---------------------------------------------------------------------------

def _book_mentions(record: dict) -> list[str]:
    """The book is not public. Fail if a record or file presents it.

    The manifest's own rules may (and do) state that the book is not public,
    so rules are not screened here; only records and their files are.
    Identity fields are checked for the word itself; the summary is checked
    for presenting the book as an available work, so an ordinary phrase
    cannot trip the ban by accident.
    """
    problems = []
    rid = record.get("id", "<no id>")
    for field in ("id", "kind", "label", "title"):
        value = record.get(field)
        if isinstance(value, str) and re.search(r"\bbook\b", value, re.I):
            problems.append(f"record {rid}: {field} mentions the book, "
                            "which is not public")
    summary = record.get("summary")
    if isinstance(summary, str) and re.search(
            r"\bthe book\b|\bbook\b[^.]{0,40}\b(?:public|available|released|published)\b",
            summary, re.I):
        problems.append(f"record {rid}: summary presents the book, "
                        "which is not public")
    current = record.get("current") or {}
    for f in current.get("files") or []:
        name = (f or {}).get("name", "")
        if re.search(r"\bbook\b", str(name), re.I):
            problems.append(f"record {rid}: file {name!r} mentions the book, "
                            "which is not public")
    return problems


def validate_schema(manifest: dict) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for the manifest alone."""
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(manifest, dict):
        return ["manifest is not a JSON object"], []

    if manifest.get("schema_version") != 1:
        errors.append(f"schema_version must be 1, got {manifest.get('schema_version')!r}")

    program = manifest.get("program")
    if not isinstance(program, dict):
        errors.append("program must be an object")
        program = {}
    for field in ("name", "author", "landing_page"):
        if not isinstance(program.get(field), str) or not program[field].strip():
            errors.append(f"program.{field} must be a non-empty string")
    landing = program.get("landing_page", "")
    if isinstance(landing, str) and landing and not landing.startswith("https://"):
        errors.append("program.landing_page must be an https URL")

    rules = manifest.get("rules")
    if not isinstance(rules, list) or not all(isinstance(r, str) and r.strip() for r in rules):
        errors.append("rules must be a list of non-empty strings")

    records = manifest.get("records")
    if not isinstance(records, list) or not records:
        errors.append("records must be a non-empty list")
        records = []

    seen_ids: dict[str, int] = {}
    current_dois: dict[str, str] = {}
    concept_dois: dict[str, str] = {}
    previous_owner: dict[str, str] = {}

    for i, rec in enumerate(records):
        where = f"records[{i}]"
        if not isinstance(rec, dict):
            errors.append(f"{where} must be an object")
            continue
        rid = rec.get("id")
        if not isinstance(rid, str) or not SLUG_RE.match(rid):
            errors.append(f"{where}.id must be a lowercase slug, got {rid!r}")
            rid = str(rid)
        where = f"record {rid}"
        if rid in seen_ids:
            errors.append(f"duplicate record id {rid!r}")
        seen_ids[rid] = i

        errors.extend(_book_mentions(rec))

        if rec.get("kind") not in KINDS:
            errors.append(f"{where}: kind must be one of {sorted(KINDS)}, "
                          f"got {rec.get('kind')!r}")
        for field in ("label", "title", "summary"):
            if not isinstance(rec.get(field), str) or not rec[field].strip():
                errors.append(f"{where}: {field} must be a non-empty string")

        policy = rec.get("version_policy")
        if policy not in VERSION_POLICIES:
            errors.append(f"{where}: version_policy must be one of "
                          f"{sorted(VERSION_POLICIES)}, got {policy!r}")
        if rid == "monograph" and policy != "version-update-only":
            errors.append("record monograph: version_policy must be "
                          "'version-update-only'; the monograph is always a "
                          "version update on its existing record, never a "
                          "new record")

        concept_doi = rec.get("concept_doi")
        m = ZENODO_DOI_RE.match(concept_doi) if isinstance(concept_doi, str) else None
        if not m:
            errors.append(f"{where}: concept_doi is not a well-formed Zenodo "
                          f"DOI: {concept_doi!r}")
        else:
            if concept_doi in concept_dois:
                errors.append(f"{where}: concept DOI {concept_doi} is also "
                              f"used by record {concept_dois[concept_doi]}")
            concept_dois[concept_doi] = rid
            crid = rec.get("concept_record_id")
            if crid is not None and crid != int(m.group(1)):
                errors.append(f"{where}: concept_record_id {crid!r} does not "
                              f"match concept_doi {concept_doi}")

        current = rec.get("current")
        if not isinstance(current, dict):
            errors.append(f"{where}: current must be an object")
            continue
        doi = current.get("doi")
        m = ZENODO_DOI_RE.match(doi) if isinstance(doi, str) else None
        if not m:
            errors.append(f"{where}: current.doi is not a well-formed Zenodo "
                          f"DOI: {doi!r}")
        else:
            if doi in current_dois:
                errors.append(f"{where}: current DOI {doi} is also current "
                              f"for record {current_dois[doi]}")
            current_dois[doi] = rid
            if current.get("record_id") != int(m.group(1)):
                errors.append(f"{where}: current.record_id "
                              f"{current.get('record_id')!r} does not match "
                              f"current.doi {doi}")
            if doi == concept_doi:
                errors.append(f"{where}: current DOI equals the concept DOI; "
                              "a version has its own DOI")
        if not valid_date(current.get("publication_date")):
            errors.append(f"{where}: current.publication_date must be "
                          f"YYYY-MM-DD, got {current.get('publication_date')!r}")
        for field in ("pages", "version_number"):
            value = current.get(field)
            if value is not None and not (is_int(value) and value > 0):
                errors.append(f"{where}: current.{field} must be a positive "
                              f"integer or null, got {value!r}")
        version = current.get("version")
        if version is not None and not (isinstance(version, (str, int))
                                        and str(version).strip()):
            errors.append(f"{where}: current.version must be a non-empty "
                          f"string, an integer, or null, got {version!r}")

        files = current.get("files")
        if not isinstance(files, list) or not files:
            errors.append(f"{where}: current.files must be a non-empty list")
            files = []
        names = set()
        for f in files:
            if not isinstance(f, dict):
                errors.append(f"{where}: each file must be an object")
                continue
            name = f.get("name")
            if not isinstance(name, str) or not name.strip() or "/" in name:
                errors.append(f"{where}: file name must be a plain file name, "
                              f"got {name!r}")
                continue
            if name in names:
                errors.append(f"{where}: duplicate file name {name!r}")
            names.add(name)
            if not (is_int(f.get("size")) and f["size"] > 0):
                errors.append(f"{where}: file {name} size must be a positive "
                              f"integer, got {f.get('size')!r}")
            md5 = norm_md5(f.get("md5"))
            if md5 is None:
                warnings.append(f"{where}: file {name} has no md5; its bytes "
                                "cannot be verified against Zenodo")
            elif not MD5_RE.match(md5):
                errors.append(f"{where}: file {name} md5 is not 32 hex "
                              f"characters: {f.get('md5')!r}")

        previous = rec.get("previous_dois", [])
        if not isinstance(previous, list):
            errors.append(f"{where}: previous_dois must be a list")
            previous = []
        for pdoi in previous:
            if not (isinstance(pdoi, str) and ZENODO_DOI_RE.match(pdoi)):
                errors.append(f"{where}: previous DOI is not well-formed: {pdoi!r}")
                continue
            if pdoi in previous_owner:
                errors.append(f"{where}: previous DOI {pdoi} is also listed "
                              f"under record {previous_owner[pdoi]}")
            previous_owner[pdoi] = rid

        relations = rec.get("relations", [])
        if not isinstance(relations, list):
            errors.append(f"{where}: relations must be a list")
            relations = []
        for rel in relations:
            if not isinstance(rel, dict) or not rel.get("relation") \
                    or not rel.get("identifier"):
                errors.append(f"{where}: each relation needs relation and "
                              f"identifier, got {rel!r}")
        if rec.get("kind") == "supplement" and not any(
                isinstance(r, dict) and r.get("relation") == "isSupplementTo"
                for r in relations):
            warnings.append(f"{where}: a supplement with no isSupplementTo "
                            "relation; everything stays cross-linked")

    if records and "monograph" not in seen_ids:
        errors.append("the manifest has no monograph record")

    for pdoi, rid in previous_owner.items():
        if pdoi in current_dois:
            errors.append(f"record {rid}: previous DOI {pdoi} is the current "
                          f"DOI of record {current_dois[pdoi]}")
        if pdoi in concept_dois:
            errors.append(f"record {rid}: previous DOI {pdoi} is a concept DOI")

    repos = manifest.get("repositories", [])
    if not isinstance(repos, list):
        errors.append("repositories must be a list")
        repos = []
    for repo in repos:
        if not isinstance(repo, dict) or not repo.get("name") \
                or not str(repo.get("url", "")).startswith("https://"):
            errors.append(f"repository entries need a name and an https url, "
                          f"got {repo!r}")

    return errors, warnings


# ---------------------------------------------------------------------------
# Live Zenodo comparison
# ---------------------------------------------------------------------------

def compare_record(rec: dict, live: dict, latest: dict | None) -> list[str]:
    """Drift between one manifest record and Zenodo's own answers.

    `live` is GET /api/records/<current record id>; `latest` is the record
    at links.latest, or None when it could not be read.  Version strings and
    page counts are not compared: Zenodo's public record does not reliably
    carry either (metadata.version is absent on three of the four current
    records), and inventing a comparison would be worse than none.
    """
    drift: list[str] = []
    rid = rec["id"]
    current = rec["current"]
    meta = live.get("metadata") or {}

    def check(field, manifest_value, live_value):
        if manifest_value != live_value:
            drift.append(f"{rid}: {field} — manifest {manifest_value!r}, "
                         f"Zenodo {live_value!r}")

    check("doi", current.get("doi"), live.get("doi"))
    check("concept DOI", rec.get("concept_doi"), live.get("conceptdoi"))
    if rec.get("concept_record_id") is not None and live.get("conceptrecid") is not None:
        # conceptrecid arrives as an int on records, a string elsewhere.
        try:
            live_crid = int(live["conceptrecid"])
        except (TypeError, ValueError):
            live_crid = live["conceptrecid"]
        check("concept record id", rec["concept_record_id"], live_crid)
    check("title", (rec.get("title") or "").strip(),
          (meta.get("title") or "").strip())
    check("publication date", current.get("publication_date"),
          meta.get("publication_date"))

    live_files = {}
    for f in live.get("files") or []:
        name = f.get("key") or f.get("filename") or f.get("name")
        if name:
            live_files[name] = f
    manifest_files = {f["name"]: f for f in current.get("files") or []}
    for name in sorted(set(manifest_files) - set(live_files)):
        drift.append(f"{rid}: file {name!r} is in the manifest but not on Zenodo")
    for name in sorted(set(live_files) - set(manifest_files)):
        drift.append(f"{rid}: file {name!r} is on Zenodo but not in the manifest")
    for name in sorted(set(manifest_files) & set(live_files)):
        mf, lf = manifest_files[name], live_files[name]
        if mf.get("size") != lf.get("size"):
            drift.append(f"{rid}: file {name} size — manifest "
                         f"{mf.get('size')}, Zenodo {lf.get('size')}")
        m_md5, l_md5 = norm_md5(mf.get("md5")), norm_md5(lf.get("checksum"))
        if m_md5 and l_md5 and m_md5 != l_md5:
            drift.append(f"{rid}: file {name} md5 — manifest {m_md5}, "
                         f"Zenodo {l_md5}")

    if latest is not None and latest.get("id") != current.get("record_id"):
        drift.append(
            f"{rid}: manifest current record {current.get('record_id')} "
            f"({current.get('doi')}) is no longer the latest version; "
            f"Zenodo's latest is {latest.get('id')} ({latest.get('doi')})")
    return drift


def validate_live(manifest: dict, api_base: str) -> tuple[list[str], list[str]]:
    """Return (drift, network problems) from public Zenodo reads."""
    drift: list[str] = []
    network: list[str] = []
    for rec in manifest.get("records", []):
        record_id = rec["current"]["record_id"]
        url = f"{api_base}/records/{record_id}"
        try:
            live = http_json("GET", url)
        except ApiError as exc:
            drift.append(f"{rec['id']}: Zenodo answered HTTP {exc.status} for "
                         f"record {record_id}; the record is missing or not public")
            continue
        except NetworkError as exc:
            network.append(f"{rec['id']}: {exc}")
            continue
        latest = None
        latest_url = (live.get("links") or {}).get("latest") \
            or f"{api_base}/records/{record_id}/versions/latest"
        try:
            latest = http_json("GET", latest_url)
        except (ApiError, NetworkError) as exc:
            network.append(f"{rec['id']}: could not read the latest version: {exc}")
        drift.extend(compare_record(rec, live, latest))
    return drift, network


def cmd_validate(args) -> int:
    manifest = load_json(args.manifest)
    errors, warnings = validate_schema(manifest)
    for w in warnings:
        print(f"WARNING: {w}")
    if errors:
        print(f"MANIFEST INVALID — {len(errors)} problem(s):")
        for e in errors:
            print(f"  ERROR: {e}")
        return EXIT_FAIL
    print(f"Manifest schema and rules: OK "
          f"({len(manifest['records'])} records, {args.manifest})")
    if args.offline:
        print("Offline: Zenodo was not consulted.")
        return EXIT_OK
    drift, network = validate_live(manifest, args.api_base)
    for n in network:
        print(f"  NETWORK: {n}")
    if drift:
        print(f"DRIFT — the manifest and Zenodo disagree "
              f"({len(drift)} difference(s)):")
        for d in drift:
            print(f"  DRIFT: {d}")
        print("Fix the manifest to match Zenodo (or finish the release that "
              "changed Zenodo), then regenerate. See RELEASES.md.")
        return EXIT_FAIL
    if network:
        print("NETWORK: Zenodo could not be fully read, so the manifest is "
              "UNVERIFIED. This is not drift; re-run when the API answers.")
        return EXIT_NETWORK
    print("Zenodo live check: OK — every record matches, and each manifest "
          "record is the latest version of its concept.")
    return EXIT_OK


# ---------------------------------------------------------------------------
# Generation: landing-page cards and README table
# ---------------------------------------------------------------------------

def version_display(current: dict) -> str | None:
    """The version as printed in public. The version number wins: a stored
    Zenodo version string can be an old working label and must not be
    republished on the landing page."""
    if current.get("version_number") is not None:
        return str(current["version_number"])
    if current.get("version") is not None:
        return str(current["version"])
    return None


def render_cards(manifest: dict) -> str:
    cards = []
    for rec in manifest["records"]:
        cur = rec["current"]
        esc = html.escape
        meta_bits = []
        if version_display(cur):
            meta_bits.append(f"Version {version_display(cur)}")
        if cur.get("publication_date"):
            meta_bits.append(cur["publication_date"])
        if cur.get("pages"):
            meta_bits.append(f"{cur['pages']} pages")
        lines = [
            '      <article class="card">',
            f'        <span class="tag">{esc(rec["label"])}</span>',
            f'        <h3>{esc(rec["title"])}</h3>',
            f'        <p>{esc(rec["summary"])}</p>',
        ]
        if meta_bits:
            lines.append(f'        <span class="doi">{esc(" · ".join(meta_bits))}</span>')
        lines.append(
            f'        <a class="doi" href="https://doi.org/{esc(cur["doi"], quote=True)}">'
            f'doi.org/{esc(cur["doi"])}</a>')
        lines.append(
            f'        <a class="doi" href="https://doi.org/{esc(rec["concept_doi"], quote=True)}">'
            f'all versions: doi.org/{esc(rec["concept_doi"])}</a>')
        lines.append('      </article>')
        cards.append("\n".join(lines))
    return "\n".join(cards)


def render_table(manifest: dict) -> str:
    def cell(text) -> str:
        return str(text).replace("|", "\\|").replace("\n", " ").strip()

    rows = [
        "| Record | Title | Current version | All versions | Published | Version | Pages |",
        "|---|---|---|---|---|---|---|",
    ]
    for rec in manifest["records"]:
        cur = rec["current"]
        rows.append(
            f"| {cell(rec['label'])} | {cell(rec['title'])} "
            f"| [{cur['doi']}](https://doi.org/{cur['doi']}) "
            f"| [{rec['concept_doi']}](https://doi.org/{rec['concept_doi']}) "
            f"| {cur.get('publication_date') or '—'} "
            f"| {version_display(cur) or '—'} "
            f"| {cur.get('pages') or '—'} |")
    return "\n".join(rows)


def replace_between(text: str, start: str, end: str, block: str,
                    filename: str) -> str:
    if start not in text or end not in text:
        raise SystemExit(
            f"error: {filename} does not carry the generated-section markers\n"
            f"  {start}\n  {end}\n"
            "Insert them around the section the manifest owns (see "
            "RELEASES.md), then run generate again. Nothing was written.")
    head, rest = text.split(start, 1)
    _, tail = rest.split(end, 1)
    return f"{head}{start}\n{block}\n{_indent_of(text, end)}{end}{tail}"


def _indent_of(text: str, marker: str) -> str:
    idx = text.find(marker)
    line_start = text.rfind("\n", 0, idx) + 1
    prefix = text[line_start:idx]
    return prefix if prefix.strip() == "" else ""


def replace_previous_dois(text: str, manifest: dict) -> str:
    pairs = []
    for rec in manifest["records"]:
        for pdoi in rec.get("previous_dois", []):
            pairs.append((pdoi, rec["current"]["doi"]))
    for old, new in sorted(pairs, key=lambda p: -len(p[0])):
        text = text.replace(old, new)
    return text


def generated_contents(manifest: dict, root: Path) -> dict[Path, tuple[str, str]]:
    """{path: (current text, generated text)} for index.html and README.md."""
    out = {}
    index = root / "index.html"
    readme = root / "README.md"
    for path, start, end, block in (
            (index, CARDS_START, CARDS_END, render_cards(manifest)),
            (readme, TABLE_START, TABLE_END, render_table(manifest))):
        if not path.exists():
            raise SystemExit(f"error: {path} does not exist")
        original = path.read_text(encoding="utf-8")
        generated = replace_previous_dois(original, manifest)
        generated = replace_between(generated, start, end, block, path.name)
        out[path] = (original, generated)
    return out


def cmd_generate(args) -> int:
    manifest = load_json(args.manifest)
    errors, _ = validate_schema(manifest)
    if errors:
        print("MANIFEST INVALID — refusing to generate from it:")
        for e in errors:
            print(f"  ERROR: {e}")
        return EXIT_FAIL
    root = args.root or args.manifest.resolve().parent
    contents = generated_contents(manifest, root)
    changed = {p: (o, g) for p, (o, g) in contents.items() if o != g}
    if args.check:
        if not changed:
            print("Generate check: OK — index.html and README.md match the manifest.")
            return EXIT_OK
        print("Generate check FAILED — these files do not match the manifest "
              "(run: python3 tools/gth_releases.py generate):")
        for path, (original, generated) in changed.items():
            diff = difflib.unified_diff(
                original.splitlines(), generated.splitlines(),
                fromfile=f"{path.name} (on disk)",
                tofile=f"{path.name} (from manifest)", lineterm="")
            print("\n".join(list(diff)[:120]))
        return EXIT_FAIL
    for path, (_, generated) in changed.items():
        path.write_text(generated, encoding="utf-8")
        print(f"rewrote {path}")
    if not changed:
        print("Already up to date; nothing changed.")
    return EXIT_OK


# ---------------------------------------------------------------------------
# Prepare a new version
# ---------------------------------------------------------------------------

def find_record(manifest: dict, record_id: str) -> dict:
    for rec in manifest.get("records", []):
        if rec.get("id") == record_id:
            return rec
    known = ", ".join(r.get("id", "?") for r in manifest.get("records", []))
    raise SystemExit(f"error: no record {record_id!r} in the manifest "
                     f"(known: {known})")


def collect_files(file_args: list[str], directory: Path | None) -> list[Path]:
    paths = [Path(p) for p in file_args]
    if directory is not None:
        if not directory.is_dir():
            raise SystemExit(f"error: {directory} is not a directory")
        paths.extend(sorted(
            p for p in directory.iterdir()
            if p.is_file() and not p.name.startswith(".")
            and p.name not in {"README.md", "RELEASE-NOTES.md"}))
    if not paths:
        raise SystemExit("error: no release files given (--file or --dir)")
    seen = set()
    for p in paths:
        if not p.is_file():
            raise SystemExit(f"error: release file does not exist: {p}")
        if p.stat().st_size == 0:
            raise SystemExit(f"error: release file is empty: {p}")
        if p.name in seen:
            raise SystemExit(f"error: two release files share the name {p.name!r}")
        seen.add(p.name)
    return paths


def make_plan(manifest: dict, record_id: str, paths: list[Path], *,
              version: str, date: str, title: str | None = None,
              summary: str | None = None, description: str | None = None,
              pages: int | None = None, version_number: int | None = None,
              root: Path | None = None) -> tuple[dict, list[str], list[str]]:
    """Build a release plan. Returns (plan, hard failures, warnings)."""
    rec = find_record(manifest, record_id)
    cur = rec["current"]
    hard: list[str] = []
    warn: list[str] = []

    if not valid_date(date):
        hard.append(f"publication date must be YYYY-MM-DD, got {date!r}")
    if not str(version).strip():
        hard.append("version must not be empty")

    plan_title = title or rec["title"]
    plan_summary = summary or rec["summary"]
    for label, text in (("title", plan_title), ("summary", plan_summary),
                        ("description", description or ""),
                        ("version", str(version))):
        h, w = screen_text(label, text)
        hard.extend(h)
        warn.extend(w)

    files = []
    for p in paths:
        h, w = screen_text(f"file name {p.name!r}", p.name)
        hard.extend(h)
        warn.extend(w)
        entry = file_hashes(p)
        try:
            entry["path"] = str(p.resolve().relative_to(root.resolve())) \
                if root else str(p)
        except ValueError:
            entry["path"] = str(p)
        files.append(entry)

    if version_number is None and cur.get("version_number") is not None:
        version_number = cur["version_number"] + 1

    plan = {
        "schema_version": 1,
        "kind": "zenodo-new-version",
        "record_id": rec["id"],
        "label": rec["label"],
        "concept_doi": rec["concept_doi"],
        "concept_record_id": rec.get("concept_record_id"),
        "new_version_of": {"record_id": cur["record_id"], "doi": cur["doi"]},
        "version_policy": rec["version_policy"],
        "version": str(version),
        "version_number": version_number,
        "publication_date": date,
        "pages": pages,
        "title": plan_title,
        "summary": plan_summary,
        # Only sent to Zenodo when the operator supplied one; otherwise the
        # record's existing description is kept exactly as it stands.
        "description": description,
        "relations": rec.get("relations", []),
        "files": files,
        "screening": {
            "hard_failures": hard,
            "warnings": warn,
            "limit": "File names and text inputs were screened. The inside "
                     "of a PDF was not: read the deposited files before "
                     "approving a release.",
        },
        "steps": [
            "Confirm the manifest record is still Zenodo's latest version.",
            "Create a new-version draft of the existing record (never a new record).",
            "Remove the inherited files from the draft and upload the files above, verifying each MD5 Zenodo returns.",
            "Update the draft metadata: title, version, publication date, cross-links; keep everything else as inherited.",
            "Publish the draft. Zenodo mints the new version DOI.",
            "Write the new DOI into releases.json, regenerate the landing page and README, and ship the GitHub release together with it.",
        ],
    }
    return plan, hard, warn


def cmd_prepare(args) -> int:
    manifest = load_json(args.manifest)
    errors, _ = validate_schema(manifest)
    if errors:
        print("MANIFEST INVALID — refusing to prepare a release from it:")
        for e in errors:
            print(f"  ERROR: {e}")
        return EXIT_FAIL
    root = args.root or args.manifest.resolve().parent
    paths = collect_files(args.file or [], args.dir)
    plan, hard, warn = make_plan(
        manifest, args.record_id, paths, version=args.version,
        date=args.date, title=args.title, summary=args.summary,
        description=args.description, pages=args.pages,
        version_number=args.version_number, root=root)
    for w in warn:
        print(f"WARNING: {w}", file=sys.stderr)
    if hard:
        print("SCREENING FAILED — this release must not go public as it stands:",
              file=sys.stderr)
        for h in hard:
            print(f"  ERROR: {h}", file=sys.stderr)
        return EXIT_FAIL
    if args.plan:
        save_json(args.plan, plan)
        print(f"plan written to {args.plan}", file=sys.stderr)
    if args.write_manifest:
        # The current record does not move until Zenodo has minted a DOI.
        # What is recorded here is only that a release is pending.
        rec = find_record(manifest, args.record_id)
        rec["pending_release"] = {
            "version": plan["version"],
            "version_number": plan["version_number"],
            "publication_date": plan["publication_date"],
            "pages": plan["pages"],
            "files": [{k: f[k] for k in ("name", "size", "md5", "sha256")}
                      for f in plan["files"]],
        }
        save_json(args.manifest, manifest)
        print(f"pending release recorded in {args.manifest} "
              "(current record unchanged until Zenodo mints the DOI)",
              file=sys.stderr)
    print(json.dumps(plan, indent=2, ensure_ascii=False))
    return EXIT_OK


# ---------------------------------------------------------------------------
# Publish
# ---------------------------------------------------------------------------

def publish_gates(token: str | None, publish: bool, approval: bool) -> list[str]:
    """What is missing before a real deposit may happen. Empty means go."""
    missing = []
    if not token:
        missing.append("ZENODO_TOKEN is not set in the environment")
    if not publish:
        missing.append("--publish was not given")
    if not approval:
        missing.append("--i-have-author-approval was not given "
                       "(publication decisions are the author's alone)")
    return missing


def verify_plan_files(plan: dict, root: Path) -> list[str]:
    problems = []
    for f in plan.get("files", []):
        path = Path(f["path"])
        if not path.is_absolute():
            path = root / path
        if not path.is_file():
            problems.append(f"planned file is missing: {path}")
            continue
        now = file_hashes(path)
        for field in ("size", "md5", "sha256"):
            if f.get(field) is not None and now[field] != f[field]:
                problems.append(f"{f['name']}: {field} changed since the plan "
                                f"was prepared (plan {f[field]}, now {now[field]})")
    return problems


def check_plan_against_manifest(plan: dict, manifest: dict) -> list[str]:
    rec = find_record(manifest, plan.get("record_id", ""))
    problems = []
    if plan.get("concept_doi") != rec["concept_doi"]:
        problems.append(f"plan concept DOI {plan.get('concept_doi')} is not "
                        f"the manifest's {rec['concept_doi']}")
    if (plan.get("new_version_of") or {}).get("record_id") != rec["current"]["record_id"]:
        problems.append("the plan was prepared against record "
                        f"{(plan.get('new_version_of') or {}).get('record_id')}, "
                        f"but the manifest's current record is "
                        f"{rec['current']['record_id']}; prepare a fresh plan")
    hard, _ = screen_text("title", plan.get("title", ""))
    problems.extend(hard)
    for f in plan.get("files", []):
        hard, _ = screen_text(f"file name {f.get('name')!r}", f.get("name", ""))
        problems.extend(hard)
    return problems


def describe_publish(plan: dict, api_base: str) -> str:
    files = "\n".join(f"    - {f['name']}  ({f['size']} bytes, md5 {f['md5']})"
                      for f in plan.get("files", []))
    return (
        f"Record:        {plan.get('label')} ({plan.get('record_id')}), "
        f"concept DOI {plan.get('concept_doi')}\n"
        f"New version of: record {plan['new_version_of']['record_id']} "
        f"({plan['new_version_of']['doi']}) — a version update on the "
        f"existing record, never a new record\n"
        f"Version:       {plan.get('version')}"
        + (f" (version number {plan['version_number']})"
           if plan.get("version_number") else "") + "\n"
        f"Date:          {plan.get('publication_date')}\n"
        f"Title:         {plan.get('title')}\n"
        f"Files:\n{files}\n"
        f"API:           {api_base} (documented deposition API)\n"
        "Calls it would make:\n"
        f"    GET  {api_base}/records/{plan['new_version_of']['record_id']}/versions/latest   (drift guard)\n"
        f"    POST {api_base}/deposit/depositions/{plan['new_version_of']['record_id']}/actions/newversion\n"
        "    GET  <links.latest_draft from that response>\n"
        "    DELETE each inherited draft file, then PUT each file above to the draft bucket, verifying the MD5 Zenodo returns\n"
        "    PUT  <draft>  (inherited metadata with title, version, date and cross-links updated)\n"
        "    POST <draft>/actions/publish\n"
        "Publishing is one-way: a published Zenodo version cannot be "
        "unpublished through the API."
    )


def _draft_file_name(f: dict) -> str | None:
    return f.get("key") or f.get("filename") or f.get("name")


def _merged_relations(inherited: list, planned: list) -> list:
    merged, seen = [], set()
    for rel in list(inherited or []) + list(planned or []):
        if not isinstance(rel, dict) or not rel.get("relation") \
                or not rel.get("identifier"):
            continue
        key = (rel["relation"], rel["identifier"])
        if key in seen:
            continue
        seen.add(key)
        # The deposition API detects the identifier scheme itself and does
        # not take a scheme field.
        entry = {"relation": rel["relation"], "identifier": rel["identifier"]}
        if rel.get("resource_type"):
            entry["resource_type"] = rel["resource_type"]
        merged.append(entry)
    return merged


def deposit_new_version(plan: dict, root: Path, api_base: str, token: str,
                        draft_only: bool = False) -> dict:
    """The real deposit. Raises on any surprise; an unpublished draft left
    behind is named in the error so a human can inspect or discard it."""
    latest_id = plan["new_version_of"]["record_id"]
    latest = http_json("GET", f"{api_base}/records/{latest_id}/versions/latest")
    if latest.get("id") != latest_id:
        raise SystemExit(
            f"error: Zenodo's latest version is {latest.get('id')} "
            f"({latest.get('doi')}), not the manifest's {latest_id}. "
            "The manifest has drifted; fix it before releasing. Nothing "
            "was deposited.")

    created = http_json(
        "POST", f"{api_base}/deposit/depositions/{latest_id}/actions/newversion",
        token=token, json_body={})
    draft_url = (created.get("links") or {}).get("latest_draft")
    if not draft_url:
        raise SystemExit("error: Zenodo's new-version response carried no "
                         "links.latest_draft; nothing was published. Check "
                         "the account's drafts in the Zenodo interface.")
    draft = http_json("GET", draft_url, token=token)
    draft_id = draft.get("id")
    bucket = (draft.get("links") or {}).get("bucket")
    if not draft_id or not bucket:
        raise SystemExit(f"error: draft {draft_url} has no id or bucket; "
                         "nothing was published.")

    def fail(message: str):
        raise SystemExit(
            f"error: {message}\nAn unpublished draft (id {draft_id}) is "
            "left on Zenodo. Inspect it in the Zenodo interface, or discard "
            "it there; only one unpublished new version can exist at a time. "
            "Nothing was published.")

    metadata = dict(draft.get("metadata") or {})
    if not metadata.get("upload_type"):
        fail("the draft's inherited metadata is not in the documented "
             "deposition form (no upload_type), so this tool will not guess "
             "at it.")

    for f in draft.get("files") or []:
        name = _draft_file_name(f)
        try:
            if f.get("id"):
                http_request("DELETE",
                             f"{api_base}/deposit/depositions/{draft_id}"
                             f"/files/{f['id']}", token=token)
            elif name:
                http_request("DELETE",
                             f"{bucket}/{urllib.parse.quote(name)}", token=token)
        except (ApiError, NetworkError) as exc:
            fail(f"could not remove inherited file {name!r}: {exc}")

    for f in plan["files"]:
        path = Path(f["path"])
        if not path.is_absolute():
            path = root / path
        try:
            uploaded = http_json(
                "PUT", f"{bucket}/{urllib.parse.quote(f['name'])}",
                token=token, raw_body=path.read_bytes(), timeout=600)
        except (ApiError, NetworkError) as exc:
            fail(f"upload of {f['name']} failed: {exc}")
        returned = norm_md5(uploaded.get("checksum"))
        if returned and returned != f["md5"]:
            fail(f"Zenodo's MD5 for {f['name']} is {returned}, the plan's "
                 f"is {f['md5']}.")

    metadata.pop("doi", None)  # the previous version's DOI must not carry over
    metadata["title"] = plan["title"]
    metadata["version"] = plan["version"]
    metadata["publication_date"] = plan["publication_date"]
    if plan.get("description"):
        metadata["description"] = plan["description"]
    relations = _merged_relations(metadata.get("related_identifiers"),
                                  plan.get("relations"))
    if relations:
        metadata["related_identifiers"] = relations
    try:
        http_json("PUT", f"{api_base}/deposit/depositions/{draft_id}",
                  token=token, json_body={"metadata": metadata})
    except (ApiError, NetworkError) as exc:
        fail(f"metadata update was refused: {exc}")

    draft = http_json("GET", f"{api_base}/deposit/depositions/{draft_id}",
                      token=token)
    on_draft = {_draft_file_name(f) for f in draft.get("files") or []}
    planned = {f["name"] for f in plan["files"]}
    if on_draft != planned:
        fail(f"the draft holds {sorted(n for n in on_draft if n)}, the plan "
             f"says {sorted(planned)}.")

    if draft_only:
        return {"published": False, "draft_id": draft_id,
                "draft_url": (draft.get("links") or {}).get("html"),
                "record_id": plan["record_id"]}

    try:
        result = http_json(
            "POST",
            f"{api_base}/deposit/depositions/{draft_id}/actions/publish",
            token=token, json_body={})
    except (ApiError, NetworkError) as exc:
        fail(f"the publish action failed: {exc}")
    doi = result.get("doi") or (result.get("metadata") or {}).get("doi")
    record_id = result.get("record_id") or result.get("id")
    if not doi:
        raise SystemExit(
            f"error: Zenodo accepted the publish action for draft {draft_id} "
            "but returned no DOI. Check the record in the Zenodo interface "
            "before doing anything else; do not re-run blindly.")
    return {"published": True, "doi": doi, "record_id": record_id,
            "concept_doi": result.get("conceptdoi") or plan["concept_doi"],
            "manifest_record_id": plan["record_id"],
            "version": plan["version"],
            "version_number": plan.get("version_number"),
            "publication_date": plan["publication_date"]}


def apply_publish_to_manifest(manifest: dict, plan: dict, result: dict) -> None:
    rec = find_record(manifest, plan["record_id"])
    old_doi = rec["current"]["doi"]
    previous = rec.setdefault("previous_dois", [])
    if old_doi not in previous:
        previous.insert(0, old_doi)
    rec["current"] = {
        "doi": result["doi"],
        "record_id": result["record_id"],
        "version": plan["version"],
        "version_number": plan.get("version_number"),
        "publication_date": plan["publication_date"],
        "pages": plan.get("pages"),
        "files": [{k: f[k] for k in ("name", "size", "md5")}
                  for f in plan["files"]],
    }
    rec["title"] = plan["title"]
    rec["summary"] = plan["summary"]
    rec.pop("pending_release", None)
    manifest["verified"] = {
        "at": datetime.date.today().isoformat(),
        "source": "Published through tools/gth_releases.py; DOI returned by "
                  "Zenodo, file checksums verified on upload.",
    }


def cmd_publish(args) -> int:
    manifest = load_json(args.manifest)
    errors, _ = validate_schema(manifest)
    if errors:
        print("MANIFEST INVALID — refusing to publish from it:")
        for e in errors:
            print(f"  ERROR: {e}")
        return EXIT_FAIL
    plan = load_json(args.plan)
    root = args.root or args.manifest.resolve().parent
    problems = check_plan_against_manifest(plan, manifest) \
        + verify_plan_files(plan, root)
    if problems:
        print("PLAN DOES NOT HOLD — nothing was deposited:")
        for p in problems:
            print(f"  ERROR: {p}")
        return EXIT_FAIL

    token = os.environ.get("ZENODO_TOKEN") or None
    missing = publish_gates(token, args.publish, args.i_have_author_approval)
    print(describe_publish(plan, args.api_base))
    if missing:
        print("\nDRY RUN — nothing was sent to Zenodo. A real deposit still needs:")
        for m in missing:
            print(f"  - {m}")
        return EXIT_OK

    result = deposit_new_version(plan, root, args.api_base, token,
                                 draft_only=args.draft_only)
    print(json.dumps(result, indent=2))
    if args.result:
        save_json(args.result, result)
    if result.get("published") and args.write_manifest:
        apply_publish_to_manifest(manifest, plan, result)
        save_json(args.manifest, manifest)
        print(f"{args.manifest} updated to {result['doi']}. Now regenerate "
              "the landing page and README, and ship the GitHub release "
              "together with this version.")
    elif result.get("published"):
        print("The manifest was NOT updated (no --write-manifest). It now "
              "drifts from Zenodo until releases.json carries "
              f"{result['doi']}.")
    return EXIT_OK


# ---------------------------------------------------------------------------
# Links
# ---------------------------------------------------------------------------

def manifest_urls(manifest: dict) -> list[tuple[str, str]]:
    urls = [("landing page", manifest["program"]["landing_page"])]
    for rec in manifest["records"]:
        urls.append((f"{rec['label']} current DOI",
                     f"https://doi.org/{rec['current']['doi']}"))
        urls.append((f"{rec['label']} concept DOI",
                     f"https://doi.org/{rec['concept_doi']}"))
    for repo in manifest.get("repositories", []):
        urls.append((f"repository {repo['name']}", repo["url"]))
    return urls


def cmd_links(args) -> int:
    manifest = load_json(args.manifest)
    broken, network = [], []
    for label, url in manifest_urls(manifest):
        try:
            try:
                status, _, final = http_request("HEAD", url, timeout=30)
            except ApiError as exc:
                if exc.status not in (403, 405, 501):
                    raise
                status, _, final = http_request("GET", url, timeout=30)
        except ApiError as exc:
            print(f"  BROKEN  {exc.status}  {label}: {url}")
            broken.append(url)
            continue
        except NetworkError as exc:
            print(f"  NETWORK       {label}: {exc}")
            network.append(url)
            continue
        print(f"  OK      {status}  {label}: {url}"
              + (f"  ->  {final}" if final != url else ""))
    if broken:
        print(f"{len(broken)} link(s) broken.")
        return EXIT_FAIL
    if network:
        print(f"{len(network)} link(s) could not be checked; this is a "
              "network problem, not a broken link.")
        return EXIT_NETWORK
    print("All links resolve.")
    return EXIT_OK


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gth_releases.py",
        description="Release control plane for Geotopological Hydrodynamics. "
                    "See RELEASES.md for the runbook.")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p, root=False):
        p.add_argument("--manifest", type=Path, default=Path("releases.json"),
                       help="path to releases.json (default: ./releases.json)")
        if root:
            p.add_argument("--root", type=Path, default=None,
                           help="repository root (default: the manifest's directory)")
        p.add_argument("--api-base",
                       default=os.environ.get("ZENODO_API_BASE", API_BASE_DEFAULT),
                       help="Zenodo API base (default %(default)s; point at "
                            "https://sandbox.zenodo.org/api for the sandbox)")

    p = sub.add_parser("validate", help="check the manifest, then Zenodo")
    common(p)
    p.add_argument("--offline", action="store_true",
                   help="schema and rules only; do not consult Zenodo")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("generate",
                       help="rewrite the landing-page cards and README table")
    common(p, root=True)
    p.add_argument("--check", action="store_true",
                   help="fail if the files would change; write nothing")
    p.set_defaults(func=cmd_generate)

    p = sub.add_parser("prepare", help="hash, screen and plan a new version")
    common(p, root=True)
    p.add_argument("record_id", help="manifest record id, e.g. monograph")
    p.add_argument("--file", action="append", default=[],
                   help="a release file; repeat for several")
    p.add_argument("--dir", type=Path, default=None,
                   help="take every file in this directory (hidden files, "
                        "README.md and RELEASE-NOTES.md excluded)")
    p.add_argument("--version", required=True,
                   help="version string Zenodo will carry")
    p.add_argument("--version-number", type=int, default=None,
                   help="default: the current version number plus one")
    p.add_argument("--date", default=datetime.date.today().isoformat(),
                   help="publication date YYYY-MM-DD (default: today)")
    p.add_argument("--title", default=None, help="default: the manifest title")
    p.add_argument("--summary", default=None,
                   help="landing-page summary (default: the manifest summary)")
    p.add_argument("--description", default=None,
                   help="Zenodo description; omitted, the record keeps its "
                        "existing description")
    p.add_argument("--pages", type=int, default=None)
    p.add_argument("--plan", type=Path, default=None,
                   help="also write the plan JSON to this file")
    p.add_argument("--write-manifest", action="store_true",
                   help="record a pending release in the manifest; the "
                        "current record never moves before Zenodo mints a DOI")
    p.set_defaults(func=cmd_prepare)

    p = sub.add_parser("publish",
                       help="deposit a prepared plan (dry-run by default)")
    common(p, root=True)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--publish", action="store_true",
                   help="actually deposit; still needs the token and author approval")
    p.add_argument("--i-have-author-approval", action="store_true",
                   help="the author has explicitly approved this exact release")
    p.add_argument("--draft-only", action="store_true",
                   help="create and fill the draft, then stop before publishing")
    p.add_argument("--write-manifest", action="store_true",
                   help="after a real publish, move the manifest to the new DOI")
    p.add_argument("--result", type=Path, default=None,
                   help="write the publish result JSON here")
    p.set_defaults(func=cmd_publish)

    p = sub.add_parser("links", help="check DOI and repository URLs resolve")
    common(p)
    p.set_defaults(func=cmd_links)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except NetworkError as exc:
        print(f"NETWORK: {exc}")
        return EXIT_NETWORK


if __name__ == "__main__":
    sys.exit(main())
