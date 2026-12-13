import React, { useEffect, useRef } from 'react';

interface AgentTopologyCanvasProps {
  activeIndex?: number;
  onNodeSelect?: (index: number) => void;
  className?: string;
}

export const AgentTopologyCanvas: React.FC<AgentTopologyCanvasProps> = ({
  activeIndex = 0,
  onNodeSelect,
  className = '',
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const activeRef = useRef(activeIndex);
  activeRef.current = activeIndex;

  useEffect(() => {
    const canvas = canvasRef.current;
    const container = containerRef.current;
    if (!canvas || !container) return;
    const context = canvas.getContext('2d');
    if (!context) return;
    const cv: HTMLCanvasElement = canvas;
    const wrap: HTMLDivElement = container;
    const ctx: CanvasRenderingContext2D = context;

    const names = ['DETECT', 'ENRICH', 'INVESTIGATE', 'ASSESS', 'RESPOND'];
    const jit = [
      [0, 0],
      [0.02, -0.03],
      [-0.02, 0.02],
      [0.03, 0.02],
      [-0.03, -0.02],
      [0.02, 0.03],
      [-0.02, -0.01],
    ];
    const nodes = names.map((n, i) => ({
      name: n,
      a: 0,
      x: 0,
      y: 0,
      ang: -Math.PI / 2 + (i * 2 * Math.PI) / names.length,
    }));
    const core = { x: 0, y: 0 };
    let W = 0;
    let H = 0;
    let dpr = 1;
    let STEP = 9;
    let dots: number[] = [];
    let running = true;
    let last = performance.now();
    let t = 0;
    let hover = -1;
    const ptr = { on: false, x: 0, y: 0 };
    const packets: Array<{ a: { x: number; y: number }; b: { x: number; y: number }; p: number; s: number }> = [];
    let spawnT = 0;
    let burstT = 0;
    const bk: [number[], number[], number[], number[]] = [[], [], [], []];
    const cols = [
      'rgba(232,130,26,.2)',
      'rgba(232,130,26,.42)',
      'rgba(240,160,50,.74)',
      'rgba(255,198,112,.96)',
    ];

    function layout() {
      core.x = W / 2;
      core.y = H / 2;
      const rx = W * 0.34;
      const ry = H * 0.32;
      nodes.forEach((n, i) => {
        n.x = core.x + Math.cos(n.ang) * rx + jit[i][0] * W;
        n.y = core.y + Math.sin(n.ang) * ry + jit[i][1] * H;
      });
      dots = [];
      const off = STEP / 2;
      for (let y = off; y < H; y += STEP) {
        for (let x = off; x < W; x += STEP) {
          dots.push(x, y);
        }
      }
    }

    function resize() {
      const r = wrap.getBoundingClientRect();
      if (!r.width || !r.height) return;
      dpr = Math.min(2, window.devicePixelRatio || 1);
      W = r.width;
      H = r.height;
      cv.width = Math.round(W * dpr);
      cv.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      STEP = W < 420 ? 8 : 9;
      layout();
    }

    const ro = new ResizeObserver(resize);
    ro.observe(wrap);

    function spawn(a: { x: number; y: number }, b: { x: number; y: number }, speed?: number) {
      packets.push({ a, b, p: 0, s: speed || 0.0009 });
    }

    function lerp(a: number, b: number, factor: number) {
      return a + (b - a) * factor;
    }

    function edgePt(a: { x: number; y: number }, b: { x: number; y: number }, p: number): [number, number] {
      return [lerp(a.x, b.x, p), lerp(a.y, b.y, p)];
    }

    function draw(dt: number) {
      ctx.clearRect(0, 0, W, H);
      const curActive = activeRef.current;
      const k = 1 - Math.pow(0.0008, dt / 1000);
      nodes.forEach((n, i) => {
        const tgt = i === curActive ? 1 : 0;
        n.a = lerp(n.a, tgt, k);
      });
      for (let b = 0; b < 4; b++) bk[b].length = 0;
      const sw = (((t * 0.16) % 1.4) - 0.2) * H;
      const coreS = 2 * 70 * 70;

      for (let q = 0; q < dots.length; q += 2) {
        const x = dots[q];
        const y = dots[q + 1];
        let v = 0.15 + 0.1 * Math.sin(x * 0.04 + t * 0.7) * Math.sin(y * 0.045 - t * 0.55);
        let dx = x - core.x;
        let dy = y - core.y;
        let d2 = dx * dx + dy * dy;
        if (d2 < coreS * 9) v += 0.5 * Math.exp(-d2 / coreS) * (0.82 + 0.18 * Math.sin(t * 2));
        for (let n = 0; n < nodes.length; n++) {
          const nd = nodes[n];
          const s = 46 + nd.a * 30;
          dx = x - nd.x;
          dy = y - nd.y;
          d2 = dx * dx + dy * dy;
          if (d2 < s * s * 9) v += (0.16 + 0.78 * nd.a) * Math.exp(-d2 / (2 * s * s));
        }
        const ds = y - sw;
        v += 0.26 * Math.exp(-(ds * ds) / 800);
        if (ptr.on) {
          dx = x - ptr.x;
          dy = y - ptr.y;
          d2 = dx * dx + dy * dy;
          if (d2 < 26000) v += 0.55 * Math.exp(-d2 / 3600);
        }
        v = v < 0 ? 0 : v > 1 ? 1 : v;
        const lv = v < 0.22 ? 0 : v < 0.4 ? 1 : v < 0.62 ? 2 : 3;
        const r = 0.55 + v * 1.9;
        const arr = bk[lv];
        arr.push(x, y, r);
      }

      for (let b = 0; b < 4; b++) {
        const arr = bk[b];
        if (!arr.length) continue;
        ctx.fillStyle = cols[b];
        ctx.beginPath();
        for (let i = 0; i < arr.length; i += 3) {
          ctx.moveTo(arr[i] + arr[i + 2], arr[i + 1]);
          ctx.arc(arr[i], arr[i + 1], arr[i + 2], 0, 6.2832);
        }
        ctx.fill();
      }

      /* ring edges */
      ctx.lineWidth = 1;
      ctx.setLineDash([2, 5]);
      ctx.strokeStyle = 'rgba(255,255,255,.08)';
      ctx.beginPath();
      for (let i = 0; i < nodes.length; i++) {
        const a = nodes[i];
        const b = nodes[(i + 1) % nodes.length];
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
      }
      ctx.stroke();
      ctx.setLineDash([]);

      /* core edges */
      nodes.forEach((n) => {
        ctx.strokeStyle = 'rgba(255,255,255,.1)';
        ctx.beginPath();
        ctx.moveTo(core.x, core.y);
        ctx.lineTo(n.x, n.y);
        ctx.stroke();
        if (n.a > 0.02) {
          ctx.strokeStyle = `rgba(232,130,26,${(0.8 * n.a).toFixed(3)})`;
          ctx.beginPath();
          ctx.moveTo(core.x, core.y);
          ctx.lineTo(n.x, n.y);
          ctx.stroke();
        }
      });

      /* packets */
      for (let i = packets.length - 1; i >= 0; i--) {
        const pk = packets[i];
        pk.p += pk.s * dt;
        if (pk.p >= 1) {
          packets.splice(i, 1);
          continue;
        }
        const e = pk.p < 0.5 ? 2 * pk.p * pk.p : 1 - Math.pow(-2 * pk.p + 2, 2) / 2;
        const [px, py] = edgePt(pk.a, pk.b, e);
        ctx.fillStyle = `rgba(255,214,150,${(0.95 * Math.sin(pk.p * Math.PI)).toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(px, py, 2.1, 0, 6.2832);
        ctx.fill();
      }

      /* active effects */
      const an = nodes[curActive];
      if (an && an.a > 0.03) {
        const ph = (t * 0.8) % 1;
        ctx.lineWidth = 1;
        ctx.strokeStyle = `rgba(232,130,26,${((1 - ph) * 0.55 * an.a).toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(an.x, an.y, 10 + ph * 28, 0, 6.2832);
        ctx.stroke();

        if (curActive === 0) {
          for (let q = 0; q < 2; q++) {
            const p2 = (t * 0.6 + q * 0.5) % 1;
            ctx.strokeStyle = `rgba(232,130,26,${((1 - p2) * 0.25 * an.a).toFixed(3)})`;
            ctx.beginPath();
            ctx.arc(an.x, an.y, 12 + p2 * 70, 0, 6.2832);
            ctx.stroke();
          }
        }
        if (curActive === 2) {
          ctx.fillStyle = `rgba(91,141,239,${(0.9 * an.a).toFixed(3)})`;
          for (let q = 0; q < 6; q++) {
            const ang = t * 1.2 + (q * Math.PI) / 3;
            ctx.beginPath();
            ctx.arc(an.x + Math.cos(ang) * 24, an.y + Math.sin(ang) * 24, 1.8, 0, 6.2832);
            ctx.fill();
          }
        }
      }

      /* core */
      ctx.lineWidth = 1;
      ctx.fillStyle = '#0a0a0a';
      ctx.strokeStyle = 'rgba(255,255,255,.55)';
      ctx.beginPath();
      ctx.arc(core.x, core.y, 14, 0, 6.2832);
      ctx.fill();
      ctx.stroke();

      ctx.setLineDash([3, 5]);
      ctx.lineDashOffset = -t * 12;
      ctx.strokeStyle = 'rgba(232,130,26,.65)';
      ctx.beginPath();
      ctx.arc(core.x, core.y, 25, 0, 6.2832);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.fillStyle = '#e8821a';
      ctx.beginPath();
      ctx.arc(core.x, core.y, 4, 0, 6.2832);
      ctx.fill();

      /* nodes + labels */
      ctx.font = '500 9.5px "JetBrains Mono", ui-monospace, monospace';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      nodes.forEach((n, i) => {
        const a = n.a;
        const r = 6 + a * 2 + (hover === i ? 1.5 : 0);
        ctx.fillStyle = '#0a0a0a';
        ctx.strokeStyle = a > 0.5 ? '#e8821a' : `rgba(255,255,255,${(0.5 - a * 0.2).toFixed(3)})`;
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.arc(n.x, n.y, r, 0, 6.2832);
        ctx.fill();
        ctx.stroke();

        if (a > 0.02) {
          ctx.fillStyle = `rgba(232,130,26,${a.toFixed(3)})`;
          ctx.beginPath();
          ctx.arc(n.x, n.y, 2.4, 0, 6.2832);
          ctx.fill();
        }

        const txt = `${String(i + 1).padStart(2, '0')} ${n.name}`;
        const ly = n.y + (i === 0 ? -19 : 20);
        const tw = ctx.measureText(txt).width;
        ctx.fillStyle = 'rgba(10,10,10,.78)';
        ctx.fillRect(n.x - tw / 2 - 4, ly - 8, tw + 8, 16);
        ctx.fillStyle = a > 0.5 ? '#e8821a' : 'rgba(255,255,255,.5)';
        ctx.fillText(txt, n.x, ly);
      });

      const ot = 'ORCHESTRATOR';
      const ow = ctx.measureText(ot).width;
      ctx.fillStyle = 'rgba(10,10,10,.8)';
      ctx.fillRect(core.x - ow / 2 - 4, core.y + 33, ow + 8, 16);
      ctx.fillStyle = 'rgba(255,255,255,.6)';
      ctx.fillText(ot, core.x, core.y + 41);
    }

    let animId: number;
    function frame(now: number) {
      if (!running) return;
      animId = requestAnimationFrame(frame);
      const dt = Math.min(50, now - last);
      last = now;
      t += dt / 1000;
      spawnT += dt;
      burstT += dt;

      if (spawnT > 420) {
        spawnT = 0;
        const n = nodes[Math.floor(Math.random() * nodes.length)];
        Math.random() < 0.5 ? spawn(core, n) : spawn(n, core);
      }
      if (burstT > 520) {
        burstT = 0;
        const act = activeRef.current;
        spawn(core, nodes[act], 0.0013);
        spawn(nodes[act], nodes[(act + 1) % nodes.length], 0.001);
      }
      draw(dt);
    }

    function hit(e: PointerEvent | React.PointerEvent) {
      const r = wrap.getBoundingClientRect();
      ptr.x = e.clientX - r.left;
      ptr.y = e.clientY - r.top;
      let h = -1;
      let best = 26;
      nodes.forEach((n, i) => {
        const d = Math.hypot(n.x - ptr.x, n.y - ptr.y);
        if (d < best) {
          best = d;
          h = i;
        }
      });
      hover = h;
      wrap.classList.toggle('is-node', h > -1);
      if (h > -1 && onNodeSelect) {
        onNodeSelect(h);
      }
    }

    const onPointerMove = (e: PointerEvent) => {
      ptr.on = true;
      hit(e);
    };
    const onPointerLeave = () => {
      ptr.on = false;
      hover = -1;
      wrap.classList.remove('is-node');
    };
    const onClick = (e: MouseEvent) => {
      hit(e as any);
    };

    wrap.addEventListener('pointermove', onPointerMove);
    wrap.addEventListener('pointerleave', onPointerLeave);
    wrap.addEventListener('click', onClick);

    resize();
    animId = requestAnimationFrame(frame);

    return () => {
      running = false;
      cancelAnimationFrame(animId);
      ro.disconnect();
      wrap.removeEventListener('pointermove', onPointerMove);
      wrap.removeEventListener('pointerleave', onPointerLeave);
      wrap.removeEventListener('click', onClick);
    };
  }, [onNodeSelect]);

  return (
    <div
      ref={containerRef}
      className={`relative flex-1 min-h-[440px] w-full [mask-image:linear-gradient(to_bottom,transparent,#000_7%,#000_93%,transparent)] ${className}`}
    >
      <canvas
        ref={canvasRef}
        className="absolute inset-0 w-full h-full block opacity-100 transition-opacity duration-1000 touch-pan-y"
        role="img"
        aria-label="Interactive graph of Sentinel orchestrator coordinating security agents"
      />
    </div>
  );
};

