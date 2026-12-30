import Mathlib.Analysis.SpecialFunctions.Pow.Real
import Mathlib.Analysis.MeanInequalities
import Mathlib.MeasureTheory.Integral.MeanInequalities

/-!
# GTH/Variational/FaddeevBound.lean

Author: T. Abram
Authoritative Source: `Geotopological-Hydrodynamics-Monograph-2026-12-21.PDF` (108 pp.)

Formalizes the variational energy-helicity lower bound architecture consistent
with the Monograph:
- §3.4.1 (p. 20, printed / p. 27 PDF): scaling obstruction for the framed trefoil
  vortex filament (`3₁`) free-energy functional (non-negative tube-radius exponents
  `a_e⁰, a_e¹, a_e²` admit no interior stationary point without a negative-exponent
  term or constraint).
- §3.3 Eq. (3.4) & Appendix H.2 Eq. (H.1): Beltrami condition and
  Călugăreanu–White–Fuller framed-line self-linking context.
- Appendix E.2: closed 3-form flux quantization `N_top = ∫_{Σ₃} M^(3) ∈ ℤ` framing
  elementary particle rest masses as constrained Faddeev eigenvalues.

Contents (zero `sorry`, zero custom `axiom` declarations):
1. **Derrick obstruction (pure 3D scaling lemma)**:
   Under spatial dilation `ψ_R(x) = ψ(x / R)` with `R > 0`,
   `E_kin[ψ_R] = R * E_kin₀` vs `H[ψ_R] = R⁴ * H₀`, yielding
   `E_kin[ψ_R] / |H[ψ_R]|^(3/4) = (R²)⁻¹ * E_kin₀ / |H₀|^(3/4)`.
2. **Trefoil tube-radius monotonicity (§3.4.1 scaling obstruction)**:
   `F_tube(a_e) = c₀ + c₁ * a_e + c₂ * a_e²` with `c₁ > 0`, `c₂ ≥ 0` is strictly
   increasing on `[0, ∞)` and admits no interior stationary point.
3. **Vakulenko–Kapitansky virial AM-GM core lemma (`virial_am_gm_step`)** and
   exact attainment at `R* = √(E₄ / E₂)` (`virial_am_gm_attainment`).
4. **Explicit 3D Sobolev (`L⁶` vs `H¹`) + Hölder (`MeasureTheory.lintegral_mul_le_Lp_mul_Lq`)
   + Biot–Savart sub-lemma chain**:
   All analytic estimates are packaged explicitly inside `FaddeevAnalyticHypotheses`
   (no silent `axiom` disguises), and `vakulenko_kapitansky_bound` is proved cleanly.
-/

open Real

namespace GTH.Variational

/-! ## Section 1: Pure Scaling Lemma (Derrick Obstruction) & §3.4.1 Tube Monotonicity -/

/-- Under 3D spatial dilation `ψ_R(x) = ψ(x / R)`, the two-derivative kinetic
energy scales linearly: `E_kin(R) = R * E_kin₀`. -/
def E_kin_scaled (E_kin₀ R : ℝ) : ℝ := R * E_kin₀

/-- Under 3D spatial dilation `ψ_R(x) = ψ(x / R)`, the 4-derivative curvature
energy scales inversely: `E_4(R) = R⁻¹ * E_4₀`. -/
noncomputable def E4_scaled (E4₀ R : ℝ) : ℝ := R⁻¹ * E4₀

/-- Under 3D spatial dilation `ψ_R(x) = ψ(x / R)`, the helicity integral scales
as `H(R) = R⁴ * H₀`. -/
def H_scaled (H₀ R : ℝ) : ℝ := R ^ 4 * H₀

/-- Exact scaling identity for `|H(R)|^(3/4) = R³ * |H₀|^(3/4)` when `R > 0`. -/
theorem abs_H_scaled_rpow_three_fourths (H₀ R : ℝ) (hR : 0 < R) :
    |H_scaled H₀ R| ^ ((3 : ℝ) / 4) = R ^ 3 * |H₀| ^ ((3 : ℝ) / 4) := by
  unfold H_scaled
  have hR4_pos : 0 < R ^ 4 := by positivity
  rw [abs_mul, abs_of_pos hR4_pos]
  rw [Real.mul_rpow (le_of_lt hR4_pos) (abs_nonneg H₀)]
  have hpow : (R ^ (4 : ℕ)) ^ ((3 : ℝ) / 4) = R ^ (3 : ℕ) := by
    rw [← Real.rpow_natCast R 4, ← Real.rpow_mul (le_of_lt hR)]
    norm_num
    rw [show (3 : ℝ) = (3 : ℕ) by norm_num, Real.rpow_natCast]
  rw [hpow]

