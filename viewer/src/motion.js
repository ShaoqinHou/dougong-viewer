// motion.js — frame-rate-independent viewer playback math.

export const ASSEMBLY_RATE = 0.192;  // progress/second; former 0.0032 @ 60 Hz
export const GUIDE_INTERVAL = 1.1;   // seconds per named component

export function advanceAssembly(t, direction, elapsed,
                                rate = ASSEMBLY_RATE) {
  const raw = t + Math.sign(direction || 1) * rate * Math.max(0, elapsed);
  const value = Math.max(0, Math.min(1, raw));
  return { value, done: raw <= 0 || raw >= 1 };
}

export function advanceGuide(step, count, accumulator, elapsed,
                             interval = GUIDE_INTERVAL) {
  let acc = Math.max(0, accumulator) + Math.max(0, elapsed);
  let next = step;
  while (acc >= interval && next < count) {
    acc -= interval;
    next += 1;
  }
  const done = next >= count;
  return { step: next, accumulator: done ? 0 : acc, done };
}
