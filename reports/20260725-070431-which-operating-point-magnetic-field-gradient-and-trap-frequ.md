
# Choosing the MAGIC Two-Qubit Operating Point: Gate Time Scales with b/ν_z, Coherent Error Does Not

*Run ID: 20260725-070431 · Report date: 2026-07-25*

> **Correction (December 2026):** the runs in this report used g_F = 1.4. The
> correct value for the ¹⁷¹Yb⁺ qubit is about 1.0. The model depends only on the
> product of g_F and the gradient, so every result here belongs to a gradient 1.4
> times larger than the one stated. At the stated gradients J is 1.96 times
> smaller, the gate takes 1.96 times longer, and the fidelities differ.

## Research question

Which operating point (magnetic-field gradient `b_grad` and axial trap frequency `ν_z`) minimizes the **coherent** error of the ideal MAGIC two-qubit gate while keeping the gate time below **10 ms**, and what trade-off governs the choice?

## Literature context

Five papers were recorded and mined for claims in this run.

- **Nagies et al. 2024** — *The role of higher-order terms in trapped-ion quantum computing with magnetic gradient induced coupling* (arXiv:2409.10498v2). Identifies the origin of systematic error in MAGIC: anharmonicity of the external potential (Coulomb repulsion) and curvature of the applied magnetic field generate three-spin couplings, extra two-spin couplings, local fields, and phonon–phonon conversion (note 21). Of these, only two matter in realistic settings — undesired **longitudinal fields that shift the resonance**, growing with chain length and phonon occupation, and **two-to-one phonon conversion** from Coulomb anharmonicity; both are mitigated by ground-state cooling (note 22). The *mean* resonance shift is calibratable by extra Z rotations, so what survives as irreducible coherent error is the fluctuating/higher-order part (note 23).
- **Nünnerich et al. 2024** — *Fast, robust and laser-free universal entangling gates for trapped-ion quantum computing* (arXiv:2403.04730v3). A phase-modulated double-dressed rf gate produced |Φ⁺⟩ and |Ψ⁺⟩ in **≤313 µs at a static gradient of only 19.09 T/m**, fidelity up to 98(+2/−3)%, an order of magnitude faster than prior static-gradient rf two-qubit gates; the authors state higher gradients give further speed-up (note 24). The scheme also decouples qubits from amplitude and frequency noise, raising coherence time by three orders of magnitude (note 25) — i.e. decoherence can be suppressed largely independently of the (b_grad, ν_z) choice, isolating coherent error as the quantity the operating point should optimize.
- **Sutherland et al. 2018** — *Versatile laser-free trapped-ion entangling gates* (arXiv:1810.08300v2). A static or oscillating gradient plus two uniform microwave fields symmetrically detuned about the qubit frequency yields σ_φ⊗σ_φ or σ_z⊗σ_z geometric-phase gates, the basis set by the detuning; gradient and trap-frequency-referenced detuning are the free operating-point parameters (note 26).
- **Sutherland et al. 2019** — *Laser-free trapped-ion entangling gates with simultaneous insensitivity to qubit and motional decoherence* (arXiv:1910.14178v2). A near-motional gradient buys simultaneous qubit- and motional-decoherence resilience "at a relatively small cost in gate speed" — the generic **error-suppression-costs-speed** trade-off that the 10 ms budget bounds (note 27).
- **Sutherland & Foss-Feig 2023** — *Laser-free trapped ion entangling gates with AESE* (arXiv:2308.05865v2). Ramping the spin-dependent force slowly relative to the gate detunings adiabatically eliminates spin–motion entanglement across multiple modes without tuning detunings, because suppression comes from a **parametric limit** rather than an optimized control sequence (note 28) — inherently a slow-gate mechanism, again competing with the time budget.

## Hypotheses