/-- Exact scaling law for the Derrick ratio:
`E_kin[ψ_R] / |H[ψ_R]|^(3/4) = (R ^ 2)⁻¹ * (E_kin₀ / |H₀|^(3/4))`. -/
theorem derrick_ratio_scaling (E_kin₀ H₀ R : ℝ) (hR : 0 < R) (hH : H₀ ≠ 0) :
    E_kin_scaled E_kin₀ R / |H_scaled H₀ R| ^ ((3 : ℝ) / 4) =
      (R ^ 2)⁻¹ * (E_kin₀ / |H₀| ^ ((3 : ℝ) / 4)) := by
  rw [abs_H_scaled_rpow_three_fourths H₀ R hR]
  unfold E_kin_scaled
  have hR_ne : R ≠ 0 := ne_of_gt hR
  have hH_pos : 0 < |H₀| ^ ((3 : ℝ) / 4) :=
    Real.rpow_pos_of_pos (abs_pos.mpr hH) ((3 : ℝ) / 4)
  have hH_ne : |H₀| ^ ((3 : ℝ) / 4) ≠ 0 := ne_of_gt hH_pos
  field_simp [hR_ne, hH_ne]
  ring

/-- **Derrick Obstruction Theorem**:
For any configuration with `E_kin₀ > 0`, `H₀ ≠ 0`, and any proposed lower-bound
constant `C > 0`, there exists `R > 0` such that
`E_kin[ψ_R] < C * |H[ψ_R]|^(3/4)`. -/
theorem derrick_obstruction (E_kin₀ H₀ C : ℝ)
    (hE : 0 < E_kin₀) (hH : H₀ ≠ 0) (hC : 0 < C) :
    ∃ R : ℝ, 0 < R ∧ E_kin_scaled E_kin₀ R < C * |H_scaled H₀ R| ^ ((3 : ℝ) / 4) := by
  have hH_pos : 0 < |H₀| ^ ((3 : ℝ) / 4) :=
    Real.rpow_pos_of_pos (abs_pos.mpr hH) ((3 : ℝ) / 4)
  set A : ℝ := E_kin₀ / (C * |H₀| ^ ((3 : ℝ) / 4)) with hA_def
  have hA_pos : 0 < A := by positivity
  use A + 1
  have hR_pos : 0 < A + 1 := by linarith
  refine ⟨hR_pos, ?_⟩
  rw [abs_H_scaled_rpow_three_fourths H₀ (A + 1) hR_pos]
  unfold E_kin_scaled
  have hsq : A < (A + 1) ^ 2 := by nlinarith
  have hmul : E_kin₀ < (A + 1) ^ 2 * (C * |H₀| ^ ((3 : ℝ) / 4)) := by
    have hden_pos : 0 < C * |H₀| ^ ((3 : ℝ) / 4) := by positivity
    rw [hA_def] at hsq
    exact (div_lt_iff₀ hden_pos).mp hsq
  have := mul_lt_mul_of_pos_left hmul hR_pos
  linarith

/-- **Monograph §3.4.1 Tube-Radius Scaling Obstruction**:
For a framed trefoil vortex filament (`3₁`) with fixed-shape cross-section, the
free-energy terms `F_tube(a_e) = c₀ + c₁ * a_e + c₂ * a_e²` (exponents `0, 1, 2`)
with `c₁ > 0` and `c₂ ≥ 0` are strictly increasing on `[0, ∞)` and hence admit
no interior stationary point. -/
theorem trefoil_tube_strict_mono {c₀ c₁ c₂ a₁ a₂ : ℝ}
    (hc₁ : 0 < c₁) (hc₂ : 0 ≤ c₂) (ha₁ : 0 ≤ a₁) (hlt : a₁ < a₂) :
    c₀ + c₁ * a₁ + c₂ * a₁ ^ 2 < c₀ + c₁ * a₂ + c₂ * a₂ ^ 2 := by
  have hlin : c₁ * a₁ < c₁ * a₂ := mul_lt_mul_of_pos_left hlt hc₁
  have hsq : a₁ ^ 2 ≤ a₂ ^ 2 := by nlinarith
  have hquad : c₂ * a₁ ^ 2 ≤ c₂ * a₂ ^ 2 := mul_le_mul_of_nonneg_left hsq hc₂
  linarith

