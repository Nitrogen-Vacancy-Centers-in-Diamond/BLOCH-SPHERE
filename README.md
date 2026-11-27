# Interactive NV-Center Quantum Laboratory

A local, single-page Streamlit dashboard for a closed electron-spin qubit in diamond. Choose **Initial State**, **Free Evolution**, **Rabi**, or **Pulse Control** above the dashboard. The controls are on the left, and the interactive Bloch sphere and playback are on the right. Plots and numerical readouts follow the same simulation time.

## Run on Windows

Open PowerShell in this folder with Python 3.11–3.13.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

If activation is blocked, use `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` and `.\.venv\Scripts\python.exe -m streamlit run app.py`. Run `python -m pytest` from the project folder to validate the model and dashboard.

## Physics

The qubit basis is **|0⟩ = |mₛ = 0⟩** and **|1⟩ = |mₛ = −1⟩**. The defaults are B₀ = 2 mT, B₁ = 0.20 mT, 2812 MHz carrier, and the +Y initial state. The transition is `f₀ = D − γB₀`, with D = 2870 MHz and γ = 28 MHz/mT. The configured Rabi frequency is `Ω = γB₁/√2`.

The rotating-wave Hamiltonian uses diagonal entries `(0, Δ)` and upper off-diagonal `(Ω/2) exp(−iφ_mw)`, where `Δ = f₀ − f_mw`. The active Ω is zero during free evolution. The Bloch vector rotates about `(Ω cos φ_mw, Ω sin φ_mw, −Δ)` at angular speed `2π√(Ω² + Δ²)`. Frequencies are in MHz, times are in µs, and the app passes `2πH/h` to QuTiP’s Schrödinger solver.

Pulse Control applies one square pulse and then evolves freely with the same phase reference. The calibration buttons set the resonant durations for the selected B₁. At nonzero detuning those durations can produce different rotation angles and axes. The app shades driven intervals in the population chart and marks the switch to free evolution on the timeline.

The relative phase is the argument of `conj(c₀) c₁`. It is undefined near a pole, and phase is unwrapped separately over each valid interval. Population and Bloch-coordinate readouts are computed from the simulated state. The app warns when the estimated drive strength or pulse bandwidth is large relative to the separation from the unused spin transition.

Play traverses the stored trajectory in roughly seven wall-clock seconds at 1×. Drag to rotate the sphere, scroll over it to zoom, or use **Sphere display** to reset the camera. The simulation is cached independently of the playback cursor.

