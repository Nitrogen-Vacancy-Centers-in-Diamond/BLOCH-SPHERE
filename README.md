# NV Quantum Lab

Local Streamlit laboratory for a closed electron-spin qubit in diamond. It combines QuTiP state evolution, a Plotly Bloch sphere, synchronized readouts, and ten experiments from energy levels through custom pulse programs.

## Run on Windows

Open PowerShell in this folder. Python 3.11–3.13 is recommended.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

If PowerShell blocks activation, run `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` and `.\.venv\Scripts\python.exe -m streamlit run app.py`. The app opens locally, typically at http://localhost:8501.

Run verification with `python -m pytest` from the project folder.

## Experiments

- Inspect all three spin-1 energies and their axial-field dependence.
- Prepare any pure state by angles or populations. Compare free evolution, resonant Rabi, detuned Rabi, and microwave ON versus OFF.
- Calibrate square, Gaussian, or sine-squared pulses by resonant area. Build Ramsey and Hahn echo sequences, or edit and run a custom program.
- Use the timeline cursor or playback controls to inspect a stored trajectory. At 1× speed, playback traverses the simulation in about eight wall-clock seconds. Solver results are cached independently of playback.
- In the sequence editor, change the Order values to reorder rows. The editor accepts the `stages` array from an exported JSON or the files in `examples/`. Click **Run sequence** to apply table edits.
- Download CSV with complex amplitudes, wrapped and unwrapped phases, populations and Bloch coordinates. JSON records model parameters and stages. Plotly charts offer image export from their mode bar.

## Model and conventions

The spin-1 ground Hamiltonian is `H/h = D Sz² + γ B₀ Sz`, with `D = 2870 MHz` and `γ = 28 MHz/mT`. The reduced basis is `(|0⟩, |−1⟩)`. At 2 mT, the transition is 2814 MHz. The default transverse field of 0.20 mT gives `Ω = γB₁/√2 ≈ 3.9598 MHz`. Frequencies are cyclic MHz, time is in µs, and QuTiP receives angular Hamiltonians after multiplication by 2π.

In the carrier-referenced RWA, the diagonal is `(0, Δ)` with `Δ = f₀ − f_mw`. The upper off-diagonal is `(Ω/2) exp(−iφ)`. The rotation generator in MHz is `(Ω cos φ, Ω sin φ, −Δ)`. For a sequence with varying carriers, the RWA integrates the carrier offset in a single rotating reference. Pulse phases are offsets from that continuous carrier phase.

The exact laboratory model retains the real off-diagonal `Ω cos(2π f_mw t + φ)`. The exact rotating view applies `c₁ → exp(i2π f_ref t)c₁` to the laboratory ket and transforms the Hamiltonian accordingly. The laboratory model has a **phase-sign discrepancy with the specified RWA**. Dropping the fast term in the transformed laboratory Hamiltonian gives an upper off-diagonal proportional to `exp(+iφ)`. The app preserves both supplied formulas, which agree for φ = 0° and 180°. Reverse the programmed phase when comparing exact and RWA views at other phases. Neither the exact frame change nor the closed-system evolution introduces decoherence.

For free evolution, the phase slope is `−2π(f₀−f_ref)` in a rotating frame and `−2πf₀` in the laboratory. The Bloch vector is `(2 Re(c₀*c₁), 2 Im(c₀*c₁), P₀−P₁)` where `c₀*` denotes the conjugate. Relative phase is `arg(c₀*c₁)`. Values below the population threshold are exported as missing values. Unwrapping is applied separately to each valid interval.

The Gaussian envelope uses a centered Gaussian truncated at ±3σ, with its edge value subtracted and its peak normalized to 1. Resonant calibration uses the exact envelope area. Under detuning, finite pulses do not implement ideal rotation gates. The Ramsey fringe sweep uses carrier-referenced RWA. The echo comparison matches total free-evolution time.

## Numerical limits

- Exact modes enforce at least 24 output points per fastest cycle. Driven stages also constrain the integration step. Runs exceeding 500,000 samples ask for shorter durations. Dense exact traces may render more slowly.
- The two-level model omits leakage, environment, relaxation, and dephasing. The selectivity warning estimates proximity to the unused transition using drive strength and pulse bandwidth.
- The solver, observables, Hamiltonians, and sequence definitions can be imported independently of the Streamlit app. See `physics/model.py` and `experiments.py`.

The constants and basis match the supplied project notebook. The tests cover numerical invariants, analytical free and driven evolution, shaped pulses, Ramsey and ideal echo, sequence boundaries, exact frame conversion, undefined phase regions, and experiment rendering.

