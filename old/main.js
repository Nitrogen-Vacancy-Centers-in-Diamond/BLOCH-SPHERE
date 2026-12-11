import {
  D, GAMMA, STEPS_PER_CYCLE, stateToBloch, probabilities, frequencyBound,
  laboratoryHamiltonian, rotatingHamiltonian, rwaHamiltonian, hamiltonianToAxis,
  evolveLaboratory, evolveRotating, evolveRWA,
} from './physics.js?v=10';
import { createBlochSphere } from './bloch.js?v=8';

const byId = id => document.getElementById(id);
const modes = [
  {id: 'lab', hamiltonian: laboratoryHamiltonian, evolve: evolveLaboratory},
  {id: 'rotating', hamiltonian: rotatingHamiltonian, evolve: evolveRotating},
  {id: 'rwa', hamiltonian: rwaHamiltonian, evolve: evolveRWA},
];
const maxSegments = 131072;
const stepBudget = 12000000;
const playbackSecondsPerMicrosecond = 6;

function formatMatrix({h00, h11, q}) {
  const number = value => (Math.abs(value) < 0.0000005 ? 0 : value).toFixed(6);
  const real = number(q.re);
  const imaginary = number(Math.abs(q.im));
  const upper = real + (q.im < 0 ? ' − ' : ' + ') + imaginary + 'i';
  const lower = real + (q.im < 0 ? ' + ' : ' − ') + imaginary + 'i';
  return `⎡ ${number(h00).padStart(lower.length)}   ${upper.padStart(13)} ⎤\n` +
    `⎣ ${lower}   ${number(h11).padStart(upper.length)} ⎦`;
}

