#!/usr/bin/env python3
"""
GTH Lean 4 Cloud Audit Report Renderer (Z Fold 7 Responsive Dark Mode).
Author: T. Abram
Authoritative source: Geotopological-Hydrodynamics-Monograph-2026-12-21.PDF

Responsive layout targets:
  - Samsung Galaxy Z Fold 7 outer cover (~360-420px): single-column card stack
  - Samsung Galaxy Z Fold 7 unfolded inner (~760-1000px): two-column grid

Strict honesty policy: NEVER fakes or mocks a pass. Missing logs or absent
`lake`/`lean` outputs are explicitly marked NOT RUN or FAILED.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import pathlib
import re

ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

SUITE_FILES = [
    "GTH/Potential/Convexity.lean",
    "GTH/Variational/FaddeevBound.lean",
    "GTH/Algebra/Invariants.lean",
    "GTH/Topology/Helicity.lean",
    "GTH/Audit.lean",
    "GTH.lean",
    "lakefile.toml",
    "scripts/verify_axioms.py",
]

LEAN_MODULES = [
    "GTH/Potential/Convexity.lean",
    "GTH/Variational/FaddeevBound.lean",
    "GTH/Algebra/Invariants.lean",
    "GTH/Topology/Helicity.lean",
]


def strip_lean_comments(src: str) -> str:
    out: list[str] = []
    i = 0
    n = len(src)
    depth = 0
    while i < n:
        if depth == 0 and src[i : i + 2] == "--":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if src[i : i + 2] == "/-":
            depth += 1
            i += 2
            continue
        if depth > 0 and src[i : i + 2] == "-/":
            depth -= 1
            i += 2
            continue
        if depth == 0:
            out.append(src[i])
        i += 1
    return "".join(out)


def read_text(path: pathlib.Path | None) -> tuple[bool, str]:
    if path is None or not path.exists():
        return False, ""
    return True, path.read_text(encoding="utf-8", errors="replace")


def parse_rc(raw: str | None) -> str:
    if raw is None:
        return "not_run"
    val = raw.strip().lower()
    if val in ("", "none", "null", "skipped", "not_run"):
        return "not_run"
    return val


def status_from_rc(rc: str, has_log: bool) -> str:
    if rc == "0":
        return "PASS"
    if rc in ("2", "not_run"):
        return "NOT RUN"
    return "FAILED" if (rc.isdigit() or has_log) else "NOT RUN"


def scan_modules(root: pathlib.Path) -> list[dict]:
    rows: list[dict] = []
    for rel in LEAN_MODULES:
        p = root / rel
        if not p.exists():
            rows.append(
                {
                    "path": rel,
                    "present": False,
                    "theorems": 0,
                    "theorem_names": [],
                    "sorry_count": 0,
                    "custom_axiom_count": 0,
                    "lines": 0,
                }
            )
            continue
        raw = p.read_text(encoding="utf-8", errors="replace")
        code = strip_lean_comments(raw)
        thm_names = re.findall(r"^\s*theorem\s+([A-Za-z0-9_']+)", code, re.MULTILINE)
        sorry_hits = len(re.findall(r"\b(?:sorry|admit)\b", code))
        axiom_hits = len(re.findall(r"^\s*axiom\s+", code, re.MULTILINE))
        rows.append(
            {
                "path": rel,
                "present": True,
                "theorems": len(thm_names),
                "theorem_names": thm_names,
                "sorry_count": sorry_hits,
                "custom_axiom_count": axiom_hits,
                "lines": raw.count("\n") + (1 if raw else 0),
            }
        )
    return rows


def parse_kernel_axioms(audit_text: str) -> list[dict]:
    pattern = re.compile(r"'([^']+)'\s+depends on axioms:\s*\[([^\]]*)\]")
    entries: list[dict] = []
    for m in pattern.finditer(audit_text):
        thm = m.group(1).strip()
        axioms = [a.strip() for a in m.group(2).split(",") if a.strip()]
        disallowed = [a for a in axioms if a not in ALLOWED_AXIOMS]
        has_sorry_ax = "sorryAx" in axioms
        entries.append(
            {
                "theorem": thm,
                "axioms": axioms,
                "disallowed": disallowed,
                "has_sorry_ax": has_sorry_ax,
                "status": "FAILED" if (disallowed or has_sorry_ax) else "PASS",
            }
        )
    return entries


def parse_verify_static_counts(verify_text: str) -> dict:
    files_m = re.search(r"\[STATIC\]\s+Files checked:\s*(\d+)", verify_text)
    thms_m = re.search(r"\[STATIC\]\s+Theorems declared:\s*(\d+)", verify_text)
    ax_m = re.search(r"\[STATIC\]\s+`#print axioms` entries:\s*(\d+)", verify_text)
    return {
        "files_checked": int(files_m.group(1)) if files_m else None,
        "theorems_declared": int(thms_m.group(1)) if thms_m else None,
        "print_axioms_entries": int(ax_m.group(1)) if ax_m else None,
        "static_pass": "[STATIC] PASS" in verify_text,
        "kernel_skipped": "[KERNEL] SKIPPED" in verify_text,
    }


def badge_class(status: str) -> str:
    if status == "PASS":
        return "badge-pass"
    if status == "FAILED":
        return "badge-fail"
    return "badge-warn"


def render_html(report: dict) -> str:
    esc = html.escape
    meta = report["meta"]
    gates = report["gates"]
    overall = report["overall_status"]
    modules = report["modules"]
    axiom_rows = report["kernel_axioms"]
    logs = report["logs"]

    mod_cards = []
    for m in modules:
        if not m["present"]:
            mod_cards.append(
                f"<div class='mod-card'>"
                f"<div class='mod-head'><span class='mono'>{esc(m['path'])}</span>"
                f"<span class='badge badge-fail'>MISSING</span></div>"
                f"<div class='mod-stats'>0 thms &middot; 0 sorry &middot; 0 custom ax</div></div>"
            )
            continue
        clean = m["sorry_count"] == 0 and m["custom_axiom_count"] == 0
        b_cls = "badge-pass" if clean else "badge-fail"
        b_txt = "CLEAN" if clean else "FLAGGED"
        mod_cards.append(
            f"<div class='mod-card'>"
            f"<div class='mod-head'><span class='mono wrap'>{esc(m['path'])}</span>"
            f"<span class='badge {b_cls}'>{b_txt}</span></div>"
            f"<div class='mod-stats'>{m['theorems']} theorems &middot; "
            f"{m['sorry_count']} sorry &middot; {m['custom_axiom_count']} custom axiom</div>"
            f"</div>"
        )

    if axiom_rows:
        ax_html_rows = []
        for a in axiom_rows:
            ax_str = ", ".join(a["axioms"]) if a["axioms"] else "(none — pure kernel term)"
            b_cls = badge_class(a["status"])
            ax_html_rows.append(
                f"<tr>"
                f"<td class='mono wrap'>{esc(a['theorem'])}</td>"
                f"<td class='mono wrap'>{esc(ax_str)}</td>"
                f"<td><span class='badge {b_cls}'>{esc(a['status'])}</span></td>"
                f"</tr>"
            )
        axioms_section = (
            "<div class='table-wrap'><table>"
            "<thead><tr><th>Theorem</th><th>Kernel Axioms</th><th>Gate</th></tr></thead>"
            f"<tbody>{''.join(ax_html_rows)}</tbody></table></div>"
        )
    else:
        axioms_section = (
            "<div class='empty-state'>"
            "<strong>NO KERNEL AXIOM OUTPUT RECORDED.</strong> "
            "Run <code>lake env lean GTH/Audit.lean</code> in GitHub Actions or a Lean 4 environment "
            "to populate verified <code>#print axioms</code> rows. No pass results are mocked."
            "</div>"
        )

    missing_files = report["missing_files"]
    missing_banner = ""
    if missing_files:
        items = ", ".join(f"<code>{esc(x)}</code>" for x in missing_files)
        missing_banner = (
            f"<div class='alert-fail'><strong>Missing suite files ({len(missing_files)}):</strong> {items}</div>"
        )

    run_link = (
        f"<a class='tap-btn' href='{esc(meta['run_url'])}' target='_blank' rel='noopener'>Open GitHub Run</a>"
        if meta.get("run_url")
        else ""
    )

    log_blocks = []
    for title, text in [
        ("Preflight File Check", logs["preflight"]),
        ("lake build", logs["lake_build"]),
        ("lake env lean GTH/Audit.lean", logs["audit_axioms"]),
        ("scripts/verify_axioms.py", logs["verify_axioms"]),
    ]:
        body = esc(text.strip()) if text.strip() else "(no output recorded — step not run or empty)"
        log_blocks.append(
            f"<details class='log-box'><summary>{esc(title)}</summary>"
            f"<pre>{body}</pre></details>"
        )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>GTH Lean 4 Cloud Audit — {esc(overall)}</title>
<style>
  :root {{
    --bg: #0a0e13;
    --card: #121821;
    --card-2: #18212e;
    --border: #263244;
    --text: #ecf2f8;
    --muted: #93a3b8;
    --pass: #22c55e;
    --pass-bg: rgba(34, 197, 94, 0.14);
    --fail: #ef4444;
    --fail-bg: rgba(239, 68, 68, 0.15);
    --warn: #f59e0b;
    --warn-bg: rgba(245, 158, 11, 0.16);
    --accent: #38bdf8;
  }}
  * {{ box-sizing: border-box; -webkit-tap-highlight-color: transparent; }}
  body {{
    margin: 0;
    padding: 12px;
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    line-height: 1.45;
  }}
  .wrap-page {{ max-width: 1000px; margin: 0 auto; }}
  header {{
    background: linear-gradient(155deg, #141c28, #0e141d);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 16px;
    margin-bottom: 12px;
  }}
  .top-row {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }}
  h1 {{ font-size: 1.2rem; margin: 0; letter-spacing: -0.01em; }}
  .sub {{ color: var(--muted); font-size: 0.84rem; margin-top: 8px; word-break: break-word; }}
  .tap-btn {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: 44px;
    padding: 0 16px;
    margin-top: 10px;
    border-radius: 10px;
    background: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.4);
    color: var(--accent);
    text-decoration: none;
    font-size: 0.86rem;
    font-weight: 600;
  }}
  .badge {{
    display: inline-block;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    white-space: nowrap;
  }}
  .badge-lg {{ font-size: 0.8rem; padding: 6px 13px; }}
  .badge-pass {{ background: var(--pass-bg); color: var(--pass); border: 1px solid rgba(34,197,94,0.35); }}
  .badge-fail {{ background: var(--fail-bg); color: var(--fail); border: 1px solid rgba(239,68,68,0.35); }}
  .badge-warn {{ background: var(--warn-bg); color: var(--warn); border: 1px solid rgba(245,158,11,0.35); }}
  .alert-fail {{
    background: var(--fail-bg);
    border: 1px solid rgba(239,68,68,0.4);
    color: #fecaca;
    padding: 12px 14px;
    border-radius: 12px;
    margin-bottom: 12px;
    font-size: 0.85rem;
  }}
  /* Z Fold 7 outer cover (~360-420px): single-column stack */
  .grid-2 {{
    display: grid;
    grid-template-columns: 1fr;
    gap: 10px;
    margin-bottom: 12px;
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: 1fr;
    gap: 10px;
    margin-bottom: 12px;
  }}
  /* Z Fold 7 unfolded inner (~760-1000px): clean 2-column grid */
  @media (min-width: 700px) {{
    body {{ padding: 20px; }}
    .grid-2 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }}
    .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }}
  }}
  .kpi {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    min-height: 58px;
  }}
  .kpi-label {{ color: var(--muted); font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.04em; }}
  .kpi-val {{ font-size: 1.1rem; font-weight: 700; }}
  section {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 14px;
    margin-bottom: 12px;
  }}
  h2 {{ font-size: 0.98rem; margin: 0 0 10px; }}
  .mod-card {{
    background: var(--card-2);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 12px;
  }}
  .mod-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 6px;
  }}
  .mod-stats {{ color: var(--muted); font-size: 0.8rem; }}
  .table-wrap {{ overflow-x: auto; -webkit-overflow-scrolling: touch; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.82rem; }}
  th, td {{
    text-align: left;
    padding: 10px 8px;
    border-bottom: 1px solid var(--border);
    vertical-align: top;
  }}
  th {{ color: var(--muted); font-weight: 600; font-size: 0.73rem; text-transform: uppercase; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.77rem; }}
  .wrap {{ word-break: break-word; }}
  .empty-state {{
    background: var(--warn-bg);
    border: 1px solid rgba(245,158,11,0.35);
    color: #fde68a;
    border-radius: 10px;
    padding: 12px;
    font-size: 0.84rem;
  }}
  .log-box {{
    background: var(--card-2);
    border: 1px solid var(--border);
    border-radius: 12px;
    margin-bottom: 10px;
    overflow: hidden;
  }}
  .log-box summary {{
    cursor: pointer;
    min-height: 48px;
    padding: 12px 14px;
    display: flex;
    align-items: center;
    font-weight: 600;
    font-size: 0.88rem;
    user-select: none;
  }}
  .log-box pre {{
    margin: 0;
    padding: 12px 14px;
    background: #070a0e;
    border-top: 1px solid var(--border);
    font-size: 0.73rem;
    overflow-x: auto;
    white-space: pre-wrap;
    word-break: break-word;
    color: #cbd5e1;
    max-height: 360px;
  }}
  footer {{
    color: var(--muted);
    font-size: 0.76rem;
    text-align: center;
    padding: 8px 0 20px;
  }}
</style>
</head>
<body>
<div class="wrap-page">
  <header>
    <div class="top-row">
      <h1>GTH Lean 4 Cloud Kernel Audit</h1>
      <span class="badge badge-lg {badge_class(overall)}">{esc(overall)}</span>
    </div>
    <div class="sub">
      Byline: <strong>T. Abram</strong> &middot; Source: <code>Geotopological-Hydrodynamics-Monograph-2026-12-21.PDF</code><br>
      Repo: <code>{esc(meta['repo'])}</code> &middot; Ref: <code>{esc(meta['ref'])}</code> &middot; SHA: <code>{esc(meta['sha'][:12])}</code> &middot; {esc(meta['generated_at'])}
    </div>
    {run_link}
  </header>

  {missing_banner}

  <div class="kpi-grid">
    <div class="kpi">
      <span class="kpi-label">lake build</span>
      <span class="badge {badge_class(gates['lake_build'])}">{esc(gates['lake_build'])}</span>
    </div>
    <div class="kpi">
      <span class="kpi-label">Kernel Axiom Audit</span>
      <span class="badge {badge_class(gates['lean_audit'])}">{esc(gates['lean_audit'])}</span>
    </div>
    <div class="kpi">
      <span class="kpi-label">verify_axioms.py</span>
      <span class="badge {badge_class(gates['verify_axioms'])}">{esc(gates['verify_axioms'])}</span>
    </div>
    <div class="kpi">
      <span class="kpi-label">Zero-Sorry Gate</span>
      <span class="badge {badge_class(gates['zero_sorry'])}">{esc(gates['zero_sorry'])}</span>
    </div>
  </div>

  <div class="kpi-grid">
    <div class="kpi">
      <span class="kpi-label">Theorems Scanned</span>
      <span class="kpi-val">{report['totals']['theorems_scanned']}</span>
    </div>
    <div class="kpi">
      <span class="kpi-label">Kernel Reports</span>
      <span class="kpi-val">{report['totals']['kernel_axiom_reports']}</span>
    </div>
    <div class="kpi">
      <span class="kpi-label">Disallowed Axioms</span>
      <span class="kpi-val">{report['totals']['disallowed_axioms']}</span>
    </div>
    <div class="kpi">
      <span class="kpi-label">sorry / admit Hits</span>
      <span class="kpi-val">{report['totals']['sorry_hits']}</span>
    </div>
  </div>

  <section>
    <h2>Per-Module Theorem &amp; Hygiene Summary</h2>
    <div class="grid-2">{''.join(mod_cards)}</div>
  </section>

  <section>
    <h2>Kernel <code>#print axioms</code> Report</h2>
    <div class="sub" style="margin:0 0 10px;">Allowed standard axioms: <code>propext</code>, <code>Classical.choice</code>, <code>Quot.sound</code>.</div>
    {axioms_section}
  </section>

  <section>
    <h2>Raw Command Logs</h2>
    {''.join(log_blocks)}
  </section>

  <footer>
    Strictly populated from real command outputs &middot; Author: T. Abram &middot;
    Single-source authority: <code>Geotopological-Hydrodynamics-Monograph-2026-12-21.PDF</code>
  </footer>
</div>
</body>
</html>
"""


