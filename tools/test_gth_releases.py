#!/usr/bin/env python3
"""Offline tests for tools/gth_releases.py.

No network, no token, no Zenodo: live responses are mocked dictionaries in
the exact shape the public Zenodo API returned for the real records on
2026-12-21. Run from anywhere:

    python3 -m unittest discover -s tools -v
    python3 tools/test_gth_releases.py
"""

import copy
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest import mock

_spec = importlib.util.spec_from_file_location(
    "gth_releases", Path(__file__).with_name("gth_releases.py"))
gth = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gth)


def sample_manifest() -> dict:
    return {
        "schema_version": 1,
        "program": {
            "name": "Geotopological Hydrodynamics",
            "author": "T. Abram",
            "landing_page": "https://coderquan2.github.io/gthprogram/",
        },
        # The rules may name the book to ban it; that must never trip the ban.
        "rules": ["The book is not public and never enters this repository."],
        "records": [
            {
                "id": "monograph", "kind": "monograph", "label": "Monograph",
                "title": "Geotopological Hydrodynamics",
                "summary": "The full theory, including the complete audit "
                           "of the galactic kernel's microscopic derivation.",
                "concept_doi": "10.5281/zenodo.18103329",
                "concept_record_id": 18103329,
                "current": {
                    "doi": "10.5281/zenodo.25466651", "record_id": 25466651,
                    "version": None, "version_number": 45,
                    "publication_date": "2026-12-20", "pages": 107,
                    "files": [{"name": "Monograph.pdf", "size": 4294342,
                               "md5": "3991a72525005b495ed2722c9b8ae7da"}],
                },
                "previous_dois": ["10.5281/zenodo.25211337"],
                "relations": [],
                "version_policy": "version-update-only",
            },
            {
                "id": "master-equations", "kind": "supplement",
                "label": "Master Equations",
                "title": "Geotopological Hydrodynamics: Master Equations",
                "summary": "The single equation reference, supplement to "
                           "the monograph.",
                "concept_doi": "10.5281/zenodo.25466662",
                "concept_record_id": 25466662,
                "current": {
                    "doi": "10.5281/zenodo.25466663", "record_id": 25466663,
                    "version": None, "version_number": 1,
                    "publication_date": "2026-12-21", "pages": 25,
                    "files": [{"name": "Master-Equations.pdf", "size": 368795,
                               "md5": "99a270db12a5764a4dad014f53738cfe"}],
                },
                "previous_dois": [],
                "relations": [{"relation": "isSupplementTo",
                               "identifier": "10.5281/zenodo.18103329",
                               "scheme": "doi"}],
                "version_policy": "version-update",
            },
        ],
        "repositories": [{"name": "audit", "role": "verification suite",
                          "url": "https://github.com/CoderQuan2/geotopologicalhydrodynamics-audit"}],
    }


def live_record(record_id=25466651, doi="10.5281/zenodo.25466651",
                conceptdoi="10.5281/zenodo.18103329", conceptrecid=18103329,
                title="Geotopological Hydrodynamics", date="2026-12-20",
                files=None) -> dict:
    """The public /api/records/<id> shape, as verified live 2026-12-21."""
    if files is None:
        files = [{"id": "49a24bcc-e506-4f59-8ddd-63e977a91be8",
                  "key": "Monograph.pdf", "size": 4294342,
                  "checksum": "md5:3991a72525005b495ed2722c9b8ae7da",
                  "links": {"self": "https://zenodo.org/api/records/x/files/y/content"}}]
    return {
        "id": record_id, "doi": doi, "conceptdoi": conceptdoi,
        "conceptrecid": conceptrecid,
        "metadata": {"title": title, "publication_date": date,
                     "doi": doi, "access_right": "open"},
        "files": files,
        "links": {"latest": f"https://zenodo.org/api/records/{record_id}/versions/latest",
                  "versions": f"https://zenodo.org/api/records/{record_id}/versions"},
    }


