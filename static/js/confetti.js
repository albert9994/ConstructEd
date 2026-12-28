/* Restrained confetti on a temporary canvas (honours "reduce motion"). */
"use strict";

function confetti(duration = 2600) {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const canvas = document.createElement("canvas");
  canvas.className = "confetti";
  canvas.setAttribute("aria-hidden", "true");
  canvas.width = window.innerWidth;
  canvas.height = window.innerHeight;
  document.body.append(canvas);
  const ctx = canvas.getContext("2d");
  const colors = ["#ffb000", "#2ee6a0", "#38d6f5", "#ff3b52", "#e6ebf2"];
  const pieces = Array.from({ length: 110 }, (_, i) => ({
    x: Math.random() * canvas.width,
    y: -20 - Math.random() * canvas.height * 0.5,
    vx: (Math.random() - 0.5) * 1.6,
    vy: 2.2 + Math.random() * 3,
    size: 5 + Math.random() * 6,
    turn: Math.random() * Math.PI,
    spin: (Math.random() - 0.5) * 0.25,
    color: colors[i % colors.length],
  }));
  const started = performance.now();
  (function frame(now) {
    const elapsed = now - started;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.globalAlpha = Math.min(1, Math.max(0, (duration - elapsed) / 600));
    for (const p of pieces) {
      p.x += p.vx;
      p.y += p.vy;
      p.turn += p.spin;
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.turn);
      ctx.fillStyle = p.color;
      ctx.fillRect(-p.size / 2, -p.size / 4, p.size, p.size / 2);
      ctx.restore();
    }
    if (elapsed < duration) requestAnimationFrame(frame);
    else canvas.remove();
  })(started);
}
