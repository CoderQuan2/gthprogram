#!/usr/bin/env python3
"""Canonical constants for Geotopological Hydrodynamics (T. Abram).

Single source for the programme's fixed numbers, following the conventions
of the Master Equations (version 2026.12.25): the proper-time fiber geometry
locked by the Newton matching condition, the calibrated constitutive anchors,
and the two distinct viscosity sectors.

Standings, stated plainly:
  * The fiber circumference and radius follow in closed form once the
    ultraviolet mass is fixed. The ultraviolet mass is fixed by the Newton
    matching condition: it is the value for which the weak-field coupling
    equals Newton's constant at sound speed equal to light speed. The match
    is a locking condition, not an independent prediction.
  * The bulk modulus, shear modulus, and Maxwell relaxation time are
    calibrated constitutive anchors. The relaxation time stands at the
    author's ruled value of 12.79 ms.
  * The Maxwell shear viscosity is the product of the shear modulus and the
    relaxation time. The quantum-fluid viscosity is a dissipation floor
    stated as a ratio to the number density times the reduced Planck
    constant; the ratio 0.559 exceeds the Onsager-Feynman bound 1/(4 pi).
"""

import math

HBAR = 1.054571817e-34
C = 299792458.0
G_N = 6.67430e-11
M_PL = math.sqrt(HBAR * C / G_N)
L_PL = math.sqrt(HBAR * G_N / (C ** 3))

# Proper-time fiber geometry, locked by the Newton matching condition
# G_eff = G_N at c_s = c (see the module docstring for the standing).
M_UV = math.sqrt(3.0 * math.pi / 4.0) * M_PL
L_TAU = HBAR / (M_UV * C)
R_TAU = L_TAU / (2.0 * math.pi)
G_EFF = (3.0 * math.pi * HBAR * C) / (4.0 * (M_UV ** 2))

# Calibrated constitutive anchors.
K_BULK = 1.5150e-10
G_SHEAR = 8.0797e-11
TAU_0 = 12.79e-3

# Viscosity sectors. The Maxwell shear viscosity governs bulk viscoelastic
# transport; the quantum-fluid floor bounds vortex-core dissipation.
ETA_MAXWELL = G_SHEAR * TAU_0
ETA_QF_RATIO = 0.559  # eta_qf / (n_0 * hbar)


def eta_qf(n_0: float) -> float:
    """Quantum-fluid viscosity floor for a substrate number density n_0."""
    return ETA_QF_RATIO * n_0 * HBAR


if __name__ == "__main__":
    assert math.isclose(G_EFF, G_N, rel_tol=1e-12)
    assert math.isclose(L_TAU, 2.0 * math.pi * R_TAU, rel_tol=1e-12)
    print(f"M_UV        = {M_UV:.4e} kg")
    print(f"L_TAU       = {L_TAU:.4e} m")
    print(f"R_TAU       = {R_TAU:.4e} m")
    print(f"G_EFF       = {G_EFF:.5e} (G_N = {G_N:.5e})")
    print(f"ETA_MAXWELL = {ETA_MAXWELL:.4e} Pa s")
    print(f"ETA_QF/(n_0 hbar) = {ETA_QF_RATIO} (> 1/(4 pi) = {1.0 / (4.0 * math.pi):.4f})")
    print("constants check: OK")
