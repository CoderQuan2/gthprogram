#!/usr/bin/env python3
"""Canonical constants for Geotopological Hydrodynamics (T. Abram).

Single source for the programme's fixed numbers, following the author's
canonical specification of 2026-12-25 and the conventions of the Master
Equations (version 2026.12.25).

Standings, stated plainly:
  * Compactification along the proper-time fiber fixes the circumference
    L_tau = 2 pi R_tau = hbar / (M_UV c). Exact matching of the weak-field
    coupling G_eff = 3 pi hbar c_s / (4 M_UV^2) to Newton's constant at
    c_s = c fixes M_UV = sqrt(3 pi / 4) M_Pl = 3.3408e-8 kg, giving
    L_tau = 1.0529e-35 m and R_tau = 1.6758e-36 m. These are derived
    effective scales of the fiber geometry.
  * The bulk modulus, shear modulus, and Maxwell relaxation time are
    calibrated constitutive anchors at z = 0. The relaxation time stands
    at the author's ruled value of 12.79 ms, with crossover frequency
    f_c = 1 / (2 pi tau_0) of about 12.44 Hz. The isotropic ratio
    K / G_shear is exactly 15/8.
  * The Maxwell shear viscosity is the product of the shear modulus and
    the relaxation time. The quantum-fluid viscosity is a dissipation
    floor stated as a ratio to the number density times the reduced
    Planck constant; the ratio 0.559 exceeds the Onsager-Feynman bound
    1/(4 pi).
  * The horizon boundary density scales linearly with the expansion
    rate, so the galactic acceleration scale scales as
    a_0(z) = a_0(0) H(z) / H_0, giving a_0(2) = 3.56e-10 m/s^2 for
    H(2)/H_0 = 2.9667 and a_0(0) = 1.20e-10 m/s^2.
"""

import math

HBAR = 1.054571817e-34
C = 299792458.0
G_N = 6.67430e-11
M_PL = math.sqrt(HBAR * C / G_N)
L_PL = math.sqrt(HBAR * G_N / (C ** 3))

# Fiber geometry and Newton matching (author's canonical specification,
# 2026-12-25): exact G_eff = G_N at c_s = c fixes M_UV.
M_UV = math.sqrt(3.0 * math.pi / 4.0) * M_PL
L_TAU = HBAR / (M_UV * C)
R_TAU = L_TAU / (2.0 * math.pi)
G_EFF = (3.0 * math.pi * HBAR * C) / (4.0 * (M_UV ** 2))

# Calibrated z = 0 viscoelastic moduli and crossover.
K_BULK = 1.5150e-10
G_SHEAR = 8.0797e-11
TAU_0 = 12.79e-3
F_CROSSOVER = 1.0 / (2.0 * math.pi * TAU_0)
ETA_MAXWELL = G_SHEAR * TAU_0

# Viscosity sectors. The Maxwell shear viscosity governs bulk viscoelastic
# transport; the quantum-fluid floor bounds vortex-core dissipation.
ETA_QF_RATIO = 0.559  # eta_qf / (n_0 * hbar)


def eta_qf(n_0: float) -> float:
    """Quantum-fluid viscosity floor for a substrate number density n_0."""
    return ETA_QF_RATIO * n_0 * HBAR


# High-redshift linear H(z) scaling check.
A0_0 = 1.20e-10
H2_OVER_H0 = 2.9667
A0_Z2 = A0_0 * H2_OVER_H0

if __name__ == "__main__":
    assert math.isclose(G_EFF, G_N, rel_tol=1e-12)
    assert math.isclose(L_TAU, 2.0 * math.pi * R_TAU, rel_tol=1e-12)
    assert math.isclose(K_BULK / G_SHEAR, 15.0 / 8.0, rel_tol=1e-4)
    assert math.isclose(A0_Z2, 3.56e-10, rel_tol=1e-3)
    print(f"M_UV        = {M_UV:.4e} kg")
    print(f"L_TAU       = {L_TAU:.4e} m")
    print(f"R_TAU       = {R_TAU:.4e} m")
    print(f"G_EFF       = {G_EFF:.5e} (G_N = {G_N:.5e})")
    print(f"F_CROSSOVER = {F_CROSSOVER:.2f} Hz")
    print(f"ETA_MAXWELL = {ETA_MAXWELL:.4e} Pa s")
    print(f"ETA_QF/(n_0 hbar) = {ETA_QF_RATIO} (> 1/(4 pi) = {1.0 / (4.0 * math.pi):.4f})")
    print(f"A0_Z2       = {A0_Z2:.4e} m/s^2")
    print("constants check: OK")
