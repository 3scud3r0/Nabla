import Mathlib.Tactic.Ring

namespace NablaMath.Genesis

/-- Algebraic specification for the winning A coefficients, independently of the compiler. -/
theorem calibration (x : ℚ) : (x + 3) * x + 2 = (x + 1) * (x + 2) := by
  ring

/-- The rational midpoint map preserves twice the energy for unit mass.
    State the identity after clearing the common denominator d. -/
theorem midpoint (q p k h : ℚ) :
    ((1 - h^2*k/4)*p - h*k*q)^2 + k*((1 - h^2*k/4)*q + h*p)^2 =
    (1 + h^2*k/4)^2 * (p^2 + k*q^2) := by
  ring

/-- Apply separately to both coordinates of the guarded midline sequent. -/
theorem midline (a b c : ℚ) : (a+c)/2 - (a+b)/2 = (c-b)/2 := by
  ring

end NablaMath.Genesis
