// Angles are supplied in degrees; coordinates use the standard quantum convention.
export function stateToBloch(theta, phi) {
  const t = theta * Math.PI / 180, p = phi * Math.PI / 180;
  return {x: Math.sin(t)*Math.cos(p), y: Math.sin(t)*Math.sin(p), z: Math.cos(t)};
}
export function probabilities({z}) {
  const p0 = (1+z)/2;
  return {p0, p1: 1-p0};
}

// Frequencies are in MHz, time in microseconds, and drive phase in degrees.
// A circular transverse drive gives a static rotating-frame axis with
// detuning = qubit frequency - drive frequency.
export function evolveBloch(initial, {rabi, detuning, drive, phase, time}) {
  const radians = phase * Math.PI / 180;
  const rate = Math.hypot(rabi, detuning);
  let rotating = initial;

  if (rate > 0) {
    const nx = rabi * Math.cos(radians) / rate;
    const ny = rabi * Math.sin(radians) / rate;
    const nz = detuning / rate;
    const {x, y, z} = initial;
    const angle = 2 * Math.PI * rate * time;
    const cos = Math.cos(angle);
    const sin = Math.sin(angle);
    const projection = (nx * x + ny * y + nz * z) * (1 - cos);

    // Rodrigues' rotation formula about the effective field.
    rotating = {
      x: x * cos + (ny * z - nz * y) * sin + nx * projection,
      y: y * cos + (nz * x - nx * z) * sin + ny * projection,
      z: z * cos + (nx * y - ny * x) * sin + nz * projection,
    };
  }

  const labAngle = 2 * Math.PI * drive * time;
  const cos = Math.cos(labAngle);
  const sin = Math.sin(labAngle);
  const {x, y, z} = rotating;
  return {rotating, lab: {x: x * cos - y * sin, y: x * sin + y * cos, z}};
}

export function larmorAngularFrequency({drive, detuning}) {
  return 2 * Math.PI * (drive + detuning);
}

export function sampleTrajectory(initial, parameters, frame) {
  const {time, drive, detuning, rabi} = parameters;
  if (time === 0) return [];

  const effectiveFrequency = Math.hypot(rabi, detuning);
  const frequency = effectiveFrequency + (frame === 'lab' ? drive : 0);
  // Use up to 48 segments per turn, with a ceiling for long, fast playback.
  const segments = Math.min(65536, Math.max(32, Math.ceil(48 * frequency * time)));
  const sample = {...parameters};
  return Array.from({length: segments + 1}, (_, index) => {
    sample.time = index === segments ? time : time * index / segments;
    return evolveBloch(initial, sample)[frame];
  });
}

// Azimuth of the transverse drive in the lab, wrapped to one turn.
export function labDrivePhase({drive, phase, time}) {
  const degrees = phase + 360 * drive * time;
  return ((degrees % 360) + 360) % 360;
}