class SchemaTests(unittest.TestCase):
    def test_sample_is_valid_and_rules_may_ban_the_book(self):
        errors, warnings = gth.validate_schema(sample_manifest())
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_monograph_must_be_version_update_only(self):
        m = sample_manifest()
        m["records"][0]["version_policy"] = "version-update"
        errors, _ = gth.validate_schema(m)
        self.assertTrue(any("version-update-only" in e for e in errors))

    def test_duplicate_ids_and_bad_dois(self):
        m = sample_manifest()
        m["records"][1]["id"] = "monograph"
        m["records"][0]["current"]["doi"] = "10.1234/not-zenodo"
        m["records"][0]["current"]["publication_date"] = "2026-02-30"
        errors, _ = gth.validate_schema(m)
        self.assertTrue(any("duplicate record id" in e for e in errors))
        self.assertTrue(any("well-formed" in e for e in errors))
        self.assertTrue(any("publication_date" in e for e in errors))

    def test_record_id_must_match_doi(self):
        m = sample_manifest()
        m["records"][0]["current"]["record_id"] = 111
        errors, _ = gth.validate_schema(m)
        self.assertTrue(any("does not match" in e for e in errors))

    def test_previous_doi_cannot_be_current_or_concept(self):
        m = sample_manifest()
        m["records"][0]["previous_dois"] = ["10.5281/zenodo.25466663",
                                            "10.5281/zenodo.18103329"]
        errors, _ = gth.validate_schema(m)
        self.assertEqual(len([e for e in errors if "previous DOI" in e]), 2)

    def test_null_version_and_pages_are_allowed(self):
        m = sample_manifest()
        m["records"][0]["current"].update(version=None, version_number=None,
                                           pages=None)
        errors, _ = gth.validate_schema(m)
        self.assertEqual(errors, [])


class BookBanTests(unittest.TestCase):
    def test_book_record_fails(self):
        m = sample_manifest()
        rec = copy.deepcopy(m["records"][1])
        rec.update(id="the-book", label="The Book", title="The Book")
        rec["concept_doi"] = "10.5281/zenodo.99999991"
        rec["concept_record_id"] = 99999991
        rec["current"].update(doi="10.5281/zenodo.99999992",
                              record_id=99999992)
        m["records"].append(rec)
        errors, _ = gth.validate_schema(m)
        self.assertTrue(any("not public" in e for e in errors))

    def test_book_file_fails(self):
        m = sample_manifest()
        m["records"][0]["current"]["files"][0]["name"] = "GTH-Book.pdf"
        errors, _ = gth.validate_schema(m)
        self.assertTrue(any("not public" in e for e in errors))

    def test_bookkeeping_does_not_trip_the_ban(self):
        m = sample_manifest()
        m["records"][0]["summary"] = "Parameter bookkeeping and closure."
        errors, _ = gth.validate_schema(m)
        self.assertEqual(errors, [])

    def test_prepare_screens_book_and_shorthand(self):
        for name in ("The-Book.pdf", "GTH5000-monograph.pdf",
                     "monograph-[F].pdf", "synapse-notes.pdf"):
            hard, _ = gth.screen_text("file name", name)
            self.assertTrue(hard, name)
        hard, _ = gth.screen_text(
            "summary", "A superfluid-vacuum effective field theory; the "
                       "mass fraction and the kernel closure are stated.")
        self.assertEqual(hard, [])


class DriftTests(unittest.TestCase):
    def setUp(self):
        self.rec = sample_manifest()["records"][0]

    def test_identical_record_has_no_drift(self):
        live = live_record()
        self.assertEqual(gth.compare_record(self.rec, live, live), [])

    def test_every_field_of_drift_is_named(self):
        live = live_record(
            doi="10.5281/zenodo.25466651", title="A Different Title",
            date="2026-12-19",
            files=[{"key": "Monograph.pdf", "size": 1,
                    "checksum": "md5:" + "0" * 32},
                   {"key": "Extra.pdf", "size": 5, "checksum": "md5:" + "1" * 32}])
        drift = gth.compare_record(self.rec, live, live)
        text = "\n".join(drift)
        for expected in ("title", "publication date", "size", "md5",
                         "Extra.pdf"):
            self.assertIn(expected, text)

    def test_no_longer_latest_is_drift(self):
        live = live_record()
        latest = live_record(record_id=26000000,
                             doi="10.5281/zenodo.26000000")
        drift = gth.compare_record(self.rec, live, latest)
        self.assertTrue(any("no longer the latest" in d for d in drift))

    def test_network_failure_is_not_drift(self):
        m = sample_manifest()
        with mock.patch.object(gth, "http_json",
                               side_effect=gth.NetworkError("down")):
            drift, network = gth.validate_live(m, "https://zenodo.org/api")
        self.assertEqual(drift, [])
        self.assertEqual(len(network), 2)

    def test_missing_record_is_drift(self):
        m = sample_manifest()
        with mock.patch.object(gth, "http_json",
                               side_effect=gth.ApiError(404, "u")):
            drift, network = gth.validate_live(m, "https://zenodo.org/api")
        self.assertEqual(network, [])
        self.assertTrue(all("404" in d for d in drift))


class GenerateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "index.html").write_text(
            '<div class="cards">\n'
            "      <!-- RELEASES:CARDS:START -->\n"
            '      <article class="card">stale</article>\n'
            "      <!-- RELEASES:CARDS:END -->\n"
            "</div>\n"
            '<a href="https://doi.org/10.5281/zenodo.25211337">old</a>\n',
            encoding="utf-8")
        (self.root / "README.md").write_text(
            "# The GTH Program\n\n"
            "Monograph: 10.5281/zenodo.25211337\n\n"
            "<!-- RELEASES:TABLE:START -->\n"
            "stale table\n"
            "<!-- RELEASES:TABLE:END -->\n\n"
            "Footer stays.\n", encoding="utf-8")
        self.manifest = sample_manifest()

    def tearDown(self):
        self.tmp.cleanup()

    def _generate(self):
        for path, (_, generated) in gth.generated_contents(
                self.manifest, self.root).items():
            path.write_text(generated, encoding="utf-8")

    def test_cards_table_and_previous_doi_replacement(self):
        self._generate()
        index = (self.root / "index.html").read_text()
        readme = (self.root / "README.md").read_text()
        self.assertIn('<span class="tag">Monograph</span>', index)
        self.assertIn('<span class="tag">Master Equations</span>', index)
        self.assertIn("Version 45 · 2026-12-20 · 107 pages", index)
        self.assertIn("all versions: doi.org/10.5281/zenodo.18103329", index)
        self.assertNotIn("25211337", index)
        self.assertNotIn("25211337", readme)
        self.assertIn("| Monograph | Geotopological Hydrodynamics | "
                      "[10.5281/zenodo.25466651]", readme)
        self.assertIn("Footer stays.", readme)
        self.assertNotIn("stale", index + readme)

    def test_generation_is_idempotent(self):
        self._generate()
        first = {p.name: p.read_text() for p in
                 (self.root / "index.html", self.root / "README.md")}
        contents = gth.generated_contents(self.manifest, self.root)
        for path, (original, generated) in contents.items():
            self.assertEqual(original, generated, path.name)
        self._generate()
        self.assertEqual(first, {p.name: p.read_text() for p in
                                 (self.root / "index.html",
                                  self.root / "README.md")})

    def test_old_working_version_label_is_not_republished(self):
        self.manifest["records"][0]["current"]["version"] = "sealed-clean"
        self.assertIn("Version 45", gth.render_cards(self.manifest))
        self.assertNotIn("sealed-clean", gth.render_cards(self.manifest))

    def test_missing_markers_fail_loud(self):
        (self.root / "index.html").write_text("<html></html>")
        with self.assertRaises(SystemExit) as ctx:
            gth.generated_contents(self.manifest, self.root)
        self.assertIn("RELEASES:CARDS:START", str(ctx.exception))


class PrepareAndPublishTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.manifest = sample_manifest()
        (self.root / "releases.json").write_text(json.dumps(self.manifest))
        self.pdf = self.root / "Geotopological-Hydrodynamics-Monograph.pdf"
        self.pdf.write_bytes(b"%PDF-1.7 test bytes\n" * 100)

    def tearDown(self):
        self.tmp.cleanup()

    def _plan(self, **kw):
        plan, hard, warn = gth.make_plan(
            self.manifest, "monograph", [self.pdf], version="2026.12.22",
            date="2026-12-22", pages=108, root=self.root, **kw)
        self.assertEqual(hard, [])
        return plan

    def test_plan_hashes_and_increments_version_number(self):
        plan = self._plan()
        data = self.pdf.read_bytes()
        self.assertEqual(plan["files"][0]["md5"], hashlib.md5(data).hexdigest())
        self.assertEqual(plan["files"][0]["sha256"],
                         hashlib.sha256(data).hexdigest())
        self.assertEqual(plan["files"][0]["size"], len(data))
        self.assertEqual(plan["version_number"], 46)
        self.assertEqual(plan["new_version_of"]["record_id"], 25466651)

    def test_changed_file_breaks_the_plan(self):
        plan = self._plan()
        self.pdf.write_bytes(b"different")
        self.assertTrue(gth.verify_plan_files(plan, self.root))

    def test_gates_each_missing_piece(self):
        self.assertEqual(gth.publish_gates("t", True, True), [])
        self.assertEqual(len(gth.publish_gates(None, True, True)), 1)
        self.assertEqual(len(gth.publish_gates("t", False, True)), 1)
        self.assertEqual(len(gth.publish_gates("t", True, False)), 1)
        self.assertEqual(len(gth.publish_gates(None, False, False)), 3)

    def _run_publish(self, argv, env):
        plan_path = self.root / "plan.json"
        plan_path.write_text(json.dumps(self._plan()))
        out = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=False), \
                mock.patch.object(gth, "http_json") as http_json, \
                mock.patch.object(gth, "http_request") as http_request, \
                redirect_stdout(out), redirect_stderr(out):
            if "ZENODO_TOKEN" not in env:
                os.environ.pop("ZENODO_TOKEN", None)
            code = gth.main(
                ["publish", "--manifest", str(self.root / "releases.json"),
                 "--plan", str(plan_path)] + argv)
        return code, out.getvalue(), http_json, http_request

    def test_dry_run_by_default_sends_nothing(self):
        code, out, http_json, http_request = self._run_publish([], {})
        self.assertEqual(code, 0)
        self.assertIn("DRY RUN", out)
        self.assertIn("never a new record", out)
        http_json.assert_not_called()
        http_request.assert_not_called()

    def test_publish_without_author_approval_is_still_a_dry_run(self):
        code, out, http_json, _ = self._run_publish(
            ["--publish"], {"ZENODO_TOKEN": "secret-token-value"})
        self.assertEqual(code, 0)
        self.assertIn("DRY RUN", out)
        self.assertIn("author", out)
        self.assertNotIn("secret-token-value", out)
        http_json.assert_not_called()

    def test_approval_without_token_is_still_a_dry_run(self):
        code, out, http_json, _ = self._run_publish(
            ["--publish", "--i-have-author-approval"], {})
        self.assertEqual(code, 0)
        self.assertIn("ZENODO_TOKEN is not set", out)
        http_json.assert_not_called()

    def test_stale_plan_is_refused(self):
        plan = self._plan()
        self.manifest["records"][0]["current"].update(
            doi="10.5281/zenodo.26000000", record_id=26000000)
        problems = gth.check_plan_against_manifest(plan, self.manifest)
        self.assertTrue(any("fresh plan" in p for p in problems))

    def test_apply_publish_moves_manifest_and_keeps_history(self):
        plan = self._plan()
        result = {"published": True, "doi": "10.5281/zenodo.26000000",
                  "record_id": 26000000}
        gth.apply_publish_to_manifest(self.manifest, plan, result)
        rec = self.manifest["records"][0]
        self.assertEqual(rec["current"]["doi"], "10.5281/zenodo.26000000")
        self.assertEqual(rec["previous_dois"][0], "10.5281/zenodo.25466651")
        self.assertEqual(rec["current"]["version_number"], 46)
        errors, _ = gth.validate_schema(self.manifest)
        self.assertEqual(errors, [])

    def test_relations_merge_strips_scheme_and_keeps_inherited(self):
        merged = gth._merged_relations(
            [{"relation": "isSupplementedBy",
              "identifier": "https://github.com/CoderQuan2/geotopologicalhydrodynamics-audit",
              "scheme": "url"}],
            [{"relation": "isSupplementedBy",
              "identifier": "https://github.com/CoderQuan2/geotopologicalhydrodynamics-audit",
              "scheme": "url"},
             {"relation": "isSupplementTo",
              "identifier": "10.5281/zenodo.18103329", "scheme": "doi"}])
        self.assertEqual(len(merged), 2)
        self.assertTrue(all("scheme" not in r for r in merged))