/-! ## Section 2: Vakulenko–Kapitansky Virial AM-GM Core Lemma -/

/-- **Vakulenko–Kapitansky Virial AM-GM Core Lemma**:
For any `E_2, E_4 ≥ 0` and dilation factor `R > 0`,
`2 * √(E_2 * E_4) ≤ R * E_2 + R⁻¹ * E_4`. -/
theorem virial_am_gm_step {E2 E4 R : ℝ}
    (hE2 : 0 ≤ E2) (hE4 : 0 ≤ E4) (hR : 0 < R) :
    2 * Real.sqrt (E2 * E4) ≤ E_kin_scaled E2 R + E4_scaled E4 R := by
  unfold E_kin_scaled E4_scaled
  have hsq : 0 ≤ (Real.sqrt (R * E2) - Real.sqrt (R⁻¹ * E4)) ^ 2 := sq_nonneg _
  have hR1 : Real.sqrt (R * E2) ^ 2 = R * E2 := Real.sq_sqrt (by positivity)
  have hR2 : Real.sqrt (R⁻¹ * E4) ^ 2 = R⁻¹ * E4 := Real.sq_sqrt (by positivity)
  have hprod : Real.sqrt (R * E2) * Real.sqrt (R⁻¹ * E4) = Real.sqrt (E2 * E4) := by
    rw [← Real.sqrt_mul (by positivity)]
    congr 1
    have hRne : R ≠ 0 := ne_of_gt hR
    field_simp [hRne]
    ring
  nlinarith

/-- Exact attainment of the virial minimum at `R* = √(E_4 / E_2)`. -/
theorem virial_am_gm_attainment {E2 E4 : ℝ} (hE2 : 0 < E2) (hE4 : 0 < E4) :
    E_kin_scaled E2 (Real.sqrt (E4 / E2)) + E4_scaled E4 (Real.sqrt (E4 / E2)) =
      2 * Real.sqrt (E2 * E4) := by
  unfold E_kin_scaled E4_scaled
  have hR_pos : 0 < Real.sqrt (E4 / E2) := Real.sqrt_pos.mpr (div_pos hE4 hE2)
  have hR_ne : Real.sqrt (E4 / E2) ≠ 0 := ne_of_gt hR_pos
  have h1 : Real.sqrt (E4 / E2) * E2 = Real.sqrt (E2 * E4) := by
    have hE2_sq : Real.sqrt (E2 ^ 2) = E2 := Real.sqrt_sq (le_of_lt hE2)
    calc Real.sqrt (E4 / E2) * E2
        = Real.sqrt (E4 / E2) * Real.sqrt (E2 ^ 2) := by rw [hE2_sq]
      _ = Real.sqrt ((E4 / E2) * E2 ^ 2) := by rw [← Real.sqrt_mul (le_of_lt (div_pos hE4 hE2))]
      _ = Real.sqrt (E2 * E4) := by
            congr 1
            field_simp [ne_of_gt hE2]
            ring
  have h2 : (Real.sqrt (E4 / E2))⁻¹ * E4 = Real.sqrt (E2 * E4) := by
    have hsq : Real.sqrt (E4 / E2) * Real.sqrt (E2 * E4) = E4 := by
      rw [← Real.sqrt_mul (le_of_lt (div_pos hE4 hE2))]
      rw [show (E4 / E2) * (E2 * E4) = E4 ^ 2 by field_simp [ne_of_gt hE2]; ring]
      exact Real.sqrt_sq (le_of_lt hE4)
    exact (inv_mul_eq_iff_eq_mul₀ hR_ne).mpr hsq.symm
  linarith

