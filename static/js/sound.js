/* Short sounds synthesised with the Web Audio API: no audio files, works offline. */
"use strict";

const sound = (() => {
  let context = null;
  let muted = store.get("ce-muted") === "1";

  /* Browsers allow sound only after the user has touched the page. */
  function audio() {
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (muted || !Audio || (navigator.userActivation && !navigator.userActivation.hasBeenActive)) return null;
    context ||= new Audio();
    if (context.state !== "running") context.resume(); // iOS also has an "interrupted" state
    return context;
  }

  function tone(frequency, delay, duration, type = "sine", volume = 0.12, slideTo = 0) {
    const ctx = audio();
    if (!ctx) return;
    const start = ctx.currentTime + delay;
    const oscillator = ctx.createOscillator();
    const gain = ctx.createGain();
    oscillator.type = type;
    oscillator.frequency.setValueAtTime(frequency, start);
    if (slideTo) oscillator.frequency.exponentialRampToValueAtTime(slideTo, start + duration);
    gain.gain.setValueAtTime(0.0001, start);
    gain.gain.exponentialRampToValueAtTime(volume, start + 0.008);
    gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);
    oscillator.connect(gain).connect(ctx.destination);
    oscillator.start(start);
    oscillator.stop(start + duration + 0.02);
  }

  /* iOS Safari starts audio only from a gesture. Unlock it on the first tap anywhere, so sounds that
     arrive without a touch (the facilitator's broadcast) are heard. */
  function unlock() {
    const ctx = audio();
    if (!ctx || ctx.state === "running") return;
    const source = ctx.createBufferSource();
    source.buffer = ctx.createBuffer(1, 1, 22050); // one sample of silence
    source.connect(ctx.destination);
    source.start(0);
  }
  for (const type of ["pointerup", "touchend", "click", "keydown"]) document.addEventListener(type, unlock, { capture: true, passive: true });

  return {
    get muted() { return muted; },
    toggle() {
      muted = !muted;
      store.set("ce-muted", muted ? "1" : "0");
      if (!muted) this.click();
      return muted;
    },
    /* combination dial */
    click() { tone(1900, 0, 0.035, "square", 0.05); },
    /* terminal keypress under buttons */
    tick() { tone(2600, 0, 0.018, "square", 0.018); },
    /* clunk and chime: a lock or gate opening */
    open() {
      tone(160, 0, 0.11, "square", 0.14, 70);
      tone(880, 0.09, 0.35, "triangle");
      tone(1320, 0.17, 0.45, "triangle", 0.1);
    },
    /* wrong code, gentle */
    wrong() { tone(190, 0, 0.16, "sine", 0.14, 140); tone(150, 0.18, 0.22, "sine", 0.12, 110); },
    /* two short radio beeps: a message from the facilitator */
    radio() { tone(1050, 0, 0.08, "square", 0.05); tone(1400, 0.12, 0.1, "square", 0.05); },
    /* low double pulse: the clock changed phase or a mission is launching */
    alert() { tone(330, 0, 0.14, "sawtooth", 0.06, 300); tone(330, 0.2, 0.18, "sawtooth", 0.06, 280); },
    /* dull thud: the verdict stamp */
    stamp() { tone(120, 0.12, 0.16, "sine", 0.2, 55); },
    /* victory chord */
    win() { [523, 659, 784, 1047].forEach((f, i) => tone(f, i * 0.09, 0.7, "triangle", 0.09)); },
  };
})();