1. **(H10) Separable gate-time power law.** `t_gate ∝ b_grad^α · ν_z^β` with α = −2.0 ± 0.2, β = +2.0 ± 0.2 (J ∝ b²/ν_z²), so the 10 ms budget constrains only the **ratio** b_grad/ν_z and iso-gate-time contours are lines through the origin. *(Notes 24, 26, 27.)*
2. **(H11) Displacement-parameter collapse.** At n̄ = 0 the residual coherent infidelity collapses onto ξ = b_grad/ν_z^{3/2}, increasing monotonically in ξ; equal-ξ points agree within a factor ~2. *(Notes 21, 22, 23, 28.)*
3. **(H12) Boundary optimum, gradient-ceiling-limited.** Because speed depends on b/ν_z but error on b/ν_z^{3/2}, walking up the 10 ms contour (b ∝ ν_z) makes ξ ∝ ν_z^{−1/2} fall, so infidelity **decreases monotonically with ν_z**; the optimum is the highest ν_z whose partnered gradient still satisfies b_grad ≤ 300 T/m, and the governing trade-off is a gradient ceiling, not a speed-vs-accuracy compromise. *(Notes 22, 24, 27, 28.)*

## Method

All experiments are an **ideal, unitary, two-ion MAGIC simulation**, stated honestly:

- The simulator evolves a **closed two-spin + two-mode (COM, stretch) system** under the full spin–phonon Hamiltonian. There are **no noise channels whatsoever** — no motional heating, no motional or qubit dephasing, no spontaneous emission, no field noise, no timing jitter, no SPAM.
- `fidelity_vs_ideal_gate` is measured against the ideal Ising-evolved target for the same duration, so `1 − F` captures **only coherent residual error** (incomplete spin–motion disentanglement and beyond-leading-order spin–phonon dynamics). These are lower bounds on any real-device error.
- Gate time closes the loop at every operating point: `t_gate = π/(4|J_eff|)`, equivalently `1/(8·|J_eff|/2π)` with J_eff in Hz.
- Fixed in every run: `g_f = 1.4`, ion mass 171 amu (¹⁷¹Yb⁺-like), Fock truncation `n_phon = 8` (Hilbert dim 256), and **`n_thermal = 0`** (perfect ground-state cooling). Swept: `b_grad` and `nu_z_khz`.
- Relevant simulator ceilings: b_grad ≤ 300 T/m, ν_z ≤ 2000 kHz.

**Scope actually executed.** 12 runs (exp IDs 22–33), all at n̄ = 0 and n_phon = 8: a gradient sweep at ν_z = 200 kHz and a trap-frequency sweep at b_grad = 100 T/m. The budget was then exhausted, so **no Fock-truncation convergence checks (n_phon = 16/24) and no runs on the 10 ms contour were performed.** This is decisive for H12.

## Results

### Gradient sweep — ν_z = 200 kHz, n̄ = 0, n_phon = 8

| Exp | b_grad (T/m) | J_eff (Hz) | Gate time (ms) | ≤10 ms? | Concurrence | Fidelity | Infidelity (1−F) |
|----:|-------------:|-----------:|---------------:|:-------:|------------:|---------:|-----------------:|
| 22 | 10  | −4.728    | 26.438  | ✗ | 0.999692 | 0.9998462 | 1.538×10⁻⁴ |
| 23 | 20  | −18.913   | 6.609   | ✓ | 0.999628 | 0.9998138 | 1.862×10⁻⁴ |
| 24 | 40  | −75.650   | 1.652   | ✓ | 0.994746 | 0.9973724 | 2.628×10⁻³ |
| 25 | 80  | −302.600  | 0.4131  | ✓ | 0.984062 | 0.9920166 | 7.983×10⁻³ |
| 30 | 100 | −472.813  | 0.2644  | ✓ | 0.990771 | 0.9953855 | 4.615×10⁻³ |
| 26 | 160 | −1210.400 | 0.1033  | ✓ | 0.939520 | 0.9696122 | 3.039×10⁻² |
| 27 | 300 | −4255.313 | 0.02938 | ✓ | 0.948714 | 0.9743239 | 2.568×10⁻² |

### Trap-frequency sweep — b_grad = 100 T/m, n̄ = 0, n_phon = 8