function initialize() {
  const view = createBlochSphere(byId('bloch-sphere'));
  const hamiltonianMode = byId('hamiltonian-mode');
  const matrix = byId('hamiltonian-matrix');
  const population = byId('population');
  let selectedMode = modes[0];

  const theta = byId('theta');
  const phi = byId('phi');
  const slider = byId('time');
  const play = byId('play-btn');
  const inputMode = byId('input-mode');
  const angularInputs = ['omega-r', 'omega-l', 'omega-mw'].map(byId);
  const [omegaR, omegaL, omegaMW] = angularInputs;
  const physicalInputs = ['drive', 'detuning', 'b1', 'rabi'].map(byId);
  const sharedInputs = ['phase', 'duration'].map(byId);
  const tau = 2 * Math.PI;
  const b1 = byId('b1');
  const rabi = byId('rabi');
  const drive = byId('drive');
  const detuning = byId('detuning');
  const rabiPerMillitesla = GAMMA / Math.SQRT2;
  rabi.max = Number(b1.max) * rabiPerMillitesla;
  rabi.value = b1.valueAsNumber * rabiPerMillitesla;
  let parameters;
  let duration;
  let segments;
  let rebuildRequest = null;
  let previewState = null;
  let playback = null;
  let playbackStart = null;
  let playbackIndex = 0;

  function draw() {
    const index = previewState ? 0 : slider.valueAsNumber;
    const time = previewState ? 0 : index / segments * duration;
    byId('time-value').textContent = previewState ? '0 µs (preview)' : time.toFixed(8) + ' µs';
    const state = previewState ?? selectedMode.points[index];
    const h = selectedMode.hamiltonian(parameters, time);
    view.updateVector(state);
    view.setTrajectoryLength(index + 1);
    view.updateRotationAxis(hamiltonianToAxis(h));
    matrix.textContent = formatMatrix(h);
    const {p0, p1} = probabilities(state);
    population.textContent = `P(|0⟩) ${(100 * p0).toFixed(2)}% · P(|1⟩) ${(100 * p1).toFixed(2)}%`;
    view.updateRotatingAxes(-2 * Math.PI * parameters.drive * time,
      selectedMode.id === 'lab' && byId('show-axes').checked);
  }

  function pause() {
    cancelAnimationFrame(playback);
    playback = null;
    playbackStart = null;
    play.textContent = 'Play';
  }

  function cancelRebuild() {
    if (rebuildRequest !== null) cancelAnimationFrame(rebuildRequest);
    rebuildRequest = null;
  }

  function previewInitialState() {
    pause();
    cancelRebuild();
    previewState = stateToBloch(theta.valueAsNumber, phi.valueAsNumber);
    byId('theta-value').textContent = theta.value + '°';
    byId('phi-value').textContent = phi.value + '°';
    byId('sampling').textContent = 'Initial-state preview. Trajectories update when you release the slider.';
    slider.disabled = play.disabled = true;
    if (parameters) draw();
  }

  function rebuild(resetTime = false) {
    previewInitialState();
    const angular = inputMode.value === 'angular';
    const activeInputs = angular ? angularInputs : physicalInputs;
    const invalid = [...activeInputs, ...sharedInputs].find(input => !input.validity.valid);
    byId('error').textContent = invalid ? 'Check ' + invalid.labels[0].textContent.trim() + '. Showing the last valid settings.' : '';
    const previousTime = segments && !resetTime ? slider.valueAsNumber / segments * duration : 0;
    const nextParameters = invalid ? parameters : {
      angular,
      drive: angular ? omegaMW.valueAsNumber / tau : drive.valueAsNumber,
      detuning: angular ? (omegaL.valueAsNumber - omegaMW.valueAsNumber) / tau : detuning.valueAsNumber,
      b1: angular ? omegaR.valueAsNumber / (tau * rabiPerMillitesla) : b1.valueAsNumber,
      phase: byId('phase').valueAsNumber,
      duration: byId('duration').valueAsNumber,
    };
    if (!nextParameters) return;
    parameters ??= nextParameters;
    const initial = previewState;
    draw();
    byId('sampling').textContent = 'Calculating trajectories…';
    const bound = frequencyBound(nextParameters);
    const desiredStepsPerUs = STEPS_PER_CYCLE * bound;
    const nextDuration = Math.min(nextParameters.duration, stepBudget / desiredStepsPerUs);
    const nextSegments = Math.min(maxSegments, Math.max(128, Math.ceil(16 * bound * nextDuration)));
    const dt = nextDuration / nextSegments;
    const maxStep = 1 / desiredStepsPerUs;
    const paths = modes.map(() => [initial]);
    let index = 1;

    function calculateFrame() {
      const deadline = performance.now() + 6;
      do {
        const end = index / nextSegments * nextDuration;
        const start = (index - 1) / nextSegments * nextDuration;
        for (const [modeIndex, mode] of modes.entries()) {
          const path = paths[modeIndex];
          path.push(mode.id === 'rwa' ? mode.evolve(initial, nextParameters, end) :
            mode.evolve(path[index - 1], nextParameters, end, start, maxStep));
        }
        index++;
      } while (index <= nextSegments && performance.now() < deadline);

      if (index <= nextSegments) {
        rebuildRequest = requestAnimationFrame(calculateFrame);
        return;
      }

      rebuildRequest = null;
      parameters = nextParameters;
      duration = nextDuration;
      segments = nextSegments;
      for (const [modeIndex, mode] of modes.entries()) {
        mode.points = paths[modeIndex];
      }
      view.updateTrajectory(selectedMode.points);
      const f0 = parameters.drive + parameters.detuning;
      const omega = rabiPerMillitesla * parameters.b1;
      byId('frequency-note').textContent = parameters.angular
        ? 'Angular detuning = Larmor − microwave' : 'f₀ = drive + detuning = D − γB₀';
      byId('frequencies').textContent = parameters.angular
        ? `Angular detuning ${(tau * parameters.detuning).toFixed(6)} rad/µs`
        : `f₀ ${f0.toFixed(6)} MHz · B₀ ${((D - f0) / GAMMA).toFixed(6)} mT`;
      if (!parameters.angular) {
        byId('frequencies').textContent += ` · ωR ${(tau * omega).toFixed(3)} · ωL ${(tau * f0).toFixed(2)} · ωMW ${(tau * parameters.drive).toFixed(2)} rad/µs`;
      }
      byId('sampling').textContent =
        (duration < parameters.duration ? `Window limited to ${duration.toFixed(6)} µs by the solver step budget. ` : '') +
        `${segments.toLocaleString()} display intervals, ${(dt * 1000).toPrecision(4)} ns apart. Solver steps ≤ ${(maxStep * 1000).toPrecision(4)} ns. ` +
        (segments === maxSegments ? 'Display sampling is capped and may miss fast oscillations. Shorten the window for finer scrubbing. ' : '') +
        `Playback takes ${playbackSecondsPerMicrosecond} seconds per simulated µs and skips samples between screen refreshes.`;
      slider.max = segments;
      slider.value = Math.min(segments, Math.round(previousTime / dt));
      slider.disabled = play.disabled = false;
      previewState = null;
      draw();
    }

    rebuildRequest = requestAnimationFrame(calculateFrame);
  }


  function tick(now) {
    playbackStart ??= now;
    const elapsed = (now - playbackStart) / (1000 * playbackSecondsPerMicrosecond);
    const index = Math.min(segments, playbackIndex + Math.floor(elapsed / duration * segments));
    slider.value = index;
    draw();
    if (index === segments) pause();
    else playback = requestAnimationFrame(tick);
  }

  play.addEventListener('click', () => {
    if (playback !== null) {
      pause();
      return;
    }
    playbackIndex = slider.valueAsNumber === segments ? 0 : slider.valueAsNumber;
    play.textContent = 'Pause';
    playback = requestAnimationFrame(tick);
  });
  byId('restart-btn').addEventListener('click', () => {
    pause();
    slider.value = 0;
    draw();
  });
  byId('reset-state-btn').addEventListener('click', () => {
    pause();
    theta.value = theta.defaultValue;
    phi.value = phi.defaultValue;
    rebuild(true);
  });
  byId('reset-view-btn').addEventListener('click', () => view.resetView());
  hamiltonianMode.addEventListener('change', () => {
    selectedMode = modes.find(mode => mode.id === hamiltonianMode.value);
    if (selectedMode.points) view.updateTrajectory(selectedMode.points);
    if (parameters) draw();
  });
  byId('show-axes').addEventListener('change', draw);
  slider.addEventListener('input', () => {
    pause();
    draw();
  });
  for (const input of [theta, phi]) {
    input.addEventListener('input', previewInitialState);
    input.addEventListener('change', () => rebuild());
  }
  b1.addEventListener('input', () => {
    if (b1.validity.valid) rabi.value = b1.valueAsNumber * rabiPerMillitesla;
  });
  rabi.addEventListener('input', () => {
    if (rabi.validity.valid) {
      b1.value = Math.min(Number(b1.max), rabi.valueAsNumber / rabiPerMillitesla);
    }
    rebuild();
  });
  byId('resonance-btn').addEventListener('click', () => {
    if (inputMode.value === 'angular') {
      if (!omegaL.validity.valid) {
        byId('error').textContent = 'Enter a valid Larmor frequency before setting resonance.';
        return;
      }
      omegaMW.value = omegaL.value;
      rebuild();
      return;
    }
    if (!drive.validity.valid || !detuning.validity.valid) {
      byId('error').textContent = 'Enter a valid drive frequency and detuning before setting resonance.';
      return;
    }
    const f0 = drive.valueAsNumber + detuning.valueAsNumber;
    if (f0 < Number(drive.min) || f0 > Number(drive.max)) {
      byId('error').textContent = 'The current qubit frequency is outside the drive frequency range.';
      return;
    }
    drive.value = f0;
    detuning.value = 0;
    rebuild();
  });
  for (const input of [...angularInputs, ...physicalInputs, ...sharedInputs]) {
    if (input !== rabi) input.addEventListener('input', () => rebuild());
  }

  function updateInputMode() {
    const angular = inputMode.value === 'angular';
    byId('angular-inputs').hidden = !angular;
    byId('physical-inputs').hidden = angular;
    rebuild();
  }

  inputMode.addEventListener('change', updateInputMode);
  updateInputMode();
}

try {
  initialize();
} catch (error) {
  byId('error').textContent = 'Unable to initialize the simulator. ' + error.message;
  console.error(error);
}
