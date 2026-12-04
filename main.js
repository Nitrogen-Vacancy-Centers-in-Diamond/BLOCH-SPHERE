import { stateToBloch, probabilities, evolveBloch, larmorAngularFrequency, sampleTrajectory, labDrivePhase } from './physics.js?v=9';
import { createBlochSphere } from './bloch.js?v=7';

const byId = id => document.getElementById(id);

try {
  const view = createBlochSphere(byId('bloch-container'));
  const theta = byId('theta');
  const phi = byId('phi');
  const frame = byId('frame');
  const time = byId('time');
  const play = byId('play-btn');
  const larmor = byId('larmor-value');
  const drive = byId('drive');
  const detuning = byId('detuning');
  const driveInputs = ['rabi', 'detuning', 'drive', 'phase'].map(byId);
  let animation = null;
  let previous = null;
  let elapsed = 0;
  const parameters = Object.fromEntries(driveInputs.map(input => [input.id, Number(input.defaultValue)]));

  function update() {
    const inLab = frame.value === 'lab';
    byId('lab-controls').hidden = !inLab;
    byId('drive-legend').hidden = true;
    const initial = stateToBloch(theta.valueAsNumber, phi.valueAsNumber);
    byId('theta-value').textContent = theta.value + '°';
    byId('phi-value').textContent = phi.value + '°';
    byId('time-value').textContent = time.valueAsNumber.toFixed(3) + ' µs';

    const invalid = [...driveInputs, larmor].filter(input => !input.validity.valid);
    byId('error').textContent = invalid.length
      ? 'Using the last valid drive settings. Check ' +
        invalid.map(input => input.labels[0].textContent.trim()).join(', ') + '.'
      : '';
    if (!invalid.length) {
      for (const input of driveInputs) parameters[input.id] = input.valueAsNumber;
    }
    parameters.time = time.valueAsNumber;

    const phase = labDrivePhase(parameters);
    const showDrive = inLab && byId('show-drive').checked && parameters.rabi > 0;
    byId('lab-phase').textContent = (Math.round(phase * 10) % 3600 / 10).toFixed(1) + '°';
    byId('drive-legend').hidden = !showDrive;
    view.updateDriveDirection(phase, showDrive);
    const state = evolveBloch(initial, parameters)[frame.value];
    view.updateTrajectory(sampleTrajectory(initial, parameters, frame.value));
    const {p0, p1} = probabilities(state);
    view.updateStateVector(state);
    byId('coordinates').textContent =
      `x = ${state.x.toFixed(4)} · y = ${state.y.toFixed(4)} · z = ${state.z.toFixed(4)}`;
    byId('probabilities').textContent =
      `P(|0⟩) = ${(p0 * 100).toFixed(2)}% · P(|1⟩) = ${(p1 * 100).toFixed(2)}%`;
  }

  function pause() {
    cancelAnimationFrame(animation);
    animation = null;
    previous = null;
    play.textContent = 'Play';
  }

  function tick(now) {
    // Advance one simulated microsecond per four seconds of playback.
    elapsed = Math.min(Number(time.max), elapsed + (now - (previous ?? now)) / 4000);
    previous = now;
    time.value = elapsed;
    update();
    if (elapsed >= Number(time.max)) pause();
    else animation = requestAnimationFrame(tick);
  }

  play.addEventListener('click', () => {
    if (animation !== null) {
      pause();
      return;
    }
    elapsed = time.valueAsNumber >= Number(time.max) ? 0 : time.valueAsNumber;
    play.textContent = 'Pause';
    animation = requestAnimationFrame(tick);
  });
  function rewind() {
    pause();
    time.value = 0;
    update();
  }

  function syncLarmor() {
    if (!drive.validity.valid || !detuning.validity.valid) return;
    larmor.value = Number(larmorAngularFrequency({
      drive: drive.valueAsNumber,
      detuning: detuning.valueAsNumber,
    }).toFixed(9));
  }

  larmor.addEventListener('input', () => {
    if (larmor.validity.valid && drive.validity.valid) {
      const delta = larmor.valueAsNumber / (2 * Math.PI) - drive.valueAsNumber;
      detuning.value = Number(delta.toFixed(9));
    }
    update();
  });
  [drive, detuning].forEach(input => input.addEventListener('input', syncLarmor));
  [theta, phi, ...driveInputs].forEach(input => input.addEventListener('input', update));
  frame.addEventListener('change', update);
  byId('show-drive').addEventListener('change', update);
  time.addEventListener('input', () => {
    elapsed = time.valueAsNumber;
    update();
  });
  byId('restart-btn').addEventListener('click', rewind);
  byId('reset-view-btn').addEventListener('click', () => view.resetView());
  byId('reset-state-btn').addEventListener('click', () => {
    theta.value = 45;
    phi.value = 30;
    rewind();
  });
  update();
} catch (error) {
  byId('error').textContent = 'Unable to initialize 3D rendering: ' + error.message;
  console.error(error);
}
