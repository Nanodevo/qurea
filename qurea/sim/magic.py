"""Callable MAGIC two-qubit gate simulation.

Physics adapted from magic_2qubit_baseline.py (Emre Acar): two trapped
171Yb+ ions in a linear Paul trap under a static magnetic-field gradient
(Magnetic Gradient Induced Coupling, after Mintert & Wunderlich PRL 87,
257904 (2001) and Khromova et al. PRL 108, 220502 (2012)).

This module exposes the simulation as a pure function so an agent (or any
caller) can run parameter sweeps programmatically: inputs are trap/field
parameters, output is a dict of derived quantities and Bell-state
fidelities. No plotting, no printing, no global state.
"""
from __future__ import annotations

import numpy as np
from scipy import constants as const
import qutip as qt

HBAR = const.hbar
MU_B = const.physical_constants["Bohr magneton"][0]
AMU = const.atomic_mass

# Sensible physical bounds so an agent cannot request a nonsensical or
# runaway simulation. Ranges follow the experimental literature
# (Khromova 2012: b ~ 19 T/m; proposals up to ~150 T/m).
BOUNDS = {
    "b_grad": (1.0, 300.0),        # T/m
    "nu_z_khz": (20.0, 2000.0),    # axial trap frequency / 2pi, kHz
    "n_phon": (4, 24),             # phonon truncation per mode
    "g_f": (0.5, 2.5),             # effective Lande factor
}

# Fail fast instead of grinding: the gate time scales as 1/(b^2) and
# weak-coupling parameter combinations push it to seconds of simulated
# time (millions of trap cycles), which the integrator cannot finish in
# reasonable wall time.
MAX_GATE_TIME_S = 0.5

# Wall time is governed by trap cycles x Hilbert dimension. Density-
# matrix (thermal) evolutions are ~dim x costlier per cycle, so cap
# their cycle count; cycles = t_gate * nu_z ~ nu_z^3 / b^2, so the fix
# for a rejected point is a lower trap frequency or larger gradient.
MAX_THERMAL_CYCLES = 1500


def magic_j_coupling(b_grad: float, nu_z: float, g_f: float, m_ion: float) -> float:
    """Leading-order MAGIC J-coupling for a 2-ion chain (COM + stretch).

    Polaron transform of H = sum_k nu_k a_k^dag a_k
    + [c_com (sz1+sz2)/2] x_com + [c_str (sz1-sz2)/2] x_str gives the
    Ising term J sz1 sz2 with J = -c_com^2/(2 nu_com) + c_str^2/(2 nu_str)
    = -(mu_B g_F b)^2 / (8 m hbar) * (1/nu_com^2 - 1/nu_str^2).
    Verified against the full spin-phonon dynamics in this module
    (concurrence reaches ~1 at t = pi/(4|J|)).
    """
    nu_com = nu_z
    nu_str = np.sqrt(3.0) * nu_z
    pref = (MU_B * g_f * b_grad) ** 2 / (8.0 * m_ion * HBAR)
    return -pref * (1.0 / nu_com**2 - 1.0 / nu_str**2)