class DepositFlowTests(unittest.TestCase):
    """The authenticated flow against a scripted Zenodo, offline. This
    proves the call order and the guards, not Zenodo's draft shape."""

    def test_new_version_flow_and_drift_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "Monograph-new.pdf"
            pdf.write_bytes(b"%PDF new")
            manifest = sample_manifest()
            plan, hard, _ = gth.make_plan(
                manifest, "monograph", [pdf], version="2026.12.22",
                date="2026-12-22", root=root)
            self.assertEqual(hard, [])
            calls = []

            def fake_json(method, url, **kw):
                calls.append((method, url))
                if url.endswith("/versions/latest"):
                    return {"id": 25466651, "doi": "10.5281/zenodo.25466651"}
                if url.endswith("/actions/newversion"):
                    return {"id": 25466651, "links": {
                        "latest_draft": "https://zenodo.org/api/deposit/depositions/26000000"}}
                if method == "PUT" and "/api/files/" in url:
                    return {"key": "Monograph-new.pdf",
                            "checksum": "md5:" + plan["files"][0]["md5"]}
                if method == "PUT":
                    self.assertNotIn("doi", kw["json_body"]["metadata"])
                    self.assertEqual(kw["json_body"]["metadata"]["version"],
                                     "2026.12.22")
                    self.assertEqual(kw["json_body"]["metadata"]["description"],
                                     "kept as inherited")
                    return {}
                if url.endswith("/actions/publish"):
                    return {"doi": "10.5281/zenodo.26000000",
                            "record_id": 26000000,
                            "conceptdoi": "10.5281/zenodo.18103329"}
                if method == "GET" and url.endswith("/26000000"):
                    first = sum(1 for m, u in calls
                                if m == "GET" and u.endswith("/26000000")) == 1
                    return {
                        "id": 26000000,
                        "links": {"bucket": "https://zenodo.org/api/files/bucket-1"},
                        "metadata": {"upload_type": "publication",
                                     "publication_type": "preprint",
                                     "title": "old", "description": "kept as inherited",
                                     "doi": "10.5281/zenodo.25466651",
                                     "creators": [{"name": "Abram, T."}]},
                        "files": ([{"id": "old-file-id", "filename": "Monograph.pdf"}]
                                  if first else
                                  [{"id": "new-file-id", "filename": "Monograph-new.pdf"}]),
                    }
                raise AssertionError(f"unexpected call {method} {url}")

            with mock.patch.object(gth, "http_json", side_effect=fake_json), \
                    mock.patch.object(gth, "http_request",
                                      return_value=(204, b"", "")) as req:
                result = gth.deposit_new_version(
                    plan, root, "https://zenodo.org/api", "token")
            self.assertEqual(result["doi"], "10.5281/zenodo.26000000")
            self.assertIn(("DELETE",), [(c.args[0],) for c in req.call_args_list])
            methods = [m for m, _ in calls]
            self.assertEqual(methods[0], "GET")          # drift guard first
            self.assertTrue(any(u.endswith("/actions/newversion")
                                for _, u in calls))
            self.assertTrue(calls[-1][1].endswith("/actions/publish"))
            # No brand-new record was ever created.
            self.assertFalse(any(m == "POST" and u.endswith("/deposit/depositions")
                                 for m, u in calls))

            with mock.patch.object(
                    gth, "http_json",
                    return_value={"id": 999, "doi": "10.5281/zenodo.999"}):
                with self.assertRaises(SystemExit) as ctx:
                    gth.deposit_new_version(plan, root,
                                            "https://zenodo.org/api", "token")
            self.assertIn("drifted", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
