# NV Center Bloch Sphere Simulator

## Run on Windows (PowerShell)

From the `new` project directory, use your existing working virtual environment:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In a second terminal, from `new`:

```powershell
.\.venv\Scripts\python.exe -m http.server 5500 --bind 127.0.0.1 --directory frontend
```

Open http://127.0.0.1:5500/ in a browser. Swagger: http://127.0.0.1:8000/docs. Three.js loads from its existing CDN; internet access is needed for that library. If starting fresh, create a virtual environment and install `backend/requirements-simulator.txt`. This minimal dependency list was not installation-tested in the editing environment; the original requirements file is retained unchanged.

Choose a Hamiltonian and input mode, set parameters, then click Simulate. Scrub the time slider or use Play/Pause and Rewind. Editing a parameter invalidates the previous result. RWA is selected initially because the physical default at 2 µs exceeds the lab integration budget. For a quick three-mode test, choose angular inputs, set omega_L=20, omega_R=1, omega_MW=18, duration=1, output points=500, leave steps per cycle blank. Run each mode separately. For physical lab/exact tests use a shorter duration (e.g. 0.05 µs) and enough output points (e.g. 2000). The backend rejects excessive integration workloads; it never silently truncates time.

## Conventions

- Only Python/SimOS propagates quantum states. JavaScript renders returned results and previews initial-state geometry.
- Both exact and RWA display the same rotating coordinate group with angle `-omega_MW * t`. Lab frame is stationary. The trajectory is stored in the selected basis and moves with the group, not a fixed historical lab-frame trail.
- Hamiltonian matrices returned as H/hbar in rad/µs are displayed as H/h in MHz (divide each complex component by 2π).
- Physical fields are in G, gamma in MHz/G, phase inputs in degrees (converted to radians), initial azimuth normalized to [0,360). Time is in µs.
- Output points govern display sampling; fast motion may alias. Steps per cycle control time-dependent numerical integration; default lab 200, exact 50, RWA not applicable. Browser rendering cannot resolve actual GHz rotation in real time.
- Aborting a request prevents stale results in the browser; it does not guarantee cancellation of an already-running server calculation.

## Tests

```powershell
$env:PYTHONPATH = "$PWD\backend"
.\.venv\Scripts\python.exe -m pytest backend/tests -v
node frontend/tests/integration.mjs
```

The Node test uses mocked HTTP and renderer interfaces. It does not validate real WebGL, CORS, or SimOS. Full live integration still needs testing locally.

See CHANGES.md for the change report and limitations.