| Exp | ν_z (kHz) | J_eff (Hz) | Gate time (ms) | ≤10 ms? | Concurrence | Fidelity | Infidelity (1−F) |
|----:|----------:|-----------:|---------------:|:-------:|------------:|---------:|-----------------:|
| 28 | 50   | −7565.001 | 0.01652 | ✓ | 0.320630 | 0.6597594 | 3.402×10⁻¹ |
| 29 | 100  | −1891.250 | 0.06609 | ✓ | 0.783596 | 0.8906975 | 1.093×10⁻¹ |
| 30 | 200  | −472.813  | 0.2644  | ✓ | 0.990771 | 0.9953855 | 4.615×10⁻³ |
| 31 | 400  | −118.203  | 1.058   | ✓ | 0.999474 | 0.9997368 | 2.632×10⁻⁴ |
| 32 | 800  | −29.551   | 4.230   | ✓ | 0.999952 | 0.9999762 | **2.383×10⁻⁵** |
| 33 | 1600 | −7.388    | 16.920  | ✗ | 0.999997 | 0.9999985 | 1.486×10⁻⁶ |

Bold marks the **best feasible point actually simulated**: (100 T/m, 800 kHz), 4.23 ms, infidelity 2.4×10⁻⁵. The only lower-error run (exp 33, 1.5×10⁻⁶) violates the budget at 16.9 ms.

### Observed scaling

- **Gate time (exact).** J_eff scales by exactly 4.000× per doubling of b_grad at fixed ν_z, and by exactly 1/4.000 per doubling of ν_z at fixed b_grad. All 12 points collapse to **t_gate = 0.0660938 · (ν_z/b_grad)² ms** (ν_z in kHz, b_grad in T/m), relative residuals < 10⁻⁵ over 3.2 decades (0.0165 → 26.44 ms). Both sweeps imply the same prefactor to six digits (26.4375/400 = 0.264375/4 = 0.0660938).
- **The 10 ms contour** is exactly **b_grad ≥ ν_z/12.301 = 0.0813·ν_z**: 8.13 T/m at 100 kHz, 16.3 T/m at 200 kHz, 65.0 T/m at 800 kHz, 162.6 T/m at 2000 kHz.
- **Coherent infidelity is not a single power law.** At fixed b_grad = 100 T/m it falls with ν_z at local exponents ≈ −4.6, −4.1, −3.5, −4.0 across successive doublings. At fixed ν_z = 200 kHz it is **non-monotonic in b_grad**: local exponents +0.28, +3.82, +1.60, then **negative** 80→100 (7.98×10⁻³ → 4.62×10⁻³) and again negative 160→300 (3.04×10⁻² → 2.57×10⁻²).
- **Direction of the trade-off.** Larger gradient at fixed ν_z buys speed and costs accuracy; larger ν_z at fixed gradient buys accuracy and costs speed. The two levers act oppositely on both axes — which is exactly the co-scaling H12 was written to test, and exactly the test that was not run.

## Conclusions per hypothesis

- **H10 — SUPPORTED (exponents exact).** α = −2.000, β = +2.000, both 0.00 from prediction. Iso-t_gate contours are exactly lines of constant b_grad/ν_z, so the 10 ms budget constrains that ratio and neither parameter alone. The skipped n_phon = 16 check is not needed: t_gate = 1/(8|J_eff|) holds exactly at all 12 points (e.g. 1/(8×7.38770) = 16.9200 ms vs 16.920025 reported), so gate time is analytic in the closed-form J_eff and carries no truncation dependence.
- **H11 — REFUTED, both clauses.** *Monotonicity* fails within a single fixed-ν_z sweep: at 200 kHz infidelity rises 1.54×10⁻⁴ → 1.86×10⁻⁴ → 2.63×10⁻³ → 7.98×10⁻³ (b = 10…80), then **drops** to 4.62×10⁻³ at b = 100, rises to 3.04×10⁻² at 160, drops again to 2.57×10⁻² at 300. Any collapse variable is monotonic in b at fixed ν, so this rules out a monotone f(ξ) for **any** exponent. *The collapse* fails independently in the well-converged small-error regime: (10, 200) has ξ = 3.54×10⁻³ / infidelity 1.54×10⁻⁴, while (100, 800) has 1.25× **larger** ξ = 4.42×10⁻³ but 6.5× **smaller** infidelity 2.38×10⁻⁵ — outside tolerance and backwards in sign. At the high end, (100, 100) with ξ = 0.100 gives 0.109 vs (300, 200) with 6% larger ξ = 0.106 giving 0.0257 (factor 4.26). No exponent rescues it: matching (20,200)↔(100,400) needs p = 2.32; matching (40,200)↔interpolated (100,229) needs p = 6.72. **The infidelity is not a function of any single power-law combination of b_grad and ν_z.**
- **H12 — INCONCLUSIVE (decisive runs never executed).** No run sits on the 10 ms contour, so the stated falsification test was not performed. Settled sub-parts: (i) the kinematic half holds analytically — the contour is b = 0.0813·ν_z, so ξ ∝ ν_z^{−1/2} as predicted (now of limited significance, since ξ doesn't organize the error); (ii) the "gradient-ceiling-limited" premise is **contradicted** — at the maximum accessible 2000 kHz the contour demands only 162.6 T/m, well under the 300 T/m ceiling (which wouldn't bind until ν_z ≈ 3690 kHz, outside the domain), so the binding boundary is the **trap-frequency ceiling**. Off-contour evidence leans the predicted way (≈1.7×10⁻⁴ near-contour at 200 kHz, 2.38×10⁻⁵ at (100,800), 1.49×10⁻⁶ at (100,1600)) but requires extrapolating in b_grad by 1.3–3.1× using local exponents H11 showed to be erratic (+0.28 to +3.82, negative twice). **An interior minimum along the contour cannot be excluded.**