def run_magic_experiment(
    b_grad: float = 24.0,
    nu_z_khz: float = 150.0,
    n_phon: int = 8,
    # g_F = g_J/2 ~ 1.0 for the 171Yb+ F=0 to F=1, mF=+-1 qubit, i.e.
    # dE/dB = mu_B = h x 1.4 MHz/G
    g_f: float = 1.0,
    ion_mass_amu: float = 171.0,
    n_thermal: float = 0.0,
) -> dict:
    """Simulate the MAGIC sigma_z x sigma_z entangling gate for two ions.

    Evolves |++> x |thermal motion> under the full spin-phonon Hamiltonian
    (no polaron or rotating-wave approximation) for the ideal gate time
    t = pi / (4 |J_eff|), then compares the reduced two-spin state
    against the ideal Ising-evolved target.

    Args:
        b_grad: static magnetic-field gradient in T/m.
        nu_z_khz: axial trap frequency nu_z/2pi in kHz.
        n_phon: phonon-space truncation per motional mode.
        g_f: effective Lande factor of the qubit transition (dE/dB in
            units of mu_B).
        ion_mass_amu: ion mass in atomic mass units (171 for Yb+).
        n_thermal: mean thermal phonon number of the initial motional
            state (0 = ground-state cooling).

    Returns:
        dict with input echo, derived quantities (J_eff/2pi in Hz, gate
        time in ms, Hilbert-space dimension), fidelity_vs_ideal_gate and
        concurrence.
    """
    for key, val in (("b_grad", b_grad), ("nu_z_khz", nu_z_khz),
                     ("n_phon", n_phon), ("g_f", g_f)):
        lo, hi = BOUNDS[key]
        if not (lo <= val <= hi):
            raise ValueError(f"{key}={val} outside allowed range [{lo}, {hi}]")

    m_ion = ion_mass_amu * AMU
    nu_z = 2.0 * np.pi * nu_z_khz * 1e3
    nu_com, nu_str = nu_z, np.sqrt(3.0) * nu_z
    z0_com = np.sqrt(HBAR / (2.0 * m_ion * nu_com))
    z0_str = np.sqrt(HBAR / (2.0 * m_ion * nu_str))

    j_eff = magic_j_coupling(b_grad, nu_z, g_f, m_ion)
    t_gate = np.pi / (4.0 * abs(j_eff))
    if t_gate > MAX_GATE_TIME_S:
        raise ValueError(
            f"gate time {t_gate:.3g} s exceeds the {MAX_GATE_TIME_S} s "
            "simulation limit (J_eff too small at this operating point); "
            "increase b_grad or decrease nu_z_khz")
    cycles = t_gate * nu_z_khz * 1e3
    if n_thermal > 0 and cycles > MAX_THERMAL_CYCLES:
        raise ValueError(
            f"thermal run rejected: {cycles:.0f} trap cycles exceeds the "
            f"{MAX_THERMAL_CYCLES}-cycle limit for density-matrix "
            "evolution (cycles scale as nu_z^3/b^2); choose a lower "
            "nu_z_khz or larger b_grad for thermal points")

    n_phon = int(n_phon)
    dims = [2, 2, n_phon, n_phon]

    def embed(op, slot):
        return qt.tensor([op if i == slot else qt.qeye(d)
                          for i, d in enumerate(dims)])

    sz1, sz2 = embed(qt.sigmaz(), 0), embed(qt.sigmaz(), 1)
    a_com, a_str = embed(qt.destroy(n_phon), 2), embed(qt.destroy(n_phon), 3)
    x_com, x_str = a_com + a_com.dag(), a_str + a_str.dag()

    # QuTiP solvers integrate i d|psi>/dt = H |psi| with hbar = 1, so H
    # must be expressed in angular-frequency units (rad/s), not Joules.
    h_mot = nu_com * (a_com.dag() * a_com) \
        + nu_str * (a_str.dag() * a_str)

    inv_sqrt2 = 1.0 / np.sqrt(2.0)
    c_com = MU_B * g_f * b_grad * z0_com * inv_sqrt2 / HBAR
    c_str = MU_B * g_f * b_grad * z0_str * inv_sqrt2 / HBAR
    h_int = 0.5 * c_com * (sz1 + sz2) * x_com \
        + 0.5 * c_str * (sz1 - sz2) * x_str
    h_full = h_mot + h_int

    plus = (qt.basis(2, 0) + qt.basis(2, 1)).unit()
    spin0 = qt.tensor(plus, plus)

    # The gate time spans thousands of trap periods, so give the
    # integrator intermediate output points and generous step limits.
    tlist = np.linspace(0.0, t_gate, 401)
    options = {"nsteps": 200000, "atol": 1e-10, "rtol": 1e-8}
    if n_thermal > 0:
        mot0 = qt.tensor(qt.thermal_dm(n_phon, n_thermal),
                         qt.thermal_dm(n_phon, n_thermal))
        rho0 = qt.tensor(spin0 * spin0.dag(), mot0)
        final = qt.mesolve(h_full, rho0, tlist,
                           options=options).states[-1]
        rho_spin = final.ptrace([0, 1])
    else:
        mot0 = qt.tensor(qt.basis(n_phon, 0), qt.basis(n_phon, 0))
        psi0 = qt.tensor(spin0, mot0)
        final = qt.sesolve(h_full, psi0, tlist,
                           options=options).states[-1]
        rho_spin = final.ptrace([0, 1])

    # Ideal target: |++> evolved under the pure Ising Hamiltonian
    # H_ideal = hbar * J_eff * sigma_z sigma_z for the same time. At
    # t = pi/(4|J|) this is a maximally entangled state (locally
    # equivalent to a Bell state). Comparing against it isolates the
    # real error sources (residual spin-phonon entanglement, truncation,
    # thermal motion) from mere local-frame conventions.
    h_ideal = j_eff * qt.tensor(qt.sigmaz(), qt.sigmaz())
    target = (-1j * h_ideal * t_gate).expm() * spin0

    fidelity_ideal = float(qt.fidelity(rho_spin, target) ** 2)
    concurrence = float(qt.concurrence(rho_spin))

    return {
        "inputs": {
            "b_grad_t_per_m": b_grad,
            "nu_z_khz": nu_z_khz,
            "n_phon": n_phon,
            "g_f": g_f,
            "ion_mass_amu": ion_mass_amu,
            "n_thermal": n_thermal,
        },
        "j_eff_hz": float(j_eff / (2 * np.pi)),
        "gate_time_ms": float(t_gate * 1e3),
        "hilbert_dim": int(h_full.shape[0]),
        "fidelity_vs_ideal_gate": fidelity_ideal,
        "concurrence": concurrence,
    }
