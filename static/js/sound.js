/* Sunete scurte sintetizate cu Web Audio API: fără fișiere audio, merge offline. */
"use strict";

const sound = (() => {
  let context = null;
  let muted = store.get("ce-muted") === "1";

  /* Browserele permit sunet doar după ce utilizatorul a atins pagina. */
  function audio() {
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (muted || !Audio || (navigator.userActivation && !navigator.userActivation.hasBeenActive)) return null;
    context ||= new Audio();
    if (context.state !== "running") context.resume(); // iOS are și starea „interrupted”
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

  /* iOS Safari pornește sunetul doar dintr-un gest. Îl deblocăm la primul tap oriunde pe pagină,
     ca sunetele venite fără atingere (mesajul organizatorului) să se audă. */
  function unlock() {
    const ctx = audio();
    if (!ctx || ctx.state === "running") return;
    const source = ctx.createBufferSource();
    source.buffer = ctx.createBuffer(1, 1, 22050); // o mostră de liniște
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
    /* rotița de cifru */
    click() { tone(1900, 0, 0.035, "square", 0.05); },
    /* clanc și clinchet: cufăr sau lacăt deschis */
    open() {
      tone(160, 0, 0.11, "square", 0.14, 70);
      tone(880, 0.09, 0.35, "triangle");
      tone(1320, 0.17, 0.45, "triangle", 0.1);
    },
    /* cod greșit, blând */
    wrong() { tone(190, 0, 0.16, "sine", 0.14, 140); tone(150, 0.18, 0.22, "sine", 0.12, 110); },
    /* două bipuri scurte, ca la stație: mesaj de la organizator */
    radio() { tone(1050, 0, 0.08, "square", 0.05); tone(1400, 0.12, 0.1, "square", 0.05); },
    /* acord de victorie */
    win() { [523, 659, 784, 1047].forEach((f, i) => tone(f, i * 0.09, 0.7, "triangle", 0.09)); },
  };
})();
