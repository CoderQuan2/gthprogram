<div align="center">

<img src="assets/hero.svg" alt="Geotopological Hydrodynamics — a superfluid-vacuum effective field theory of galactic dynamics, by T. Abram" width="100%">

[![Monograph DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.18103329.svg)](https://doi.org/10.5281/zenodo.18103329)
[![Paper 1 DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24958873.svg)](https://doi.org/10.5281/zenodo.24958873)
[![Paper 2 DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24958940.svg)](https://doi.org/10.5281/zenodo.24958940)
[![Master Equations DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25466662.svg)](https://doi.org/10.5281/zenodo.25466662)
[![Validate releases](https://github.com/CoderQuan2/gthprogram/actions/workflows/validate-releases.yml/badge.svg)](https://github.com/CoderQuan2/gthprogram/actions/workflows/validate-releases.yml)

**[Programme page](https://coderquan2.github.io/gthprogram/) ·
[Monograph](https://doi.org/10.5281/zenodo.25466651) ·
[Paper 1](https://doi.org/10.5281/zenodo.25212166) ·
[Paper 2](https://doi.org/10.5281/zenodo.25036327) ·
[Master Equations](https://doi.org/10.5281/zenodo.25466663) ·
[Audit suite](https://github.com/CoderQuan2/geotopologicalhydrodynamics-audit) ·
[SPARC benchmark](https://github.com/CoderQuan2/gth-sparc-benchmark)**

</div>

---

## What this is

**Geotopological Hydrodynamics** is a supersolid-substrate theory of galactic
dynamics and emergent spacetime, in which the vacuum is modelled as a
five-dimensional viscoelastic superfluid whose coarse-grained response
reproduces gravitational phenomena. It is an effective field theory of a
material substance — not of geometry, and not of a force law — developed from
its action principle through its galactic, cluster, lensing, and
compact-object sectors, with every quantitative claim stated at the strength
its computation supports.

The galactic sector is governed by a screening kernel fitted to the complete
SPARC rotation-curve catalogue. The monograph includes a complete audit of
the kernel's microscopic derivation: the exact variational potential the
kernel requires is identified in closed form, and all four local
field-theoretic routes by which the substrate action might generate it are
excluded by explicit computation, each on stated grounds. The kernel
accordingly stands as a **phenomenological constitutive closure** on the
momentum-balance law, and the single surviving interpretation — an entropic
mode-counting analogy outside local field theory — is recorded as a proposal
the theory does not adopt.

That is the standard of the whole programme: structure is derived where it
can be, scales are owned constitutive inputs with registered falsification
conditions, and what is not claimed is listed as explicitly as what is.
These works are presented for peer review.

<img src="assets/kernel-boost.svg" alt="The galactic kernel boost function, computed from its closed form" width="100%">

*The galactic kernel, computed from ν(y) = 0.5 + sqrt(0.25 + 1/y), where y is
acceleration in units of the crossover scale a₀. Above the scale, gravity is
Newtonian; far below it, the same visible mass pulls several times harder.
No data are plotted here — for the measured relation, see the SPARC figure
below.*

<img src="assets/figure-sparc-rar.png" alt="Figure 4.1 of the monograph: the SPARC radial acceleration relation and residuals" width="100%">

*Figure 4.1 of the monograph, unaltered. A: the empirical radial acceleration
relation across all 3,391 kinematic points of the 175-galaxy SPARC catalogue,
with the kernel (constant-scale fit, a₀ = 9.37×10⁻¹¹ m s⁻²) against the
Newtonian 1:1 line. B: log-acceleration residuals for the constant-scale
model versus the biharmonic nonlocal mediator **within the framework**
(internal ΔBIC = −144.63) — an internal framework comparison, not a comparison
against MOND or ΛCDM.*

## The works

This table is generated from [`releases.json`](releases.json), the release
manifest, and validated against the live Zenodo records on every push. If the
page and the record ever disagree, the build fails.

<!-- RELEASES:TABLE:START -->
| Record | Title | Current version | All versions | Published | Version | Pages |
|---|---|---|---|---|---|---|
| Monograph | Geotopological Hydrodynamics | [10.5281/zenodo.25466651](https://doi.org/10.5281/zenodo.25466651) | [10.5281/zenodo.18103329](https://doi.org/10.5281/zenodo.18103329) | 2026-12-20 | 45 | 107 |
| Paper 1 | A Ghost-Free Dilogarithm QUMOND and Biharmonic Viscoelastic Effective Field Theory for Galactic Dynamics: SPARC 175, Fast-Bar Retention, and Pre-Registered Euclid/Rubin Lensing Tests | [10.5281/zenodo.25212166](https://doi.org/10.5281/zenodo.25212166) | [10.5281/zenodo.24958873](https://doi.org/10.5281/zenodo.24958873) | 2026-12-14 | 5 | 3 |
| Paper 2 | Cubic Brazovskii Necessity, Onsager-Feynman Circulation Viscosity, and Self-Auditing Closure in a 5D Bosonic Supersolid Effective Field Theory | [10.5281/zenodo.25036327](https://doi.org/10.5281/zenodo.25036327) | [10.5281/zenodo.24958940](https://doi.org/10.5281/zenodo.24958940) | 2026-12-10 | 3 | 2 |
| Master Equations | Geotopological Hydrodynamics: Master Equations | [10.5281/zenodo.25466663](https://doi.org/10.5281/zenodo.25466663) | [10.5281/zenodo.25466662](https://doi.org/10.5281/zenodo.25466662) | 2026-12-21 | 1 | 25 |
<!-- RELEASES:TABLE:END -->

<img src="assets/program-map.svg" alt="The works and the code that checks them" width="100%">

*The works and the code that checks them. Every record, repository and
release links to the others; every new version ships as a GitHub release and
a new version on its Zenodo record.*

## Verify it yourself

Nothing here asks to be believed.

```bash
# The one-command audit suite — every load-bearing number re-derived in public
git clone https://github.com/CoderQuan2/geotopologicalhydrodynamics-audit
cd geotopologicalhydrodynamics-audit
pip install numpy scipy sympy
python3 run_all_audits.py
```

```bash
# The SPARC benchmark — every quoted statistic regenerated under both stated protocols
git clone https://github.com/CoderQuan2/gth-sparc-benchmark
```

```bash
# This repository — prove the public record matches Zenodo, live
python3 tools/gth_releases.py validate
```

If you find a mathematical error, a stability violation, or an empirical
contradiction in any module, [open an issue](https://github.com/CoderQuan2/geotopologicalhydrodynamics-audit/issues)
with a minimal reproducible script. Verified exclusions are entered in the
public record permanently, with credit. Two falsifiers are already registered
against 2026–2030 data. The theory intends to be tested, not admired.

## How the releases are controlled

This repository is the programme's release control plane. One manifest is the
source of truth; the landing page and this README are generated from it;
validation against the live Zenodo API runs on every push; and publishing is
a dry run by default, gated on the author's explicit approval.

<img src="assets/control-plane.svg" alt="The release control plane: one manifest, validated tooling, approval-gated publishing" width="100%">

*One manifest is the source of truth. The release tool validates, generates
and stages every public surface from it, and publishing is a dry run by
default — nothing goes live without the author's approval.*

| Piece | What it does |
|---|---|
| [`releases.json`](releases.json) | Every record, concept DOI, current version, file checksum, relation, and standing rule |
| [`tools/gth_releases.py`](tools/gth_releases.py) | `validate` against live Zenodo · `generate` the public surfaces · `prepare` a release · `publish` (dry run by default) · `links` |
| [Validation workflow](.github/workflows/validate-releases.yml) | Manifest versus live Zenodo, and generated surfaces in sync, on every push |
| [Release workflow](.github/workflows/zenodo-release.yml) | Manually dispatched, explicit inputs, author approval required for anything real |
| [`RELEASES.md`](RELEASES.md) | The runbook: manuscript ready to published, mirrored, and verified |

The standing rules, enforced by the tooling rather than promised in prose:

- The monograph is always a **version update** on its existing Zenodo record, never a new record.
- Everything stays **cross-linked** — records, repositories, and the landing page.
- Every new version ships **together**: a Zenodo version and a GitHub release.
- Publication decisions are **the author's alone**.
- **No number is invented** — DOIs, versions, dates, page counts, and hashes are verified against Zenodo or the deposited files.

## How to cite

Cite the version you used, or the concept DOI for the work as a whole.

```bibtex
@misc{abram_gth_monograph,
  author       = {Abram, T.},
  title        = {Geotopological Hydrodynamics},
  year         = {2026},
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.25466651},
  url          = {https://doi.org/10.5281/zenodo.25466651},
  note         = {All versions: 10.5281/zenodo.18103329}
}

@misc{abram_gth_paper1,
  author       = {Abram, T.},
  title        = {A Ghost-Free Dilogarithm QUMOND and Biharmonic Viscoelastic
                  Effective Field Theory for Galactic Dynamics: SPARC 175,
                  Fast-Bar Retention, and Pre-Registered Euclid/Rubin
                  Lensing Tests},
  year         = {2026},
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.25212166},
  url          = {https://doi.org/10.5281/zenodo.25212166}
}

@misc{abram_gth_paper2,
  author       = {Abram, T.},
  title        = {Cubic Brazovskii Necessity, Onsager-Feynman Circulation
                  Viscosity, and Self-Auditing Closure in a 5D Bosonic
                  Supersolid Effective Field Theory},
  year         = {2026},
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.25036327},
  url          = {https://doi.org/10.5281/zenodo.25036327}
}

@misc{abram_gth_master_equations,
  author       = {Abram, T.},
  title        = {Geotopological Hydrodynamics: Master Equations},
  year         = {2026},
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.25466663},
  url          = {https://doi.org/10.5281/zenodo.25466663},
  note         = {Supplement to the monograph}
}
```

## Standing, in plain sentences

- The kernel's exact variational potential and spectral form are identified; derivation from the current action is obstructed, and all four local field-theoretic routes are closed. One route survives only as a non-field-theoretic entropic analogy, recorded as an unadopted proposal.
- Paper 1's headline statistics reproduce exactly on real SPARC data under the stated protocol, and they are an internal framework comparison — not evidence against MOND or ΛCDM.
- The interaction chemical potential remains underdetermined by the equilibrium constraints; the phase-lock condition stands open, neither claimed nor abandoned.
- Absolute scales are owned constitutive inputs with registered falsification conditions.
- No microscopic derivation of the kernel within local field theory is claimed.

## Contact

**T. Abram** · Quanum Systems, Grand Blanc, Michigan · Electronic Math
Email: [tabram2000@proton.me](mailto:tabram2000@proton.me) ·
Scout Field Research & Operations Division, direct line: **(810) 676-3156**

Papers 1 and 2 and the Master Equations are published under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) on their Zenodo
records; the monograph record carries no license field. The code in this
repository may be read, run, and checked by anyone.

<div align="center">

*The theory intends to be tested, not admired.*

</div>
