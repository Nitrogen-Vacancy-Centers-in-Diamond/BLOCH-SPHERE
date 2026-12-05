const TAU = 2 * Math.PI;
export const GAMMA = 28.024; // MHz/mT
export const D = 2870; // MHz

export function stateToBloch(theta, phi) {
  const t = theta * Math.PI / 180;
  const p = phi * Math.PI / 180;
  return {x: Math.sin(t) * Math.cos(p), y: Math.sin(t) * Math.sin(p), z: Math.cos(t)};
}

export function probabilities({z}) {
  const p0 = Math.min(1, Math.max(0, (1 + z) / 2));
  return {p0, p1: 1 - p0};
}

// H/h in MHz. The lower off-diagonal element is the conjugate of q.
function hamiltonian(h11, re, im = 0) {
  return {h00: 0, h11, q: {re, im}};
}

function driveTerms({drive, detuning, b1, phase}) {
  return {f0: drive + detuning, omega: GAMMA * b1 / Math.SQRT2, phi: phase * Math.PI / 180};
}

export function laboratoryHamiltonian(parameters, time = parameters.time ?? 0) {
  const {f0, omega, phi} = driveTerms(parameters);
  return hamiltonian(f0, omega * Math.cos(TAU * parameters.drive * time + phi));
}

export function rotatingHamiltonian(parameters, time = parameters.time ?? 0) {
  const {omega, phi} = driveTerms(parameters);
  const counter = 2 * TAU * parameters.drive * time + phi;
  return hamiltonian(parameters.detuning,
    omega / 2 * (Math.cos(phi) + Math.cos(counter)),
    omega / 2 * (Math.sin(phi) - Math.sin(counter)));
}

export function rwaHamiltonian(parameters) {
  const {omega, phi} = driveTerms(parameters);
  return hamiltonian(parameters.detuning, omega / 2 * Math.cos(phi), omega / 2 * Math.sin(phi));
}

export function hamiltonianToAxis({h00, h11, q}) {
  return {x: 2 * q.re, y: -2 * q.im, z: h00 - h11};
}

function rotate({x, y, z}, nx, ny, nz, time) {
  const rate = Math.hypot(nx, ny, nz);
  if (!rate || !time) return {x, y, z};
  const a = nx / rate, b = ny / rate, c = nz / rate;
  const angle = TAU * rate * time;
  const cosine = Math.cos(angle), sine = Math.sin(angle);
  const projection = (a * x + b * y + c * z) * (1 - cosine);
  return {
    x: x * cosine + (b * z - c * y) * sine + a * projection,
    y: y * cosine + (c * x - a * z) * sine + b * projection,
    z: z * cosine + (a * y - b * x) * sine + c * projection,
  };
}

export function frequencyBound(parameters) {
  const {f0, omega} = driveTerms(parameters);
  return Math.max(1, 2 * Math.abs(parameters.drive), Math.hypot(2 * omega, f0),
    Math.hypot(2 * omega, parameters.detuning));
}

export const STEPS_PER_CYCLE = 96;
const gauss = Math.sqrt(3) / 6;
const early = 0.25 + gauss;
const late = 0.25 - gauss;

// Fourth-order commutator-free integration of dr/dt = 2π n(t) × r.
// Each Gauss step composes two rotations, preserving the Bloch norm.
export function solveNumerically(initial, axisAt, start, end, steps) {
  let state = initial;
  const step = (end - start) / steps;
  for (let index = 0; index < steps; index++) {
    const t = start + (index + 0.5) * step;
    const a = axisAt(t - gauss * step);
    const b = axisAt(t + gauss * step);
    state = rotate(state, early * a.x + late * b.x, early * a.y + late * b.y,
      early * a.z + late * b.z, step);
    state = rotate(state, late * a.x + early * b.x, late * a.y + early * b.y,
      late * a.z + early * b.z, step);
  }
  return state;
}

function evolveDynamic(hamiltonianAt, initial, parameters, start, end, maxStep) {
  if (start === end) return initial;
  return solveNumerically(initial, time => hamiltonianToAxis(hamiltonianAt(parameters, time)),
    start, end, Math.ceil(Math.abs(end - start) / maxStep));
}

export function evolveLaboratory(initial, parameters, end = parameters.time ?? 0, start = 0,
  maxStep = 1 / (STEPS_PER_CYCLE * frequencyBound(parameters))) {
  return evolveDynamic(laboratoryHamiltonian, initial, parameters, start, end, maxStep);
}

export function evolveRotating(initial, parameters, end = parameters.time ?? 0, start = 0,
  maxStep = 1 / (STEPS_PER_CYCLE * frequencyBound(parameters))) {
  return evolveDynamic(rotatingHamiltonian, initial, parameters, start, end, maxStep);
}

export function evolveRWA(initial, parameters, time = parameters.time ?? 0) {
  const {x, y, z} = hamiltonianToAxis(rwaHamiltonian(parameters));
  return rotate(initial, x, y, z, time);
}