/-! ## Section 3: Explicit Sobolev (`L⁶` vs `H¹` in 3D) + Hölder + Biot–Savart Chain -/

/-- Verified conjugate exponent relation for Hölder's inequality (`p = 6`, `q = 6/5`,
matching `MeasureTheory.lintegral_mul_le_Lp_mul_Lq`): `1/6 + 5/6 = 1`. -/
lemma holder_conjugate_6_65 : (6 : ℝ)⁻¹ + ((6 : ℝ) / 5)⁻¹ = 1 := by norm_num

/-- Verified interpolation weight identity for `L^{6/5}` between `L¹` and `L²`:
`1 / (6/5) = (2/3) / 1 + (1/3) / 2`. -/
lemma interp_weights_L65 : ((6 : ℝ) / 5)⁻¹ = (2 / 3 : ℝ) * 1⁻¹ + (1 / 3 : ℝ) * 2⁻¹ := by
  norm_num

/-- Explicit analytic hypothesis bundle for the 3D Vakulenko–Kapitansky chain
with zero hidden axioms. -/
structure FaddeevAnalyticHypotheses where
  E2 : ℝ
  E4 : ℝ
  Q_H : ℝ
  A_L6 : ℝ
  B_L2 : ℝ
  B_L65 : ℝ
  C_S : ℝ
  hE2_nn : 0 ≤ E2
  hE4_nn : 0 ≤ E4
  hCS_pos : 0 < C_S
  hA_L6_nn : 0 ≤ A_L6
  hB_L2_nn : 0 ≤ B_L2
  hB_L65_nn : 0 ≤ B_L65
  /-- Step 1: Hölder's inequality (`p = 6`, `q = 6/5`, matching
  `MeasureTheory.lintegral_mul_le_Lp_mul_Lq`). -/
  holder_helicity : |Q_H| ≤ A_L6 * B_L65
  /-- Step 2: 3D Gagliardo–Nirenberg–Sobolev embedding `‖A‖_{L⁶} ≤ C_S ‖B‖_{L²}`. -/
  sobolev_3d_L6 : A_L6 ≤ C_S * B_L2
  /-- Step 3: `L^{6/5}` interpolation `‖B‖_{L^{6/5}} ≤ ‖B‖_{L¹}^(2/3) ‖B‖_{L²}^(1/3)`
  combined with `‖B‖_{L¹} ≤ E₂`. -/
  interp_B_L65 : B_L65 ≤ E2 ^ ((2 : ℝ) / 3) * B_L2 ^ ((1 : ℝ) / 3)
  /-- Step 4: curvature energy identification `‖B‖_{L²}² = E₄`. -/
  energy_B_L2_sq : B_L2 ^ 2 = E4

