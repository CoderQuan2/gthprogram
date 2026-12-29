/-!
# GTH/Audit.lean

Author: T. Abram
Authoritative Source: `Geotopological-Hydrodynamics-Monograph-2026-12-21.PDF` (108 pp.)

Imports every module in the GTH Lean 4 suite and prints the exact kernel
axiom footprint of every key theorem.

Expected CI axiom allowlist (verified by `scripts/verify_axioms.py`):
  `[propext, Classical.choice, Quot.sound]`
Zero `sorryAx`, zero custom `axiom` declarations permitted.
-/

import GTH.Potential.Convexity
import GTH.Variational.FaddeevBound
import GTH.Algebra.Invariants
import GTH.Topology.Helicity

-- 1. Potential / Convexity (Monograph Eqs. (2.4), (2.5), (2.7), (1.45)–(1.47) + structural extension)
#print axioms GTH.Potential.hasDerivAt_V_sub
#print axioms GTH.Potential.hasDerivAt_V_sub_deriv
#print axioms GTH.Potential.V_sub_deriv2_pos
#print axioms GTH.Potential.strictConvexOn_V_sub
#print axioms GTH.Potential.V_sub_eq_of_isMinOn
#print axioms GTH.Potential.hasDerivAt_V_mod
#print axioms GTH.Potential.hasDerivAt_V_mod_deriv
#print axioms GTH.Potential.discriminant_pos_of_V_mod_deriv2_neg
#print axioms GTH.Potential.V_mod_deriv2_nonneg_of_disc_nonpos
#print axioms GTH.Potential.two_phase_necessary_condition

-- 2. Variational / Faddeev Bound (Monograph §3.4.1, §3.3, Appendix E.2 & H.2)
#print axioms GTH.Variational.abs_H_scaled_rpow_three_fourths
#print axioms GTH.Variational.derrick_ratio_scaling
#print axioms GTH.Variational.derrick_obstruction
#print axioms GTH.Variational.trefoil_tube_strict_mono
#print axioms GTH.Variational.virial_am_gm_step
#print axioms GTH.Variational.virial_am_gm_attainment
#print axioms GTH.Variational.holder_conjugate_6_65
#print axioms GTH.Variational.interp_weights_L65
#print axioms GTH.Variational.vakulenko_kapitansky_bound

-- 3. Algebra / Invariants (Monograph §3.6.1, §7.2, §8.2, §8.7, §8.9.3–8.9.5, §9.3–9.4, Tables 3.2, 7.1, 9.1, 9.2, §10.12.8, App. B.1)
#print axioms GTH.Algebra.y_junction_balance
#print axioms GTH.Algebra.clifford_rank_reduction
#print axioms GTH.Algebra.jacobian_nullspace_e1_e2
#print axioms GTH.Algebra.shear_bulk_ratio_15_8
#print axioms GTH.Algebra.brazovskii_saturation_amplitude
#print axioms GTH.Algebra.gorkov_weight_ratio
#print axioms GTH.Algebra.fierz_gap_kernel_ratio_vector
#print axioms GTH.Algebra.fierz_gap_kernel_ratio_pseudoscalar
#print axioms GTH.Algebra.su3_adjoint_conformal_weight
#print axioms GTH.Algebra.doubled_framing_central_charge
#print axioms GTH.Algebra.spin_vorticity_scalar_leakage
#print axioms GTH.Algebra.weinberg_bare_from_moduli
#print axioms GTH.Algebra.tensor_to_scalar_algebraic
#print axioms GTH.Algebra.strong_coupling_algebraic
#print axioms GTH.Algebra.isotropic_young_modulus_ratio

-- 4. Topology / Helicity (Monograph §3.3 Eq. (3.4), Appendix H.2 Eq. (H.1))
#print axioms GTH.Topology.fluidHelicity_neg_neg
#print axioms GTH.Topology.fluidHelicity_smul
#print axioms GTH.Topology.twist_writhe_exchange