### Answer to the research question, as far as the data supports it

**Empirically:** among simulated points meeting the 10 ms budget, **b_grad = 100 T/m with ν_z = 800 kHz** minimizes coherent error — 4.23 ms, infidelity 2.4×10⁻⁵. Every other feasible run is at least an order of magnitude worse.

**On the trade-off:** the run establishes with certainty that **speed depends only on b_grad/ν_z** (exactly, over 3.2 decades) while **coherent error does not** — it is a genuinely two-dimensional, non-monotonic function no single ratio captures. Because the two constraints depend on different functions of the operating point, the naive speed-versus-accuracy trade-off of note 27 does not by itself fix the optimum. Whether co-scaling along the contour buys accuracy monotonically, or whether the oscillatory structure produces an interior optimum, **this run does not determine.** Six runs would settle it: (8.13, 100), (16.3, 200), (32.5, 400), (65.0, 800), (130, 1600), (162.6, 2000), with n_phon = 16 repeats at the extremes.

## Limitations

1. **The contour was never sampled.** All 12 runs went to axis-aligned sweeps for H10; the central optimization question has **zero direct data**. The "best operating point" above is the best point that happened to be simulated, not a demonstrated optimum.
2. **No truncation convergence checks.** All runs at n_phon = 8. Large-error points (≳3×10⁻²: exps 26, 27, 28, 29, and the 160→300 T/m reversal) are **truncation-unverified**; the H11 refutation deliberately rests only on the well-converged small-displacement regime.
3. **Ideal unitary model, no noise channels.** No heating, dephasing, spontaneous emission, field noise, jitter, or SPAM. All infidelities are coherent-error-only lower bounds. Notably, the real-device penalty for *long* gates — the reason high ν_z is expensive — is entirely absent, which would qualify any recommendation to push ν_z upward.
4. **Ground-state cooling assumed throughout** (n_thermal = 0). Notes 21–22 say the dominant higher-order MAGIC errors grow with phonon occupation, so this ranking is specific to perfectly cooled motion. No thermal runs exist in the artifacts.
5. **Two ions, single mass and g_f.** Note 22's chain-length dependence cannot be probed with a 2-ion chain.
6. **Ceilings are simulator bounds, not physics.** b_grad ≤ 300 T/m and ν_z ≤ 2000 kHz drive the H12 boundary reasoning; the recorded experiments operate far lower (19.09 T/m), so the high-gradient end is not experimentally anchored.
7. **Metric scope.** Mean resonance shifts that note 23 says are removable by Z rotations are not separately calibrated out, so a well-calibrated device could beat these numbers on that channel.


## Provenance graph

Papers -> extracted claims -> hypotheses -> experiments, as recorded in the knowledge base during this run.