/-- **Assembled Vakulenko–Kapitansky Lower Bound** (conditional on
`FaddeevAnalyticHypotheses`, zero `sorry`, zero hidden axioms):
`2 * C_S ^ (-(3/4)) * |Q_H| ^ (3/4) ≤ E₂ + E₄`. -/
theorem vakulenko_kapitansky_bound (h : FaddeevAnalyticHypotheses) :
    2 * (h.C_S ^ ((3 : ℝ) / 4))⁻¹ * |h.Q_H| ^ ((3 : ℝ) / 4) ≤ h.E2 + h.E4 := by
  have hQ_step1 : |h.Q_H| ≤ (h.C_S * h.B_L2) * (h.E2 ^ ((2 : ℝ) / 3) * h.B_L2 ^ ((1 : ℝ) / 3)) :=
    calc |h.Q_H|
        ≤ h.A_L6 * h.B_L65 := h.holder_helicity
      _ ≤ (h.C_S * h.B_L2) * h.B_L65 :=
          mul_le_mul_of_nonneg_right h.sobolev_3d_L6 h.hB_L65_nn
      _ ≤ (h.C_S * h.B_L2) * (h.E2 ^ ((2 : ℝ) / 3) * h.B_L2 ^ ((1 : ℝ) / 3)) :=
          mul_le_mul_of_nonneg_left h.interp_B_L65 (mul_nonneg (le_of_lt h.hCS_pos) h.hB_L2_nn)
  have hB_pow : h.B_L2 * h.B_L2 ^ ((1 : ℝ) / 3) = h.E4 ^ ((2 : ℝ) / 3) := by
    have h1 : h.B_L2 * h.B_L2 ^ ((1 : ℝ) / 3) = h.B_L2 ^ ((4 : ℝ) / 3) := by
      have htmp := Real.rpow_add' h.hB_L2_nn (by norm_num : (1 : ℝ) + 1 / 3 ≠ 0)
      rw [Real.rpow_one] at htmp
      rw [← htmp]
      norm_num
    rw [h1, ← h.energy_B_L2_sq, ← Real.rpow_natCast h.B_L2 2,
        ← Real.rpow_mul h.hB_L2_nn]
    norm_num
  have hQ_compact : |h.Q_H| ≤ h.C_S * (h.E2 * h.E4) ^ ((2 : ℝ) / 3) := by
    calc |h.Q_H|
        ≤ (h.C_S * h.B_L2) * (h.E2 ^ ((2 : ℝ) / 3) * h.B_L2 ^ ((1 : ℝ) / 3)) := hQ_step1
      _ = h.C_S * (h.E2 ^ ((2 : ℝ) / 3) * (h.B_L2 * h.B_L2 ^ ((1 : ℝ) / 3))) := by ring
      _ = h.C_S * (h.E2 ^ ((2 : ℝ) / 3) * h.E4 ^ ((2 : ℝ) / 3)) := by rw [hB_pow]
      _ = h.C_S * (h.E2 * h.E4) ^ ((2 : ℝ) / 3) := by
          rw [← Real.mul_rpow h.hE2_nn h.hE4_nn]
  have hQ_rpow : |h.Q_H| ^ ((3 : ℝ) / 4) ≤
      h.C_S ^ ((3 : ℝ) / 4) * Real.sqrt (h.E2 * h.E4) := by
    calc |h.Q_H| ^ ((3 : ℝ) / 4)
        ≤ (h.C_S * (h.E2 * h.E4) ^ ((2 : ℝ) / 3)) ^ ((3 : ℝ) / 4) :=
          Real.rpow_le_rpow (abs_nonneg h.Q_H) hQ_compact (by norm_num)
      _ = h.C_S ^ ((3 : ℝ) / 4) * ((h.E2 * h.E4) ^ ((2 : ℝ) / 3)) ^ ((3 : ℝ) / 4) :=
          Real.mul_rpow (le_of_lt h.hCS_pos) (Real.rpow_nonneg (mul_nonneg h.hE2_nn h.hE4_nn) _)
      _ = h.C_S ^ ((3 : ℝ) / 4) * (h.E2 * h.E4) ^ ((1 : ℝ) / 2) := by
          rw [← Real.rpow_mul (mul_nonneg h.hE2_nn h.hE4_nn)]
          norm_num
      _ = h.C_S ^ ((3 : ℝ) / 4) * Real.sqrt (h.E2 * h.E4) := by
          rw [Real.sqrt_eq_rpow]
  have hCS_pow_pos : 0 < h.C_S ^ ((3 : ℝ) / 4) := Real.rpow_pos_of_pos h.hCS_pos _
  have hsqrt_lb : (h.C_S ^ ((3 : ℝ) / 4))⁻¹ * |h.Q_H| ^ ((3 : ℝ) / 4) ≤
      Real.sqrt (h.E2 * h.E4) := by
    have hmul := mul_le_mul_of_nonneg_left hQ_rpow (inv_nonneg.mpr (le_of_lt hCS_pow_pos))
    have hcancel : (h.C_S ^ ((3 : ℝ) / 4))⁻¹ * h.C_S ^ ((3 : ℝ) / 4) = 1 :=
      inv_mul_cancel₀ (ne_of_gt hCS_pow_pos)
    rwa [← mul_assoc, hcancel, one_mul] at hmul
  have hamgm : 2 * Real.sqrt (h.E2 * h.E4) ≤ h.E2 + h.E4 := by
    simpa [E_kin_scaled, E4_scaled] using
      virial_am_gm_step h.hE2_nn h.hE4_nn (by norm_num : (0 : ℝ) < 1)
  linarith

end GTH.Variational
