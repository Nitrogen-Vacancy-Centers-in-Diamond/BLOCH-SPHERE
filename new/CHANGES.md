# Integration change report

- `frontend/index.html`: retained the exact mode and physical fields already present in the uploaded ZIP; labeled the dropdown Hamiltonian, selected RWA by default, tightened gamma minimum, allowed zero duration, added output count (2–10000, default 500), optional resolution, Simulate button, disabled playback until results arrive, and bumped cache versions.
- `frontend/main.js`: removed all local Hamiltonian and propagation imports. `buildSimulationRequest` validates inputs, sends only relevant mode fields, converts microwave phase and normalizes initial azimuth. `requestSimulation` sends one POST to the existing FastAPI endpoint, renders returned trajectory, frequencies, complex Hamiltonian and populations; handles HTTP validation/budget and connectivity errors. `invalidate` clears stale results on edits, aborts pending fetch and uses a revision token to ignore obsolete responses. It retains initial-state geometry preview, amplitude normalization, state equation, reset, resonance and camera controls. `draw` uses returned timestamps, applies the same negative microwave frame rotation to exact and RWA, and converts Hamiltonian units for display. `tick` uses returned timestamps for playback. Sampling warning is heuristic and does not guarantee resolution.
- `frontend/bloch.js`: unchanged; its existing shared Three.js group, trajectory buffer, arrow and camera functions already support the required behavior.
- `frontend/style.css`: added disabled-control styles and highlighted the Simulate button; existing layout and colors preserved.
- `frontend/physics.js`: deleted (no imports remain).
- `backend/simos_engine.py`: removed unused `from torch import mode` import only; no propagation or Hamiltonian changes.
- `backend/main.py`, `parameters.py`, `hamiltonians/`, `quantum/`, original Python tests and `requirements.txt`: unchanged.
- Added `backend/requirements-simulator.txt` as an optional minimal setup list, `README.md`, this report, and `frontend/tests/integration.mjs` for mocked contract tests.
- Excluded the Windows virtual environment and cache directories from returned ZIP; retain your existing local virtual environment.

## Validation performed

- JavaScript syntax check for main.js and bloch.js: passed.
- Python compileall: passed.
- Mocked Node integration test: passed (both input modes, all three Hamiltonian selections, rotation sign, matrix conversion, slider, budget and offline errors).
- Actual Python pytest suite: blocked at collection (SimOS absent; installing failed; uploaded Windows virtual environment is not portable to Linux, extracted SimOS source also requires unavailable QuTiP).
- Live browser/WebGL, CORS, actual SimOS API, numerical convergence and playback appearance: not verified here. No claim of complete live integration testing.

## Local replacement

Back up the original project. Extract the ZIP and copy the contents of its `new` folder into your local `new` directory, overwrite matching files, keep `.venv`, and explicitly delete the old `frontend/physics.js` (copying files does not delete obsolete files). Follow README commands.
