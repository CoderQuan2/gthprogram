# Releases: how this repository controls them

Geotopological Hydrodynamics, by T. Abram, is published on Zenodo and
mirrored on GitHub. From 2026-12-21 this repository is the control plane for
every release: one manifest says what the current records are, one tool
checks that statement against Zenodo itself, generates the public pages from
it, and deposits new versions. Nothing is kept current by hand-editing a DOI
into a page.

**Publication decisions are the author's alone.** The tooling can plan,
check, and deposit, but no deposit is published without T. Abram's explicit
approval of that exact release. The approval is a gate in the code and in the
workflow, not a custom.

## The pieces

| Piece | What it is |
|---|---|
| `releases.json` | The single source of truth: every public record, its concept DOI, current DOI, version, date, page count, files with sizes and MD5 hashes, previous DOIs, cross-links, and the connected repositories. |
| `tools/gth_releases.py` | The tool. Python 3 standard library only; no packages to install. |
| `tools/test_gth_releases.py` | Offline tests. No network, no token. |
| `.github/workflows/validate-releases.yml` | On every push and pull request: tests, manifest checks, live Zenodo comparison, generated-page check. |
| `.github/workflows/zenodo-release.yml` | Manual dispatch only. Deposits a new version, dry-run unless told otherwise twice. |
| `.github/workflows/release-mirror.yml` | On a `releases/*` tag: creates or updates the GitHub release from `releases/<name>/`. |
| `releases/incoming/<record-id>/` | Where release files are staged before a deposit. |
| `releases/<date>/` | A published mirror: the deposited files exactly, plus `RELEASE-NOTES.md`. |

The landing page and the README carry generated sections between markers.
Everything between the markers belongs to the manifest; editing it by hand
is undone by the next generation and caught by the check in continuous
integration.

```html
<!-- RELEASES:CARDS:START -->   ... record cards in index.html ...   <!-- RELEASES:CARDS:END -->
<!-- RELEASES:TABLE:START -->   ... releases table in README.md ... <!-- RELEASES:TABLE:END -->
```

## The rules the tooling enforces

- **The monograph is always a version update** on its existing Zenodo record,
  never a new record. Validation fails if its policy says anything else, and
  the publish path has no code that creates a brand-new record for any record
  in the manifest.
- **Everything stays cross-linked**: records, repositories, and the landing
  page link to each other, and a deposit carries the manifest's relations
  into Zenodo without dropping the ones already there.
- **A version ships together**: the Zenodo version and the GitHub release
  mirror are one act, in that order, the same day.
- **The book is not public.** It never enters this repository, any release,
  or Zenodo. Validation fails if a record or a file presents it, and the
  release screen fails on the word in a file name or a text input.
- **Mainstream scientific language** on every public surface. The screen
  rejects bracket standing tags and internal shorthand in file names,
  titles, summaries, and descriptions; standings are stated in plain
  sentences. The screen reads names and text inputs, not the inside of a
  PDF — the deposited files themselves are read by a human before approval.
- **No invented numbers.** DOIs come back from Zenodo, hashes are computed
  from the bytes and checked against what Zenodo returns, and a page count
  is entered from the deposited file or left blank.

## One-time setup: the Zenodo token

Reading Zenodo needs no credential, so validation already works. Depositing
needs a personal access token, and only the author can make one. This is the
single setup step:

