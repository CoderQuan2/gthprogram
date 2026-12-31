import Mathlib.Analysis.SpecialFunctions.Log.Deriv
import Mathlib.Analysis.Convex.SpecificFunctions.Basic
import Mathlib.Analysis.Calculus.LocalExtr.Basic

/-!
# GTH/Potential/Convexity.lean

Author: T. Abram
Authoritative Source: `Geotopological-Hydrodynamics-Monograph-2026-12-21.PDF` (108 pp.)

Formalizes real-analysis convexity, derivative, and curvature theorems on the
admissible sub-critical density domain `D(α, κ) = [0, 1 / (2 * α * κ))`:

1. **Canonical GTH Potential (from Monograph Eqs. (2.4), (2.5), (2.7), (1.45)–(1.47))**:
   - Eq. (2.4): `V_eff(|Ψ|²) = -μ² |Ψ|² + (λ / 2) |Ψ|⁴` (with `ρ = |Ψ|²`).
   - Eq. (2.5): `V_top(ρ) = λ_top [-ln(1 - 2ακρ) + ‖dM^(3)‖² / (2 M_0²)]`
     (evaluated on the flux-free slice `‖dM^(3)‖ = 0`).
   - Eq. (1.45)–(1.47): logarithmic barrier ceiling `ρ_max ≡ 1 / (2ακ) ≈ 9.901 × 10¹⁸ kg m⁻³`.
   - Eq. (2.7): exact FRG-preserved derivatives
       `∂_ρ V_top(ρ)  = (2 * α * κ * λ_top) / (1 - 2 * α * κ * ρ)`
       `∂²_ρ V_top(ρ) = (2 * α * κ)² * λ_top / (1 - 2 * α * κ * ρ)²`.
   - Proves `StrictConvexOn ℝ (Set.Ico 0 (1 / (2 * α * κ))) (V_sub μ2 lam lam_top α κ)`
     and global minimizer uniqueness (`V_sub_eq_of_isMinOn`).

2. **Structural Extension — Modified Two-Phase Double-Well + Log-Barrier (`V_mod`)**:
   - *Explicitly NOT part of the canonical Monograph text*; included as a
     structural extension for comparing double-well coexistence against the
     strictly convex canonical potential `V_sub`.
   - `V_mod(ρ) = (a/2)ρ² - (b/3)ρ³ + (c/4)ρ⁴ - λ_top * log(1 - 2ακρ)`.
   - Proves exact first/second derivatives, polynomial curvature completion-of-squares,
     necessary discriminant condition `b² - 3ac > 0` for any negative-curvature region
     (`discriminant_pos_of_V_mod_deriv2_neg`), convexity exclusion when `b² ≤ 3ac`
     (`V_mod_deriv2_nonneg_of_disc_nonpos`), and `two_phase_necessary_condition`.

Verification status: zero `sorry`, zero custom `axiom` declarations.
Requires local `lean` / `lake` kernel compilation against Mathlib4.
-/

open Real Set

namespace GTH.Potential

/-- Admissible sub-critical density domain `D(α, κ) = [0, 1 / (2 * α * κ))`
matching Monograph Eq. (1.47) and Eq. (6.7) (`Ξ(ρ) ≡ 2ακρ < 1`). -/
def densityDomain (α κ : ℝ) : Set ℝ := Set.Ico 0 (1 / (2 * α * κ))

/-- Open interior `D°(α, κ) = (0, 1 / (2 * α * κ))`. -/
def densityInterior (α κ : ℝ) : Set ℝ := Set.Ioo 0 (1 / (2 * α * κ))