```mermaid
graph TD
    paper_18(["The role of higher-order terms in trapped-ion quantum c..."])
    paper_19(["Fast, robust and laser-free universal entangling gates ..."])
    paper_20(["Versatile laser-free trapped-ion entangling gates"])
    paper_21(["Laser-free trapped ion entangling gates with AESE: Adia..."])
    paper_22(["Laser-free trapped-ion entangling gates with simultaneo..."])
    note_21["In the MAGIC scheme, higher-order terms arise from anha..."]
    note_22["Of the higher-order MAGIC terms, most are negligible in..."]
    note_23["The mean effect of the undesired longitudinal-field res..."]
    note_24["A phase-modulated continuous-driving ('double-dressed')..."]
    note_25["The gate field in the double-dressed scheme dynamically..."]
    note_26["For laser-free trapped-ion hyperfine qubits driven by s..."]
    note_27["Using a near-motional-frequency magnetic field gradient..."]
    note_28["Ramping the spin-dependent force on and off slowly rela..."]
    hyp_10{{"The MAGIC gate time obeys a separable power law t_gate ... [supported]"}}
    hyp_11{{"At ground-state cooling (n_thermal = 0), the residual c... [refuted]"}}
    hyp_12{{"The speed and accuracy constraints depend on different ... [inconclusive]"}}
    exp_22[("{'b_grad_t_per_m': 10.0, 'g_f': 1.4, 'ion_mass_amu': 17...")]
    exp_23[("{'b_grad_t_per_m': 20.0, 'g_f': 1.4, 'ion_mass_amu': 17...")]
    exp_24[("{'b_grad_t_per_m': 40.0, 'g_f': 1.4, 'ion_mass_amu': 17...")]
    exp_25[("{'b_grad_t_per_m': 80.0, 'g_f': 1.4, 'ion_mass_amu': 17...")]
    exp_26[("{'b_grad_t_per_m': 160.0, 'g_f': 1.4, 'ion_mass_amu': 1...")]
    exp_27[("{'b_grad_t_per_m': 300.0, 'g_f': 1.4, 'ion_mass_amu': 1...")]
    exp_28[("{'b_grad_t_per_m': 100.0, 'g_f': 1.4, 'ion_mass_amu': 1...")]
    exp_29[("{'b_grad_t_per_m': 100.0, 'g_f': 1.4, 'ion_mass_amu': 1...")]
    exp_30[("{'b_grad_t_per_m': 100.0, 'g_f': 1.4, 'ion_mass_amu': 1...")]
    exp_31[("{'b_grad_t_per_m': 100.0, 'g_f': 1.4, 'ion_mass_amu': 1...")]
    exp_32[("{'b_grad_t_per_m': 100.0, 'g_f': 1.4, 'ion_mass_amu': 1...")]
    exp_33[("{'b_grad_t_per_m': 100.0, 'g_f': 1.4, 'ion_mass_amu': 1...")]
    exp_34[("{'verdict_for_hypothesis': 10}")]
    exp_35[("{'verdict_for_hypothesis': 11}")]
    exp_36[("{'verdict_for_hypothesis': 12}")]
    paper_18 -->|extracted_from| note_21
    paper_18 -->|extracted_from| note_22
    paper_18 -->|extracted_from| note_23
    paper_19 -->|extracted_from| note_24
    paper_19 -->|extracted_from| note_25
    paper_20 -->|extracted_from| note_26
    paper_22 -->|extracted_from| note_27
    paper_21 -->|extracted_from| note_28
    note_24 -->|motivates| hyp_10
    note_26 -->|motivates| hyp_10
    note_27 -->|motivates| hyp_10
    note_21 -->|motivates| hyp_11
    note_22 -->|motivates| hyp_11
    note_23 -->|motivates| hyp_11
    note_28 -->|motivates| hyp_11
    note_22 -->|motivates| hyp_12
    note_24 -->|motivates| hyp_12
    note_27 -->|motivates| hyp_12
    note_28 -->|motivates| hyp_12
    hyp_10 -->|tested_by| exp_22
    hyp_10 -->|tested_by| exp_23
    hyp_10 -->|tested_by| exp_24
    hyp_10 -->|tested_by| exp_25
    hyp_10 -->|tested_by| exp_26
    hyp_10 -->|tested_by| exp_27
    hyp_10 -->|tested_by| exp_28
    hyp_10 -->|tested_by| exp_29
    hyp_10 -->|tested_by| exp_30
    hyp_10 -->|tested_by| exp_31
    hyp_10 -->|tested_by| exp_32
    hyp_10 -->|tested_by| exp_33
    hyp_10 -->|tested_by| exp_34
    hyp_11 -->|tested_by| exp_35
    hyp_12 -->|tested_by| exp_36
```