def render_step_summary(report: dict) -> str:
    g = report["gates"]
    t = report["totals"]
    lines = [
        f"## GTH Lean 4 Cloud Audit — **{report['overall_status']}**",
        "",
        "Byline: `T. Abram` | Source: `Geotopological-Hydrodynamics-Monograph-2026-12-21.PDF`",
        f"Ref: `{report['meta']['ref']}` | SHA: `{report['meta']['sha'][:12]}`",
        "",
        "| Gate | Status |",
        "|---|---|",
        f"| `lake build` | **{g['lake_build']}** |",
        f"| `lake env lean GTH/Audit.lean` | **{g['lean_audit']}** |",
        f"| `scripts/verify_axioms.py` | **{g['verify_axioms']}** |",
        f"| Zero-`sorry` gate | **{g['zero_sorry']}** |",
        "",
        f"- **Theorems scanned**: {t['theorems_scanned']}",
        f"- **Kernel axiom reports parsed**: {t['kernel_axiom_reports']}",
        f"- **Disallowed axioms / `sorryAx`**: {t['disallowed_axioms']}",
        f"- **`sorry` / `admit` in code**: {t['sorry_hits']}",
        "",
        "| Module | Theorems | `sorry` | Custom `axiom` |",
        "|---|---:|---:|---:|",
    ]
    for m in report["modules"]:
        status = f"{m['theorems']}" if m["present"] else "MISSING"
        lines.append(
            f"| `{m['path']}` | {status} | {m['sorry_count']} | {m['custom_axiom_count']} |"
        )
    if report["missing_files"]:
        lines.extend(["", f"**Missing files**: {', '.join(f'`{f}`' for f in report['missing_files'])}"])
    if t["kernel_axiom_reports"] == 0:
        lines.extend(
            [
                "",
                "> **Note:** No `#print axioms` kernel output was present in this run. "
                "Do not treat static checks alone as a Lean 4 kernel proof.",
            ]
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Render GTH Lean 4 cloud audit report from real logs.")
    ap.add_argument("--root", default=".", help="GTH repository root directory")
    ap.add_argument("--reports-dir", default="reports", help="Output directory for HTML/JSON/MD reports")
    ap.add_argument("--repo", default="CoderQuan2/gthprogram")
    ap.add_argument("--ref", default="local")
    ap.add_argument("--sha", default="unknown")
    ap.add_argument("--run-url", default="")
    ap.add_argument("--preflight-log", default="reports/preflight.log")
    ap.add_argument("--lake-log", default="reports/lake_build.log")
    ap.add_argument("--audit-log", default="reports/audit_axioms.log")
    ap.add_argument("--verify-log", default="reports/verify_axioms.log")
    ap.add_argument("--lake-rc", default="not_run")
    ap.add_argument("--audit-rc", default="not_run")
    ap.add_argument("--verify-rc", default="not_run")
    args = ap.parse_args()

    root = pathlib.Path(args.root).resolve()
    out_dir = pathlib.Path(args.reports_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    has_pre, pre_log = read_text(pathlib.Path(args.preflight_log))
    has_lake, lake_log = read_text(pathlib.Path(args.lake_log))
    has_audit, audit_log = read_text(pathlib.Path(args.audit_log))
    has_verify, verify_log = read_text(pathlib.Path(args.verify_log))

    missing_files = [f for f in SUITE_FILES if not (root / f).exists()]
    modules = scan_modules(root)
    kernel_axioms = parse_kernel_axioms(audit_log)
    static_counts = parse_verify_static_counts(verify_log)

    lake_rc = parse_rc(args.lake_rc)
    audit_rc = parse_rc(args.audit_rc)
    verify_rc = parse_rc(args.verify_rc)

    lake_status = status_from_rc(lake_rc, has_lake and bool(lake_log.strip()))
    audit_status = status_from_rc(audit_rc, has_audit and bool(audit_log.strip()))
    verify_status = status_from_rc(verify_rc, has_verify and bool(verify_log.strip()))

    disallowed_count = sum(1 for a in kernel_axioms if a["disallowed"] or a["has_sorry_ax"])
    if audit_status == "PASS" and not kernel_axioms:
        audit_status = "FAILED"

    sorry_hits = sum(m["sorry_count"] for m in modules)
    custom_axiom_hits = sum(m["custom_axiom_count"] for m in modules)
    sorry_ax_hits = sum(1 for a in kernel_axioms if a["has_sorry_ax"])

    if sorry_hits > 0 or custom_axiom_hits > 0 or sorry_ax_hits > 0 or disallowed_count > 0:
        zero_sorry_status = "FAILED"
    elif lake_status == "PASS" and audit_status == "PASS" and kernel_axioms:
        zero_sorry_status = "PASS"
    else:
        zero_sorry_status = "NOT RUN"

    if (
        missing_files
        or lake_status == "FAILED"
        or audit_status == "FAILED"
        or verify_status == "FAILED"
        or zero_sorry_status == "FAILED"
    ):
        overall = "FAILED"
    elif (
        lake_status == "PASS"
        and audit_status == "PASS"
        and verify_status == "PASS"
        and zero_sorry_status == "PASS"
    ):
        overall = "PASS"
    else:
        overall = "NOT RUN"

    report = {
        "meta": {
            "author": "T. Abram",
            "source_authority": "Geotopological-Hydrodynamics-Monograph-2026-12-21.PDF",
            "repo": args.repo,
            "ref": args.ref,
            "sha": args.sha,
            "run_url": args.run_url,
            "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "allowed_axioms": sorted(ALLOWED_AXIOMS),
        },
        "overall_status": overall,
        "missing_files": missing_files,
        "gates": {
            "lake_build": lake_status,
            "lean_audit": audit_status,
            "verify_axioms": verify_status,
            "zero_sorry": zero_sorry_status,
        },
        "totals": {
            "theorems_scanned": sum(m["theorems"] for m in modules),
            "kernel_axiom_reports": len(kernel_axioms),
            "disallowed_axioms": disallowed_count,
            "sorry_hits": sorry_hits,
            "custom_axiom_hits": custom_axiom_hits,
            "static_verify": static_counts,
        },
        "modules": modules,
        "kernel_axioms": kernel_axioms,
        "logs": {
            "preflight": pre_log if has_pre else "",
            "lake_build": lake_log if has_lake else "",
            "audit_axioms": audit_log if has_audit else "",
            "verify_axioms": verify_log if has_verify else "",
        },
    }

    json_path = out_dir / "gth_lean_report.json"
    html_path = out_dir / "gth_lean_report.html"
    md_path = out_dir / "step_summary.md"

    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    html_path.write_text(render_html(report), encoding="utf-8")
    md_path.write_text(render_step_summary(report), encoding="utf-8")

    print(f"[REPORT] Overall: {overall}")
    print(f"[REPORT] Wrote: {html_path}")
    print(f"[REPORT] Wrote: {json_path}")
    print(f"[REPORT] Wrote: {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