/-- Positivity of the logarithmic barrier argument `1 - 2 * α * κ * ρ > 0`
for all `ρ < 1 / (2 * α * κ)` when `α > 0` and `κ > 0`. -/
lemma barrier_arg_pos {α κ ρ : ℝ} (hα : 0 < α) (hκ : 0 < κ) (hρ : ρ < 1 / (2 * α * κ)) :
    0 < 1 - 2 * α * κ * ρ := by
  have h2ακ : 0 < 2 * α * κ := by positivity
  have hmul : 2 * α * κ * ρ < 1 := by
    rwa [lt_div_iff₀' h2ακ] at hρ
  linarith

/-- Convexity of the admissible density domain `[0, 1 / (2 * α * κ))`. -/
lemma convex_densityDomain (α κ : ℝ) : Convex ℝ (densityDomain α κ) :=
  convex_Ico 0 (1 / (2 * α * κ))

/-! ## Section 1: Canonical GTH Potential `V_sub` (Monograph Eqs. (2.4), (2.5), (2.7)) -/

/-- Canonical GTH symmetry-breaking + logarithmic barrier potential on the
flux-free slice (`‖dM^(3)‖ = 0`):
`V_sub(ρ) = -μ² * ρ + (λ / 2) * ρ² - λ_top * log (1 - 2 * α * κ * ρ)`.
Matches Monograph Eq. (2.4) + Eq. (2.5). -/
noncomputable def V_sub (μ2 lam lam_top α κ ρ : ℝ) : ℝ :=
  -μ2 * ρ + (lam / 2) * ρ ^ 2 - lam_top * Real.log (1 - 2 * α * κ * ρ)

/-- Analytical first derivative of `V_sub`, combining `V_eff'` with Monograph Eq. (2.7)
`∂_ρ V_top = (2 * α * κ * λ_top) / (1 - 2 * α * κ * ρ)`. -/
noncomputable def V_sub_deriv (μ2 lam lam_top α κ ρ : ℝ) : ℝ :=
  -μ2 + lam * ρ + (2 * α * κ * lam_top) / (1 - 2 * α * κ * ρ)

/-- Analytical second derivative of `V_sub`, combining `V_eff''` with Monograph Eq. (2.7)
`∂²_ρ V_top = (2 * α * κ)² * λ_top / (1 - 2 * α * κ * ρ)²`. -/
noncomputable def V_sub_deriv2 (lam lam_top α κ ρ : ℝ) : ℝ :=
  lam + (2 * α * κ) ^ 2 * lam_top / (1 - 2 * α * κ * ρ) ^ 2

/-- Exact first derivative of `V_sub` at any `ρ < 1 / (2 * α * κ)`. -/
theorem hasDerivAt_V_sub (μ2 lam lam_top α κ ρ : ℝ)
    (hα : 0 < α) (hκ : 0 < κ) (hρ : ρ < 1 / (2 * α * κ)) :
    HasDerivAt (V_sub μ2 lam lam_top α κ) (V_sub_deriv μ2 lam lam_top α κ ρ) ρ := by
  have hpos : 0 < 1 - 2 * α * κ * ρ := barrier_arg_pos hα hκ hρ
  have hne : 1 - 2 * α * κ * ρ ≠ 0 := ne_of_gt hpos
  have hlin : HasDerivAt (fun x => -μ2 * x) (-μ2) ρ := by
    simpa using (hasDerivAt_id ρ).const_mul (-μ2)
  have hquad : HasDerivAt (fun x => (lam / 2) * x ^ 2) (lam * ρ) ρ := by
    convert (hasDerivAt_pow 2 ρ).const_mul (lam / 2) using 1
    ring
  have hinner : HasDerivAt (fun x => 1 - 2 * α * κ * x) (-(2 * α * κ)) ρ := by
    have h1 : HasDerivAt (fun x => (1 : ℝ) - (2 * α * κ) * x) (0 - (2 * α * κ) * 1) ρ :=
      (hasDerivAt_const ρ (1 : ℝ)).sub ((hasDerivAt_id ρ).const_mul (2 * α * κ))
    convert h1 using 1
    ring
  have hlog : HasDerivAt (fun x => lam_top * Real.log (1 - 2 * α * κ * x))
      (lam_top * (-(2 * α * κ) / (1 - 2 * α * κ * ρ))) ρ :=
    (hinner.log hne).const_mul lam_top
  convert (hlin.add hquad).sub hlog using 1
  unfold V_sub_deriv
  ring

/-- Exact second derivative of `V_sub` at any `ρ < 1 / (2 * α * κ)`,
recovering Monograph Eq. (2.7) identically. -/
theorem hasDerivAt_V_sub_deriv (μ2 lam lam_top α κ ρ : ℝ)
    (hα : 0 < α) (hκ : 0 < κ) (hρ : ρ < 1 / (2 * α * κ)) :
    HasDerivAt (V_sub_deriv μ2 lam lam_top α κ) (V_sub_deriv2 lam lam_top α κ ρ) ρ := by
  have hpos : 0 < 1 - 2 * α * κ * ρ := barrier_arg_pos hα hκ hρ
  have hne : 1 - 2 * α * κ * ρ ≠ 0 := ne_of_gt hpos
  have hlin : HasDerivAt (fun x => -μ2 + lam * x) lam ρ := by
    convert (hasDerivAt_const ρ (-μ2)).add ((hasDerivAt_id ρ).const_mul lam) using 1
    ring
  have hinner : HasDerivAt (fun x => 1 - 2 * α * κ * x) (-(2 * α * κ)) ρ := by
    have h1 : HasDerivAt (fun x => (1 : ℝ) - (2 * α * κ) * x) (0 - (2 * α * κ) * 1) ρ :=
      (hasDerivAt_const ρ (1 : ℝ)).sub ((hasDerivAt_id ρ).const_mul (2 * α * κ))
    convert h1 using 1
    ring
  have hfrac : HasDerivAt (fun x => (2 * α * κ * lam_top) / (1 - 2 * α * κ * x))
      ((0 * (1 - 2 * α * κ * ρ) - (2 * α * κ * lam_top) * (-(2 * α * κ))) /
        (1 - 2 * α * κ * ρ) ^ 2) ρ :=
    (hasDerivAt_const ρ (2 * α * κ * lam_top)).div hinner hne
  convert hlin.add hfrac using 1
  unfold V_sub_deriv2
  ring

/-- `V_sub''(ρ) > 0` everywhere on `[0, 1 / (2 * α * κ))` for `lam > 0`,
`lam_top ≥ 0`, `α > 0`, `κ > 0` (confirming Monograph Fig. 2.1 / Eq. (2.7)). -/
theorem V_sub_deriv2_pos {lam lam_top α κ ρ : ℝ}
    (hlam : 0 < lam) (hlam_top : 0 ≤ lam_top) (hα : 0 < α) (hκ : 0 < κ)
    (hρ : ρ < 1 / (2 * α * κ)) :
    0 < V_sub_deriv2 lam lam_top α κ ρ := by
  unfold V_sub_deriv2
  have hpos : 0 < 1 - 2 * α * κ * ρ := barrier_arg_pos hα hκ hρ
  have hbar : 0 ≤ (2 * α * κ) ^ 2 * lam_top / (1 - 2 * α * κ * ρ) ^ 2 := by
    positivity
  linarith

/-- Helper: quadratic Ginzburg-Landau part `ρ ↦ -μ² * ρ + (λ / 2) * ρ²`
(Monograph Eq. (2.4)) is strictly convex on `ℝ` whenever `λ > 0`. -/
lemma strictConvexOn_quad_part (μ2 lam : ℝ) (hlam : 0 < lam) :
    StrictConvexOn ℝ (Set.univ : Set ℝ) (fun ρ => -μ2 * ρ + (lam / 2) * ρ ^ 2) := by
  refine ⟨convex_univ, ?_⟩
  intro x _ y _ hxy a b ha hb hab
  have hdiff_pos : 0 < (x - y) ^ 2 := sq_pos_of_ne_zero (sub_ne_zero.mpr hxy)
  simp only [smul_eq_mul]
  have hident :
      a * (-μ2 * x + lam / 2 * x ^ 2) + b * (-μ2 * y + lam / 2 * y ^ 2) -
        (-μ2 * (a * x + b * y) + lam / 2 * (a * x + b * y) ^ 2) =
      (lam / 2) * a * b * (x - y) ^ 2 := by
    rw [show b = 1 - a by linarith]
    ring
  have hpos : 0 < (lam / 2) * a * b * (x - y) ^ 2 := by positivity
  linarith

/-- Helper: logarithmic barrier `ρ ↦ -λ_top * log(1 - 2 * α * κ * ρ)`
(Monograph Eq. (2.5)) is convex on `[0, 1 / (2 * α * κ))`. -/
lemma convexOn_log_barrier (lam_top α κ : ℝ) (hlam_top : 0 ≤ lam_top) (hα : 0 < α) (hκ : 0 < κ) :
    ConvexOn ℝ (densityDomain α κ) (fun ρ => -lam_top * Real.log (1 - 2 * α * κ * ρ)) := by
  refine ⟨convex_densityDomain α κ, ?_⟩
  intro x hx y hy a b ha hb hab
  have hpx : 0 < 1 - 2 * α * κ * x := barrier_arg_pos hα hκ hx.2
  have hpy : 0 < 1 - 2 * α * κ * y := barrier_arg_pos hα hκ hy.2
  have hlog_ineq :
      a * Real.log (1 - 2 * α * κ * x) + b * Real.log (1 - 2 * α * κ * y) ≤
      Real.log (a * (1 - 2 * α * κ * x) + b * (1 - 2 * α * κ * y)) :=
    strictConcaveOn_log_Ioi.concaveOn.2 hpx hpy ha hb hab
  have haff :
      a * (1 - 2 * α * κ * x) + b * (1 - 2 * α * κ * y) = 1 - 2 * α * κ * (a * x + b * y) := by
    calc a * (1 - 2 * α * κ * x) + b * (1 - 2 * α * κ * y)
        = (a + b) - 2 * α * κ * (a * x + b * y) := by ring
      _ = 1 - 2 * α * κ * (a * x + b * y) := by rw [hab]
  rw [haff] at hlog_ineq
  simp only [smul_eq_mul]
  nlinarith

/-- **Main Theorem (Canonical GTH Strict Convexity)**:
For `λ > 0`, `λ_top ≥ 0`, `α > 0`, `κ > 0`, `V_sub` is strictly convex on the
entire half-open physical density domain `[0, 1 / (2 * α * κ))`. -/
theorem strictConvexOn_V_sub (μ2 lam lam_top α κ : ℝ)
    (hlam : 0 < lam) (hlam_top : 0 ≤ lam_top) (hα : 0 < α) (hκ : 0 < κ) :
    StrictConvexOn ℝ (densityDomain α κ) (V_sub μ2 lam lam_top α κ) := by
  have hq : StrictConvexOn ℝ (densityDomain α κ) (fun ρ => -μ2 * ρ + (lam / 2) * ρ ^ 2) :=
    (strictConvexOn_quad_part μ2 lam hlam).subset (Set.subset_univ _) (convex_densityDomain α κ)
  have hb : ConvexOn ℝ (densityDomain α κ) (fun ρ => -lam_top * Real.log (1 - 2 * α * κ * ρ)) :=
    convexOn_log_barrier lam_top α κ hlam_top hα hκ
  have hsum : StrictConvexOn ℝ (densityDomain α κ)
      (fun ρ => (-μ2 * ρ + (lam / 2) * ρ ^ 2) + (-lam_top * Real.log (1 - 2 * α * κ * ρ))) :=
    hq.add_convexOn hb
  convert hsum using 1
  ext ρ
  unfold V_sub
  ring

/-- **Uniqueness of Global Minimizer for `V_sub`**:
Any two global minimizers of `V_sub` on `[0, 1 / (2 * α * κ))` coincide. -/
theorem V_sub_eq_of_isMinOn (μ2 lam lam_top α κ ρ₁ ρ₂ : ℝ)
    (hlam : 0 < lam) (hlam_top : 0 ≤ lam_top) (hα : 0 < α) (hκ : 0 < κ)
    (hρ₁ : ρ₁ ∈ densityDomain α κ) (hρ₂ : ρ₂ ∈ densityDomain α κ)
    (hmin₁ : IsMinOn (V_sub μ2 lam lam_top α κ) (densityDomain α κ) ρ₁)
    (hmin₂ : IsMinOn (V_sub μ2 lam lam_top α κ) (densityDomain α κ) ρ₂) :
    ρ₁ = ρ₂ := by
  by_contra hne
  have hsc := strictConvexOn_V_sub μ2 lam lam_top α κ hlam hlam_top hα hκ
  have hmid_mem : (1 / 2 : ℝ) • ρ₁ + (1 / 2 : ℝ) • ρ₂ ∈ densityDomain α κ :=
    (convex_densityDomain α κ) hρ₁ hρ₂ (by norm_num) (by norm_num) (by norm_num)
  have hlt := hsc.2 hρ₁ hρ₂ hne (by norm_num : (0 : ℝ) < 1 / 2)
    (by norm_num : (0 : ℝ) < 1 / 2) (by norm_num : (1 / 2 : ℝ) + 1 / 2 = 1)
  have hle1 : V_sub μ2 lam lam_top α κ ρ₁ ≤
      V_sub μ2 lam lam_top α κ ((1 / 2 : ℝ) • ρ₁ + (1 / 2 : ℝ) • ρ₂) :=
    hmin₁ hmid_mem
  have heq_val : V_sub μ2 lam lam_top α κ ρ₁ = V_sub μ2 lam lam_top α κ ρ₂ :=
    le_antisymm (hmin₁ hρ₂) (hmin₂ hρ₁)
  simp only [smul_eq_mul] at hlt hle1
  linarith

/-! ## Section 2: Structural Extension — Modified Two-Phase Double-Well `V_mod`

**Status:** Structural extension (not present in the canonical Monograph text
`Geotopological-Hydrodynamics-Monograph-2026-12-21.PDF`). Kept cleanly separated
from the canonical Eq. (2.4)–(2.5) potential `V_sub`. -/

/-- Structural extension: modified two-phase double-well + logarithmic barrier potential:
`V_mod(ρ) = (a/2)ρ² - (b/3)ρ³ + (c/4)ρ⁴ - λ_top * log(1 - 2 * α * κ * ρ)`. -/
noncomputable def V_mod (a b c lam_top α κ ρ : ℝ) : ℝ :=
  (a / 2) * ρ ^ 2 - (b / 3) * ρ ^ 3 + (c / 4) * ρ ^ 4 - lam_top * Real.log (1 - 2 * α * κ * ρ)

/-- Analytical first derivative of `V_mod`. -/
noncomputable def V_mod_deriv (a b c lam_top α κ ρ : ℝ) : ℝ :=
  a * ρ - b * ρ ^ 2 + c * ρ ^ 3 + (2 * α * κ * lam_top) / (1 - 2 * α * κ * ρ)

/-- Analytical second derivative of `V_mod`. -/
noncomputable def V_mod_deriv2 (a b c lam_top α κ ρ : ℝ) : ℝ :=
  a - 2 * b * ρ + 3 * c * ρ ^ 2 + (2 * α * κ) ^ 2 * lam_top / (1 - 2 * α * κ * ρ) ^ 2

/-- Polynomial curvature discriminant `Δ₂ = b² - 3 * a * c` of
`P''(ρ) = 3 * c * ρ² - 2 * b * ρ + a`. -/
def curvatureDiscriminant (a b c : ℝ) : ℝ := b ^ 2 - 3 * a * c

/-- Exact first derivative of `V_mod` at any `ρ < 1 / (2 * α * κ)`. -/
theorem hasDerivAt_V_mod (a b c lam_top α κ ρ : ℝ)
    (hα : 0 < α) (hκ : 0 < κ) (hρ : ρ < 1 / (2 * α * κ)) :
    HasDerivAt (V_mod a b c lam_top α κ) (V_mod_deriv a b c lam_top α κ ρ) ρ := by
  have hpos : 0 < 1 - 2 * α * κ * ρ := barrier_arg_pos hα hκ hρ
  have hne : 1 - 2 * α * κ * ρ ≠ 0 := ne_of_gt hpos
  have h2 : HasDerivAt (fun x => (a / 2) * x ^ 2) (a * ρ) ρ := by
    convert (hasDerivAt_pow 2 ρ).const_mul (a / 2) using 1; ring
  have h3 : HasDerivAt (fun x => (b / 3) * x ^ 3) (b * ρ ^ 2) ρ := by
    convert (hasDerivAt_pow 3 ρ).const_mul (b / 3) using 1; ring
  have h4 : HasDerivAt (fun x => (c / 4) * x ^ 4) (c * ρ ^ 3) ρ := by
    convert (hasDerivAt_pow 4 ρ).const_mul (c / 4) using 1; ring
  have hinner : HasDerivAt (fun x => 1 - 2 * α * κ * x) (-(2 * α * κ)) ρ := by
    convert (hasDerivAt_const ρ (1 : ℝ)).sub ((hasDerivAt_id ρ).const_mul (2 * α * κ)) using 1; ring
  have hlog : HasDerivAt (fun x => lam_top * Real.log (1 - 2 * α * κ * x))
      (lam_top * (-(2 * α * κ) / (1 - 2 * α * κ * ρ))) ρ :=
    (hinner.log hne).const_mul lam_top
  convert ((h2.sub h3).add h4).sub hlog using 1
  unfold V_mod_deriv
  ring

/-- Exact second derivative of `V_mod` at any `ρ < 1 / (2 * α * κ)`. -/
theorem hasDerivAt_V_mod_deriv (a b c lam_top α κ ρ : ℝ)
    (hα : 0 < α) (hκ : 0 < κ) (hρ : ρ < 1 / (2 * α * κ)) :
    HasDerivAt (V_mod_deriv a b c lam_top α κ) (V_mod_deriv2 a b c lam_top α κ ρ) ρ := by
  have hpos : 0 < 1 - 2 * α * κ * ρ := barrier_arg_pos hα hκ hρ
  have hne : 1 - 2 * α * κ * ρ ≠ 0 := ne_of_gt hpos
  have h1 : HasDerivAt (fun x => a * x) a ρ := by
    simpa using (hasDerivAt_id ρ).const_mul a
  have h2 : HasDerivAt (fun x => b * x ^ 2) (2 * b * ρ) ρ := by
    convert (hasDerivAt_pow 2 ρ).const_mul b using 1; ring
  have h3 : HasDerivAt (fun x => c * x ^ 3) (3 * c * ρ ^ 2) ρ := by
    convert (hasDerivAt_pow 3 ρ).const_mul c using 1; ring
  have hinner : HasDerivAt (fun x => 1 - 2 * α * κ * x) (-(2 * α * κ)) ρ := by
    convert (hasDerivAt_const ρ (1 : ℝ)).sub ((hasDerivAt_id ρ).const_mul (2 * α * κ)) using 1; ring
  have hfrac : HasDerivAt (fun x => (2 * α * κ * lam_top) / (1 - 2 * α * κ * x))
      ((0 * (1 - 2 * α * κ * ρ) - (2 * α * κ * lam_top) * (-(2 * α * κ))) /
        (1 - 2 * α * κ * ρ) ^ 2) ρ :=
    (hasDerivAt_const ρ (2 * α * κ * lam_top)).div hinner hne
  convert ((h1.sub h2).add h3).add hfrac using 1
  unfold V_mod_deriv2
  ring

/-- Completion-of-squares identity for the polynomial curvature term:
`a - 2*b*ρ + 3*c*ρ² = 3*c*(ρ - b/(3*c))² - (b² - 3*a*c)/(3*c)` for `c ≠ 0`. -/
lemma poly_deriv2_complete_square (a b c ρ : ℝ) (hc : c ≠ 0) :
    a - 2 * b * ρ + 3 * c * ρ ^ 2 =
      3 * c * (ρ - b / (3 * c)) ^ 2 - curvatureDiscriminant a b c / (3 * c) := by
  unfold curvatureDiscriminant
  field_simp [hc]
  ring

/-- **Necessary Curvature Discriminant Condition** (structural extension `V_mod`). -/
theorem discriminant_pos_of_V_mod_deriv2_neg {a b c lam_top α κ ρ : ℝ}
    (hc : 0 < c) (hlam_top : 0 ≤ lam_top) (hα : 0 < α) (hκ : 0 < κ)
    (hρ : ρ < 1 / (2 * α * κ))
    (hneg : V_mod_deriv2 a b c lam_top α κ ρ < 0) :
    0 < curvatureDiscriminant a b c ∧
    (2 * α * κ) ^ 2 * lam_top / (1 - 2 * α * κ * ρ) ^ 2 <
      curvatureDiscriminant a b c / (3 * c) := by
  have hpos : 0 < 1 - 2 * α * κ * ρ := barrier_arg_pos hα hκ hρ
  have hbar_nn : 0 ≤ (2 * α * κ) ^ 2 * lam_top / (1 - 2 * α * κ * ρ) ^ 2 := by positivity
  have hcs := poly_deriv2_complete_square a b c ρ (ne_of_gt hc)
  have hsq_nn : 0 ≤ 3 * c * (ρ - b / (3 * c)) ^ 2 := by positivity
  unfold V_mod_deriv2 at hneg
  have hdepth :
      (2 * α * κ) ^ 2 * lam_top / (1 - 2 * α * κ * ρ) ^ 2 <
        curvatureDiscriminant a b c / (3 * c) := by
    linarith
  have hdisc_pos : 0 < curvatureDiscriminant a b c := by
    have h3c : 0 < 3 * c := by linarith
    have : 0 < curvatureDiscriminant a b c / (3 * c) := lt_of_le_of_lt hbar_nn hdepth
    exact (div_pos_iff_of_pos_right h3c).mp this
  exact ⟨hdisc_pos, hdepth⟩

/-- **Double-Well Convexity Boundary** (structural extension `V_mod`). -/
theorem V_mod_deriv2_nonneg_of_disc_nonpos {a b c lam_top α κ ρ : ℝ}
    (hc : 0 < c) (hlam_top : 0 ≤ lam_top) (hα : 0 < α) (hκ : 0 < κ)
    (hρ : ρ < 1 / (2 * α * κ))
    (hdisc : curvatureDiscriminant a b c ≤ 0) :
    0 ≤ V_mod_deriv2 a b c lam_top α κ ρ := by
  have hpos : 0 < 1 - 2 * α * κ * ρ := barrier_arg_pos hα hκ hρ
  have hbar_nn : 0 ≤ (2 * α * κ) ^ 2 * lam_top / (1 - 2 * α * κ * ρ) ^ 2 := by positivity
  have hcs := poly_deriv2_complete_square a b c ρ (ne_of_gt hc)
  have hsq_nn : 0 ≤ 3 * c * (ρ - b / (3 * c)) ^ 2 := by positivity
  have h3c : 0 < 3 * c := by linarith
  have hdiv_np : curvatureDiscriminant a b c / (3 * c) ≤ 0 :=
    div_nonpos_of_nonpos_of_nonneg hdisc (le_of_lt h3c)
  unfold V_mod_deriv2
  linarith

/-- Necessary condition for a two-phase configuration of the structural extension `V_mod`. -/
theorem two_phase_necessary_condition {a b c lam_top α κ ρ₁ ρₘ ρ₂ : ℝ}
    (hc : 0 < c) (hlam_top : 0 ≤ lam_top) (hα : 0 < α) (hκ : 0 < κ)
    (_hρ₁ : ρ₁ ∈ densityInterior α κ)
    (hρₘ : ρₘ ∈ densityInterior α κ)
    (_hρ₂ : ρ₂ ∈ densityInterior α κ)
    (_hord1 : ρ₁ < ρₘ) (_hord2 : ρₘ < ρ₂)
    (_hcrit₁ : V_mod_deriv a b c lam_top α κ ρ₁ = 0)
    (_hcritₘ : V_mod_deriv a b c lam_top α κ ρₘ = 0)
    (_hcrit₂ : V_mod_deriv a b c lam_top α κ ρ₂ = 0)
    (_hpos₁ : 0 < V_mod_deriv2 a b c lam_top α κ ρ₁)
    (hnegₘ : V_mod_deriv2 a b c lam_top α κ ρₘ < 0)
    (_hpos₂ : 0 < V_mod_deriv2 a b c lam_top α κ ρ₂) :
    0 < curvatureDiscriminant a b c ∧
    (2 * α * κ) ^ 2 * lam_top / (1 - 2 * α * κ * ρₘ) ^ 2 <
      curvatureDiscriminant a b c / (3 * c) :=
  discriminant_pos_of_V_mod_deriv2_neg hc hlam_top hα hκ hρₘ.2 hnegₘ

end GTH.Potential
