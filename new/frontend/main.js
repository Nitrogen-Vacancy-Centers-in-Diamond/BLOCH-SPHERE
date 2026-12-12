import { createBlochSphere } from './bloch.js?v=9';

const byId = id => document.getElementById(id);
const API = 'http://127.0.0.1:8000/simulate';
const tau = 2 * Math.PI;
const playbackSecondsPerMicrosecond = 6;

function formatMatrix(matrix) {
  const number = value => (Math.abs(value) < 0.0000005 ? 0 : value).toFixed(6);
  const cells = matrix.map(row => row.map(({re, im}) => {
    const real = number(re / tau);
    const imaginary = im / tau;
    return Math.abs(imaginary) < 0.0000005 ? real :
      `${real} ${imaginary < 0 ? '−' : '+'} ${number(Math.abs(imaginary))}i`;
  }));
  const widths = cells[0].map((_, i) => Math.max(...cells.map(row => row[i].length)));
  return cells.map((row, i) => `${i === 0 ? '⎡' : '⎣'} ${row.map((v,j) => v.padStart(widths[j])).join('   ')} ${i === 0 ? '⎤' : '⎦'}`).join('\n');
}

function parseMagnitude(text) {
  const expression = text.trim().replace(/\s*([/()])\s*/g, '$1');
  const decimal = /^(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i;
  const [numerator, denominator = '1', ...extra] = expression.split('/');
  const root = /^(?:sqrt\((.+)\)|√\s*(.+))$/i.exec(denominator);
  const divisor = root ? (root[1] ?? root[2]) : denominator;
  if (extra.length || !decimal.test(numerator) || !decimal.test(divisor)) return NaN;
  const bottom = root ? Math.sqrt(Number(divisor)) : Number(divisor);
  if (!Number.isFinite(bottom) || bottom <= 0) return NaN;
  return Number(numerator) / bottom;
}

function initialize() {
  const view = createBlochSphere(byId('bloch-sphere'));
  const hamiltonianMode = byId('hamiltonian-mode');
  const matrix = byId('hamiltonian-matrix');
  const population = byId('population');
  const theta = byId('theta'), phi = byId('phi');
  let polarAngle = theta.valueAsNumber, phaseAngle = phi.valueAsNumber;
  const stateMode = byId('state-mode'), alpha = byId('alpha'), beta = byId('beta');
  const amplitudeError = byId('amplitude-error'), status = byId('simulation-status');
  const slider = byId('time'), play = byId('play-btn'), rewind = byId('restart-btn');
  const simulate = byId('simulate-btn'), inputMode = byId('input-mode');
  const resolution = byId('steps-per-cycle');
  const angularInputs = ['omega-r','omega-l','omega-mw'].map(byId);
  const physicalInputs = ['D','gamma','b0','b1','drive'].map(byId);
  const sharedInputs = ['phase','duration','output-points'].map(byId);
  let magnitudes, response = null, request = null, revision = 0;
  let playback = null, playbackStart = null, playbackIndex = 0;

  function pause() {
    if (playback !== null) cancelAnimationFrame(playback);
    playback = playbackStart = null;
    play.textContent = 'Play';
  }

  function draw() {
    if (!response) return;
    const index = slider.valueAsNumber;
    const point = response.results[index];
    view.updateVector(point);
    view.setTrajectoryLength(index + 1);
    // Returned coordinates are already in the selected frame. Rotate the
    // entire frame group for the lab-observer display, not the data again.
    view.setFrameAngle(response.mode === 'lab' ? 0 : -response.parameters.omega_MW * point.t);
    matrix.textContent = formatMatrix(point.hamiltonian);
    population.textContent = `P(|0⟩) ${(100 * point.p0).toFixed(2)}% · P(|−1⟩) ${(100 * point.p1).toFixed(2)}%`;
    byId('time-value').textContent = point.t.toFixed(8) + ' µs';
  }

  function invalidate() {
    revision++;
    if (request) request.abort();
    request = null;
    pause();
    response = null;
    simulate.disabled = false;
    slider.disabled = play.disabled = rewind.disabled = true;
    slider.value = 0;
    view.setFrameAngle(0);
    view.setTrajectoryLength(0);
    // Initial-state geometry only; no quantum time evolution in JavaScript.
    const t = polarAngle * Math.PI / 180, p = phaseAngle * Math.PI / 180;
    view.updateVector({x: Math.sin(t)*Math.cos(p), y: Math.sin(t)*Math.sin(p), z: Math.cos(t)});
    updateStateEquation();
    matrix.textContent = '—';
    population.textContent = 'Run simulation for populations.';
    byId('time-value').textContent = '0 µs (preview)';
    byId('frequencies').textContent = '';
    byId('error').textContent = '';
    status.textContent = 'Settings ready. Click Simulate.';
  }

  function formatMagnitude(value) {
    return String(Number(value.toPrecision(8)));
  }

  function syncMagnitudesFromAngles() {
    const halfAngle = polarAngle * Math.PI / 360;
    magnitudes = [
      polarAngle === 180 ? 0 : Math.cos(halfAngle),
      Math.sin(halfAngle),
    ];
    [alpha.value, beta.value] = magnitudes.map(String);
  }

  function clearAmplitudeError() {
    for (const input of [alpha, beta]) input.removeAttribute('aria-invalid');
    amplitudeError.textContent = '';
  }

  function updateStateMode() {
    const useAmplitudes = stateMode.value === 'amplitudes';
    byId('polar-input').hidden = useAmplitudes;
    theta.value = polarAngle;
    showAngleError(theta, false);
    byId('amplitude-inputs').hidden = !useAmplitudes;
    clearAmplitudeError();
    [alpha.value, beta.value] = magnitudes.map(String);
    updateStateEquation();
  }

  function updateStateEquation() {
    const phase = phaseAngle;
    const phaseFactor = phase === 0 ? '' : `exp(i·${phase}°) `;
    const useAmplitudes = stateMode.value === 'amplitudes';
    const polar = Number(polarAngle.toFixed(8));
    byId('state-first').textContent = useAmplitudes
      ? formatMagnitude(magnitudes[0])
      : `cos(${polar}°/2)`;
    byId('state-second').textContent = useAmplitudes
      ? phaseFactor + formatMagnitude(magnitudes[1])
      : phaseFactor + `sin(${polar}°/2)`;
  }

  function editMagnitude(input, other, index) {
    const magnitude = parseMagnitude(input.value);
    clearAmplitudeError();
    if (!Number.isFinite(magnitude) || magnitude < 0 || magnitude > 1) {
      input.setAttribute('aria-invalid', 'true');
      amplitudeError.textContent = 'Enter a magnitude from 0 to 1. Using the last valid state.';
      invalidate();
      return;
    }
    const complement = Math.sqrt((1 - magnitude) * (1 + magnitude));
    magnitudes[index] = magnitude;
    magnitudes[1 - index] = complement;
    other.value = String(complement);
    polarAngle = Math.atan2(magnitudes[1], magnitudes[0]) * 360 / Math.PI;
    theta.value = polarAngle;
    invalidate();
  }

  function showAngleError(input, invalid) {
    if (invalid) input.setAttribute('aria-invalid', 'true');
    else input.removeAttribute('aria-invalid');
    byId(input.id + '-error').textContent = invalid
      ? `Enter an angle from ${input.min}° to ${input.max}°. The last valid angle is still in use.`
      : '';
  }

  function updateResolution() {
    const mode = hamiltonianMode.value;
    resolution.disabled = mode === 'rwa';
    resolution.placeholder = mode === 'lab' ? '200 (auto)' : '50 (auto)';
    byId('resolution-note').textContent = mode === 'rwa' ? 'RWA: static SimOS propagation; steps per cycle not used.' :
      `Automatic resolution: ${mode === 'lab' ? 200 : 50} steps per cycle. Output points control display sampling separately.`;
  }

  function buildSimulationRequest() {
    const angular = inputMode.value === 'angular';
    const inputs = [...(angular ? angularInputs : physicalInputs), ...sharedInputs, theta, phi];
    if (!resolution.disabled && resolution.value !== '') inputs.push(resolution);
    const invalid = inputs.find(el => !el.validity.valid || !Number.isFinite(el.valueAsNumber));
    if (invalid) throw new Error('Check input: ' + invalid.id);
    if (stateMode.value === 'amplitudes' && (alpha.getAttribute('aria-invalid') || beta.getAttribute('aria-invalid'))) throw new Error('Enter valid state amplitudes.');
    const num = id => byId(id).valueAsNumber;
    const payload = {
      mode: hamiltonianMode.value, input_mode: inputMode.value,
      theta: polarAngle, phi: ((phaseAngle % 360) + 360) % 360,
      phase: num('phase') * Math.PI / 180, total_time: num('duration'),
      output_points: num('output-points')
    };
    if (angular) Object.assign(payload, {omega_L:num('omega-l'), omega_R:num('omega-r'), omega_MW:num('omega-mw')});
    else Object.assign(payload, {D:num('D'), gamma:num('gamma'), B0:num('b0'), B1:num('b1'), f:num('drive')});
    if (!resolution.disabled && resolution.value !== '') payload.steps_per_cycle = resolution.valueAsNumber;
    return payload;
  }

  async function requestSimulation() {
    // Validate before invalidation so invalid amplitude flags remain visible.
    let payload;
    try { payload = buildSimulationRequest(); }
    catch (error) { byId('error').textContent = error.message; return; }
    invalidate();
    const token = revision;
    const controller = new AbortController();
    request = controller;
    simulate.disabled = true;
    status.textContent = 'Calculating selected Hamiltonian with SimOS…';
    try {
      const res = await fetch(API, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload), signal:controller.signal});
      const data = await res.json();
      if (!res.ok) {
        const detail = Array.isArray(data.detail) ? data.detail.map(d => `${d.loc.join('.')}: ${d.msg}`).join('; ') : data.detail;
        throw new Error(detail || `HTTP ${res.status}`);
      }
      if (token !== revision) return;
      if (data.mode !== payload.mode || !Array.isArray(data.results) || data.results.length < 2) throw new Error('Unexpected API response.');
      response = data;
      view.updateTrajectory(data.results);
      slider.max = data.results.length - 1;
      slider.value = 0;
      slider.disabled = rewind.disabled = false;
      play.disabled = data.total_time === 0;
      const p = data.parameters;
      byId('frequency-note').textContent = 'Frequencies returned by SimOS (rad/µs); detuning = ωL − ωMW.';
      byId('frequencies').textContent = `ωL ${p.omega_L.toFixed(6)} · ωR ${p.omega_R.toFixed(6)} · ωMW ${p.omega_MW.toFixed(6)} · Δ ${p.delta.toFixed(6)} rad/µs · Ω ${(p.omega_R/tau).toFixed(6)} MHz · Δf ${(p.delta/tau).toFixed(6)} MHz`;
      const dt = data.total_time / (data.results.length - 1);
      const fastest = data.mode === 'lab' ? Math.max(Math.abs(p.omega_MW), Math.hypot(p.omega_L,2*p.omega_R)) : data.mode === 'exact' ? Math.max(2*Math.abs(p.omega_MW),Math.hypot(p.delta,2*p.omega_R)) : Math.hypot(p.delta,p.omega_R);
      const warning = dt * fastest > Math.PI ? ' Warning: fast dynamics may be undersampled; increase output points or shorten duration.' : '';
      status.textContent = `${data.results.length} points · ${data.steps_per_cycle === null ? 'static propagation' : data.steps_per_cycle+' steps/cycle'} · Δt ${dt.toPrecision(4)} µs.${warning}`;
      draw();
    } catch (error) {
      if (token !== revision || error.name === 'AbortError') return;
      response = null;
      slider.disabled = play.disabled = rewind.disabled = true;
      byId('error').textContent = error instanceof TypeError ? 'Cannot reach SimOS backend. Start Uvicorn on port 8000 and check CORS.' : error.message;
      status.textContent = 'Simulation failed. Adjust settings and retry.';
    } finally {
      if (token === revision) { request = null; simulate.disabled = false; }
    }
  }

  function tick(now) {
    if (!response) return pause();
    playbackStart ??= now;
    const start = response.results[playbackIndex].t;
    const target = start + (now-playbackStart)/(1000*playbackSecondsPerMicrosecond);
    let i = slider.valueAsNumber;
    const last = response.results.length - 1;
    while (i < last && response.results[i+1].t <= target) i++;
    slider.value = i;
    draw();
    if (i === last) pause(); else playback = requestAnimationFrame(tick);
  }

  play.addEventListener('click', () => {
    if (!response || response.total_time === 0) return;
    if (playback !== null) return pause();
    playbackIndex = slider.valueAsNumber === response.results.length-1 ? 0 : slider.valueAsNumber;
    slider.value = playbackIndex;
    draw();
    play.textContent = 'Pause';
    playback = requestAnimationFrame(tick);
  });
  rewind.addEventListener('click', () => { pause(); slider.value = 0; draw(); });
  slider.addEventListener('input', () => { pause(); draw(); });
  simulate.addEventListener('click', requestSimulation);
  byId('reset-view-btn').addEventListener('click', () => view.resetView());
  byId('reset-state-btn').addEventListener('click', () => {
    theta.value = theta.defaultValue; phi.value = phi.defaultValue;
    polarAngle = theta.valueAsNumber; phaseAngle = phi.valueAsNumber;
    showAngleError(theta,false); showAngleError(phi,false);
    syncMagnitudesFromAngles(); clearAmplitudeError(); invalidate();
  });
  hamiltonianMode.addEventListener('change', () => { updateResolution(); invalidate(); });
  for (const input of [theta,phi]) input.addEventListener('input', () => {
    const invalid = !input.validity.valid || !Number.isFinite(input.valueAsNumber);
    showAngleError(input,invalid);
    if (!invalid) {
      if (input === theta) { polarAngle = input.valueAsNumber; syncMagnitudesFromAngles(); }
      else phaseAngle = input.valueAsNumber;
    }
    invalidate();
  });
  byId('resonance-btn').addEventListener('click', () => {
    const angular = inputMode.value === 'angular';
    const inputs = angular ? [byId('omega-l')] : ['D','gamma','b0'].map(byId);
    if (inputs.some(el => !el.validity.valid || !Number.isFinite(el.valueAsNumber))) {
      byId('error').textContent = 'Enter valid transition-frequency parameters first.'; return;
    }
    const f = angular ? byId('omega-l').valueAsNumber : byId('D').valueAsNumber - byId('gamma').valueAsNumber * byId('b0').valueAsNumber;
    const target = byId(angular ? 'omega-mw' : 'drive');
    if (!Number.isFinite(f) || f < 0 || (target.max && f > Number(target.max))) { byId('error').textContent = 'Transition frequency outside drive input range.'; return; }
    target.value = f;
    invalidate();
  });
  for (const input of [...angularInputs,...physicalInputs,...sharedInputs,resolution]) input.addEventListener('input',invalidate);
  function updateInputMode() {
    const angular = inputMode.value === 'angular';
    byId('angular-inputs').hidden = !angular;
    byId('physical-inputs').hidden = angular;
    invalidate();
  }
  stateMode.addEventListener('change', () => { updateStateMode(); invalidate(); });
  alpha.addEventListener('input', () => editMagnitude(alpha,beta,0));
  beta.addEventListener('input', () => editMagnitude(beta,alpha,1));
  inputMode.addEventListener('change',updateInputMode);
  syncMagnitudesFromAngles(); updateStateMode(); updateResolution(); updateInputMode();
}

try { initialize(); }
catch (error) { byId('error').textContent = 'Unable to initialize simulator: ' + error.message; console.error(error); }