1. Sign in at [zenodo.org](https://zenodo.org), open the account menu, then
   **Applications**, then **Personal access tokens**, then **New token**
   (<https://zenodo.org/account/settings/applications/tokens/new/>).
2. Name it for this repository, and give it exactly two scopes:
   **`deposit:write`** and **`deposit:actions`**. Nothing else.
3. Copy the token once, and put it straight into GitHub: this repository →
   **Settings** → **Secrets and variables** → **Actions** → **New repository
   secret**, named **`ZENODO_TOKEN`**.

The token is never pasted into a chat, a commit, an issue, or a workflow
file. GitHub shows it to nobody after it is saved, and the tool reads it only
from the environment and never prints it.

One distinction worth stating plainly: the saved Zenodo sign-in in secure
storage is a browser login, not an API token. It cannot deposit anything
through the API, and no tool here tries to turn it into one.

For a local deposit instead of the workflow, the same token goes in the
environment of that one shell — `ZENODO_TOKEN=... python3 tools/gth_releases.py
publish ...` — and nowhere on disk.

## Everyday commands

```bash
python3 tools/gth_releases.py validate            # manifest, then live Zenodo
python3 tools/gth_releases.py validate --offline  # manifest only
python3 tools/gth_releases.py generate            # rewrite cards and table
python3 tools/gth_releases.py generate --check    # fail if they would change
python3 tools/gth_releases.py links               # DOIs and repositories resolve
python3 tools/test_gth_releases.py                # offline tests
```

Exit codes are part of the contract: **0** success, **1** a real failure
(invalid manifest, drift, screening, generated files out of date), **2** a
usage error, **3** the network or Zenodo did not answer. Exit 3 means
*unverified*, not *wrong* — re-run it; never edit the manifest to make a
network failure go away.

What the live check compares, per record: current DOI, concept DOI and
concept record id, exact title, publication date, and every file's name,
size, and MD5 — plus whether the manifest record is still the latest version
of its concept, read from the `links.latest` Zenodo itself returns. Version
strings and page counts are not compared, because Zenodo's public record
does not reliably carry either; a comparison invented from absent fields
would be worse than none.

## Releasing a new version, step by step

1. **Finish and read the files.** The deposited PDF is the publication.
   Read it as a stranger would: mainstream language, standings in plain
   sentences, cross-links to the connected records, page count known.
2. **Check the ground.** `python3 tools/gth_releases.py validate` must pass.
   A release is never stacked on drift.
3. **Stage the files** under `releases/incoming/<record-id>/` — for example
   `releases/incoming/monograph/` — with public file names, and commit them.
   This repository is public: a staged file is visible from the moment it is
   pushed, before Zenodo sees it. Stage when the author is ready for the
   file to be seen, not before.
4. **Plan it and read the plan.**

   ```bash
   python3 tools/gth_releases.py prepare monograph \
       --dir releases/incoming/monograph \
       --version 2026.12.22 --date 2026-12-22 --pages 108 \
       --plan release-plan.json
   ```

   The plan names the record, the version it supersedes, every file with its
   size, MD5 and SHA-256, and the screening result. Screening failures stop
   here, loudly. `--title`, `--summary`, and `--description` override the
   manifest text for this version; without `--description` the record keeps
   its existing Zenodo description exactly. `--write-manifest` records a
   *pending* release in the manifest; the current record never moves before
   Zenodo has minted a DOI.
5. **Dry-run the publish.** This is the default, and it sends nothing:

   ```bash
   python3 tools/gth_releases.py publish --plan release-plan.json
   ```

   It re-checks the file hashes against the plan, refuses a plan prepared
   against a record that is no longer current, and prints the exact calls a
   real run would make.
6. **The author approves this exact release** — these files, this version,
   this date. Approval of the programme in general is not approval of a
   deposit.
7. **Deposit.** Preferred route: the **Zenodo release** workflow
   (Actions → Zenodo release → Run workflow), with the record, version,
   date and pages, `dry_run` set to false, and `author_approval` set to true.
   It validates against live Zenodo, prepares the plan from the committed
   incoming files, deposits, writes the new DOI into `releases.json`,
   regenerates the landing page and README, commits all three, and keeps the
   plan and result with the run. The equivalent local command is:

   ```bash
   ZENODO_TOKEN=... python3 tools/gth_releases.py publish \
       --plan release-plan.json --publish --i-have-author-approval \
       --write-manifest
   python3 tools/gth_releases.py generate
   ```

   All three gates are required — token, `--publish`,
   `--i-have-author-approval`. Missing any one, the tool prints what would
   happen and deposits nothing. `--draft-only` makes a real run stop at an
   unpublished draft, which is the right shape for the first deposit through
   this tooling: inspect the draft in the Zenodo interface, then run the
   release again; Zenodo keeps one unpublished new version at a time, so the
   second run fills that same draft and publishes it.
8. **Ship the GitHub mirror together with it.** Copy the deposited files,
   byte for byte, into `releases/<date>/`, write `RELEASE-NOTES.md` there —
   first heading is the release title, and the notes name the new DOI, the
   concept DOI, and the connected works — commit, and tag it:

   ```bash
   git tag releases/2026-12-22
   git push origin releases/2026-12-22
   ```

   The mirror workflow creates the GitHub release with the notes and the
   PDFs attached. It is idempotent: dispatching it again with the same tag,
   or moving the tag, updates the one release instead of making a second.
9. **Clear the staging directory** and close the loop:
   `python3 tools/gth_releases.py validate` and
   `python3 tools/gth_releases.py links` pass, the landing page shows the
   new DOI, and the audit repository's README and release notes point at it
   too. Cross-links are part of the release, not a later chore.

### What the deposit actually does on Zenodo

Zenodo runs on InvenioRDM, but the deposit API documented at
<https://developers.zenodo.org> is still the deposition API under
`/api/deposit/depositions`, and that is what this tool uses. In order: read
the latest version as a drift guard; `POST .../actions/newversion` on the
current record (the response is the original record; the draft is at
`links.latest_draft`); read the draft; delete the inherited files; upload
each planned file to the draft bucket and verify the MD5 Zenodo returns;
update the metadata — inherited metadata with title, version, date, and
cross-links replaced, the previous DOI removed, everything else kept;
confirm the draft holds exactly the planned files; `POST .../actions/publish`.

If anything surprises it along the way — a refused upload, a checksum that
does not match, metadata not in the documented form — it stops before
publishing and names the unpublished draft it left behind, so a human can
inspect or discard it in the Zenodo interface. It never guesses, and it never
retries a rate limit.

Two honest limits. The public response shapes were verified against the live
records on 2026-12-21, but the authenticated draft shape could not be
exercised without a token, so draft handling reads files defensively and the
first real run should be `--draft-only`. And Zenodo's sandbox
(`--api-base https://sandbox.zenodo.org/api`, with a separate sandbox token)
is useful for rehearsing the mechanics, but these records do not exist
there, so it cannot rehearse this exact deposit.

## When validation says drift

Read the report; it names every difference and which side says what.

- **Zenodo is ahead** — a version was published in the interface, or a
  deposit finished and the commit back did not. Bring `releases.json` to
  Zenodo: new DOI and record id, the old DOI moved to `previous_dois`, date,
  version number, page count from the deposited file, and the file names,
  sizes, and MD5 hashes from the public record
  (`https://zenodo.org/api/records/<id>`). Then `generate`, validate, and
  make sure the GitHub mirror exists for that version.
- **The manifest is ahead** — a DOI was written down that Zenodo never
  minted, or a plan was mistaken for a publication. The manifest goes back
  to the record Zenodo actually holds. A pending release belongs in
  `pending_release`, never in `current`.
- **A title or date differs** — one of them was edited in the Zenodo
  interface. Decide which is right; metadata on a published record can be
  corrected in the interface, and the manifest then follows.
- **A file hash differs** — stop and look. Either the manifest recorded the
  wrong bytes or the record was replaced. Do not paper over a hash.
- **Exit 3** — Zenodo did not answer. Nothing is known; re-run.

## Rollback, honestly

There is no rollback on Zenodo. A published version cannot be unpublished or
deleted through the API, its DOI is registered, and its files are fixed.
What exists instead:

- **Fix forward.** Publish a new version with the corrected files. The
  concept DOI keeps pointing at the latest, which is why every public link
  here carries both DOIs.
- **Correct the metadata** in the Zenodo interface when only the description,
  title, or cross-links are wrong; then bring the manifest to match.
- **Ask Zenodo support** in the rare case a record must be removed for legal
  or safety reasons. That is their decision, on their timetable.

The GitHub side is reversible — a release can be edited or deleted, a tag
moved — which is exactly why the order is Zenodo first, mirror second, and
why the dry run and the draft are worth the extra minute.

## The README standard for future releases

Every repository README in this programme is kept to the same standard, and
updating it is part of any release, not decoration afterwards:

- **A hero that says what this is** in the first screen: the programme name,
  the author, one plain sentence of what the theory is, and the way in —
  landing page, current records, verification suite. A reader who stops
  there still knows where they are.
- **Real badges only.** A badge reports a fact a machine checks — the
  validation workflow's own status, a DOI that resolves — or it does not
  appear. No decorative shields, no counts nobody can audit, no badge that
  would stay green while the thing it claims is broken.
- **The generated releases table**, between its markers, from
  `releases.json`. DOIs, versions, dates, and page counts in a README are
  never typed by hand.
- **How to cite**: the concept DOI for the work as a whole, the current
  version DOI for the exact bytes, author as T. Abram. Both, labelled, so a
  citation can be precise without going stale.
- **How to verify**: the one command that re-derives the numbers, what it
  needs, and what passing looks like — plus this repository's own check,
  `python3 tools/gth_releases.py validate`, for anyone who wants to confirm
  the page against Zenodo.
- **Genuine visuals only**: the real first page of the deposited document, a
  figure from the work itself, a diagram of the actual structure. No stock
  imagery, no generated picture standing in for a result, and every image
  still true after the release it ships with — a cover that shows last
  version's page count is drift with better lighting.
- **Mainstream language, plain standings, connected links** — the same rules
  as every other public surface, and the contact line kept current.

A release is finished when Zenodo, the manifest, the landing page, the
GitHub mirror, and the READMEs all tell the same story, and the validation
workflow is green because it checked.
