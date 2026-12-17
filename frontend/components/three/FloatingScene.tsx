"use client";

/**
 * The RevoCart device: a procedurally modelled phone (no external model files needed).
 * Rendered with React Three Fiber. Import <Scene3D /> (the SSR-safe wrapper), never this file directly.
 *
 * Why it looks real instead of "floating blob":
 *  - physically based materials lit by a studio environment built from Lightformers (no HDR download),
 *  - a live screen drawn on a canvas texture that reflects the user's auth state (see sceneStore.ts),
 *  - motion with intent: turntable while idle, faces the user while typing, full spin on success, shake on error.
 */
import { ContactShadows, Environment, Lightformer, RoundedBox } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import { CanvasTexture, MathUtils, SRGBColorSpace, type Group, type Mesh, type MeshBasicMaterial } from "three";

import { useScene, type Mood } from "./sceneStore";

const W = 1.5;
const H = 3.1;
const D = 0.17;
const SCREEN_W = 540;
const SCREEN_H = 1144;

const LABEL: Record<Mood, [string, string]> = {
  idle: ["LOCKED", "Sign in to continue"],
  focus: ["AUTHENTICATING", "Checking credentials"],
  otp: ["ENTER CODE", "6-digit code sent"],
  success: ["VERIFIED", "Identity confirmed"],
  error: ["ACCESS DENIED", "Check your details"],
  pending: ["IN REVIEW", "A reviewer has your file"],
};

function roundRect(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

const clamp01 = (v: number) => Math.min(Math.max(v, 0), 1);

/** Draws the phone's screen for the current mood. `t` = seconds since the mood changed, `time` = global seconds. */
function drawScreen(ctx: CanvasRenderingContext2D, mood: Mood, t: number, time: number) {
  const bone = "#ebe7df";
  const volt = "#d4ff3a";
  const cx = SCREEN_W / 2;
  const cy = SCREEN_H * 0.42;

  ctx.clearRect(0, 0, SCREEN_W, SCREEN_H);
  // bezel + display
  roundRect(ctx, 0, 0, SCREEN_W, SCREEN_H, 70);
  ctx.fillStyle = "#000";
  ctx.fill();
  roundRect(ctx, 12, 12, SCREEN_W - 24, SCREEN_H - 24, 60);
  ctx.fillStyle = "#0c0c0e";
  ctx.fill();

  ctx.save();
  roundRect(ctx, 12, 12, SCREEN_W - 24, SCREEN_H - 24, 60);
  ctx.clip();
  // faint blueprint grid
  ctx.strokeStyle = "rgba(235,231,223,0.05)";
  ctx.lineWidth = 1;
  for (let x = 0; x < SCREEN_W; x += 54) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, SCREEN_H);
    ctx.stroke();
  }
  for (let y = 0; y < SCREEN_H; y += 54) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(SCREEN_W, y);
    ctx.stroke();
  }
  ctx.restore();

  // dynamic island
  roundRect(ctx, cx - 62, 34, 124, 36, 18);
  ctx.fillStyle = "#000";
  ctx.fill();

  // status bar
  ctx.fillStyle = bone;
  ctx.font = "500 24px ui-monospace, Menlo, monospace";
  ctx.textAlign = "left";
  ctx.fillText("09:41", 56, 60);
  ctx.strokeStyle = bone;
  ctx.lineWidth = 2.5;
  roundRect(ctx, SCREEN_W - 118, 42, 46, 22, 6);
  ctx.stroke();
  ctx.fillStyle = bone;
  roundRect(ctx, SCREEN_W - 114, 46, 30, 14, 3);
  ctx.fill();

  // wordmark
  ctx.textAlign = "center";
  ctx.fillStyle = "rgba(235,231,223,0.55)";
  ctx.font = "500 20px ui-monospace, Menlo, monospace";
  ctx.fillText("R E V O C A R T", cx, 150);

  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  if (mood === "idle" || mood === "focus") {
    // padlock; shackle lifts while the user is typing
    const lift = mood === "focus" ? 16 + Math.sin(time * 4) * 2 : 0;
    ctx.strokeStyle = bone;
    ctx.lineWidth = 7;
    roundRect(ctx, cx - 58, cy - 6, 116, 92, 20);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(cx, cy - 6 - lift, 34, Math.PI, 0);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(cx - 34, cy - 6 - lift);
    ctx.lineTo(cx - 34, cy - 6);
    ctx.moveTo(cx + 34, cy - 6 - lift);
    ctx.lineTo(cx + 34, cy - 6 - (mood === "focus" ? 0 : 0));
    ctx.stroke();
    ctx.fillStyle = volt;
    ctx.beginPath();
    ctx.arc(cx, cy + 36, 9 + Math.sin(time * 3) * 1.2, 0, Math.PI * 2);
    ctx.fill();
  } else if (mood === "otp") {
    // six code cells filling in, with a blinking caret
    const filled = Math.floor((time * 1.2) % 7);
    const cell = 58;
    const gap = 12;
    const startX = cx - (6 * cell + 5 * gap) / 2;
    for (let i = 0; i < 6; i++) {
      const x = startX + i * (cell + gap);
      roundRect(ctx, x, cy - 40, cell, 82, 12);
      ctx.strokeStyle = i === filled ? volt : "rgba(235,231,223,0.35)";
      ctx.lineWidth = i === filled ? 4 : 2.5;
      ctx.stroke();
      if (i < filled) {
        ctx.fillStyle = bone;
        ctx.beginPath();
        ctx.arc(x + cell / 2, cy + 1, 7, 0, Math.PI * 2);
        ctx.fill();
      } else if (i === filled && Math.floor(time * 2) % 2 === 0) {
        ctx.fillStyle = volt;
        ctx.fillRect(x + cell / 2 - 1.5, cy - 18, 3, 38);
      }
    }
  } else if (mood === "success") {
    const ring = clamp01(t / 0.8);
    const check = clamp01((t - 0.45) / 0.45);
    ctx.lineWidth = 9;
    ctx.strokeStyle = volt;
    ctx.beginPath();
    ctx.arc(cx, cy + 20, 78, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * ring);
    ctx.stroke();
    const pts: Array<[number, number]> = [
      [cx - 36, cy + 22],
      [cx - 10, cy + 50],
      [cx + 40, cy - 8],
    ];
    ctx.beginPath();
    ctx.moveTo(...pts[0]);
    const seg1 = clamp01(check * 2);
    const seg2 = clamp01(check * 2 - 1);
    ctx.lineTo(pts[0][0] + (pts[1][0] - pts[0][0]) * seg1, pts[0][1] + (pts[1][1] - pts[0][1]) * seg1);
    if (seg2 > 0) ctx.lineTo(pts[1][0] + (pts[2][0] - pts[1][0]) * seg2, pts[1][1] + (pts[2][1] - pts[1][1]) * seg2);
    ctx.stroke();
  } else if (mood === "error") {
    const p = clamp01(t / 0.3);
    ctx.lineWidth = 9;
    ctx.strokeStyle = "#ff6a55";
    ctx.beginPath();
    ctx.arc(cx, cy + 20, 78, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(cx - 30, cy - 10);
    ctx.lineTo(cx - 30 + 60 * p, cy - 10 + 60 * p);
    ctx.moveTo(cx + 30, cy - 10);
    ctx.lineTo(cx + 30 - 60 * p, cy - 10 + 60 * p);
    ctx.stroke();
  } else {
    // pending: spinner
    ctx.lineWidth = 8;
    ctx.strokeStyle = "rgba(235,231,223,0.14)";
    ctx.beginPath();
    ctx.arc(cx, cy + 20, 70, 0, Math.PI * 2);
    ctx.stroke();
    ctx.strokeStyle = "#ffb020";
    ctx.beginPath();
    const a = time * 3;
    ctx.arc(cx, cy + 20, 70, a, a + Math.PI * 1.1);
    ctx.stroke();
  }

  // labels
  const [title, sub] = LABEL[mood];
  ctx.textAlign = "center";
  ctx.fillStyle = mood === "success" ? volt : mood === "error" ? "#ff6a55" : bone;
  ctx.font = "600 34px ui-monospace, Menlo, monospace";
  ctx.fillText(title, cx, cy + 190);
  ctx.fillStyle = "rgba(235,231,223,0.55)";
  ctx.font = "400 26px ui-sans-serif, system-ui, sans-serif";
  ctx.fillText(sub, cx, cy + 236);

  // bottom data rows
  ctx.textAlign = "left";
  ctx.font = "500 20px ui-monospace, Menlo, monospace";
  const rows: Array<[string, string]> = [
    ["CHANNEL", "TLS 1.3"],
    ["TOKEN", "JWT 15m"],
    ["KYC", mood === "success" ? "READY" : mood === "pending" ? "REVIEW" : "OPEN"],
  ];
  rows.forEach(([k, v], i) => {
    const y = SCREEN_H - 240 + i * 40;
    ctx.fillStyle = "rgba(235,231,223,0.4)";
    ctx.fillText(k, 64, y);
    ctx.textAlign = "right";
    ctx.fillStyle = bone;
    ctx.fillText(v, SCREEN_W - 64, y);
    ctx.textAlign = "left";
    ctx.strokeStyle = "rgba(235,231,223,0.1)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(64, y + 14);
    ctx.lineTo(SCREEN_W - 64, y + 14);
    ctx.stroke();
  });

  // home indicator
  roundRect(ctx, cx - 80, SCREEN_H - 44, 160, 7, 3.5);
  ctx.fillStyle = "rgba(235,231,223,0.5)";
  ctx.fill();
}

function Lens({ x, y, z }: { x: number; y: number; z: number }) {
  return (
    <group position={[x, y, z]} rotation={[Math.PI / 2, 0, 0]}>
      <mesh>
        <cylinderGeometry args={[0.135, 0.135, 0.035, 48]} />
        <meshStandardMaterial color="#7a7977" metalness={1} roughness={0.25} />
      </mesh>
      <mesh position={[0, -0.02, 0]}>
        <cylinderGeometry args={[0.1, 0.1, 0.03, 48]} />
        <meshPhysicalMaterial color="#050507" metalness={0.2} roughness={0.05} clearcoat={1} clearcoatRoughness={0.03} envMapIntensity={2} />
      </mesh>
      <mesh position={[0, -0.036, 0]}>
        <cylinderGeometry args={[0.045, 0.045, 0.004, 32]} />
        <meshBasicMaterial color="#1b2330" />
      </mesh>
    </group>
  );
}

function Device({ variant }: { variant: "auth" | "hero" }) {
  const group = useRef<Group>(null);
  const spin = useRef(0);
  const shake = useRef(0);
  const lastPulse = useRef(-1);
  const lastDraw = useRef(0);
  const screenMat = useRef<MeshBasicMaterial>(null);
  const ringA = useRef<Mesh>(null);
  const ringB = useRef<Mesh>(null);
  const { viewport } = useThree();

  const { canvas, ctx, texture } = useMemo(() => {
    const canvas = document.createElement("canvas");
    canvas.width = SCREEN_W;
    canvas.height = SCREEN_H;
    const ctx = canvas.getContext("2d")!;
    const texture = new CanvasTexture(canvas);
    texture.colorSpace = SRGBColorSpace;
    texture.anisotropy = 8;
    return { canvas, ctx, texture };
  }, []);

  useEffect(() => () => texture.dispose(), [texture]);

  useFrame((state, dt) => {
    const g = group.current;
    if (!g) return;
    const s = useScene.getState();
    const now = performance.now() / 1000;
    const t = now - s.changedAt;
    const time = state.clock.elapsedTime;

    // one-shot reactions when the mood (re)triggers
    if (lastPulse.current !== s.pulse) {
      lastPulse.current = s.pulse;
      if (s.mood === "success") spin.current = Math.PI * 2;
      if (s.mood === "error") shake.current = 1;
    }
    spin.current = MathUtils.damp(spin.current, 0, 2.4, dt);
    shake.current = MathUtils.damp(shake.current, 0, 5, dt);

    const px = state.pointer.x;
    const py = state.pointer.y;
    let targetY = 0;
    let targetX = 0;
    switch (s.mood) {
      case "idle":
        targetY = Math.sin(time * 0.38) * 0.55 + 0.35 + px * 0.25;
        break;
      case "focus":
        targetY = 0.14 + px * 0.2;
        break;
      case "otp":
        targetY = Math.sin(time * 0.8) * 0.12 + px * 0.15;
        break;
      case "success":
        targetY = 0.18;
        break;
      case "error":
        targetY = 0.1;
        break;
      case "pending":
        targetY = Math.sin(time * 0.5) * 0.3;
        break;
    }
    targetX = -py * 0.22;

    g.rotation.y = MathUtils.damp(g.rotation.y - spin.current, targetY, 4, dt) + spin.current;
    g.rotation.x = MathUtils.damp(g.rotation.x, targetX, 4, dt);
    g.position.y = Math.sin(time * 0.9) * 0.05;
    g.position.x = Math.sin(t * 60) * 0.07 * shake.current;

    // screen: redraw ~30fps
    if (now - lastDraw.current > 1 / 30) {
      lastDraw.current = now;
      drawScreen(ctx, s.mood, t, time);
      texture.needsUpdate = true;
    }

    // floor rings breathe with the mood
    const live = s.mood === "success" ? 1 : s.mood === "error" ? 0.15 : 0.5;
    const pulse = 1 + Math.sin(time * 1.6) * 0.015;
    if (ringA.current) {
      ringA.current.scale.setScalar(pulse);
      (ringA.current.material as MeshBasicMaterial).opacity = MathUtils.damp((ringA.current.material as MeshBasicMaterial).opacity, 0.5 * live, 4, dt);
    }
    if (ringB.current) {
      ringB.current.scale.setScalar(1 + Math.sin(time * 1.6 + 1) * 0.02);
      (ringB.current.material as MeshBasicMaterial).opacity = MathUtils.damp((ringB.current.material as MeshBasicMaterial).opacity, 0.22 * live, 4, dt);
    }
  });

  // viewport.height is a constant (world units visible at the camera distance); viewport.width grows with the
  // container's aspect ratio. So: height limits the size in wide boxes, width limits it in narrow ones.
  const hero = variant === "hero";
  const s = hero ? Math.min(viewport.height / 4.4, viewport.width / 9) : Math.min(viewport.height / 4.5, viewport.width / 3.6);

  return (
    <group scale={s} position={[hero ? viewport.width * 0.2 : 0, 0.32 * s, 0]}>
      <group ref={group}>
        {/* titanium frame */}
        <RoundedBox args={[W, H, D]} radius={0.22} smoothness={8}>
          <meshStandardMaterial color="#7b7a77" metalness={1} roughness={0.3} envMapIntensity={1.6} />
        </RoundedBox>
        {/* back glass */}
        <RoundedBox args={[W - 0.04, H - 0.04, 0.01]} radius={0.2} smoothness={6} position={[0, 0, -D / 2 - 0.002]}>
          <meshPhysicalMaterial color="#161618" metalness={0.15} roughness={0.38} clearcoat={0.6} clearcoatRoughness={0.25} envMapIntensity={1.2} />
        </RoundedBox>
        {/* camera plateau + lenses */}
        <RoundedBox args={[0.8, 0.8, 0.05]} radius={0.17} smoothness={5} position={[-0.3, 1.0, -D / 2 - 0.028]}>
          <meshPhysicalMaterial color="#1d1d20" metalness={0.3} roughness={0.2} clearcoat={1} clearcoatRoughness={0.1} />
        </RoundedBox>
        <Lens x={-0.47} y={1.17} z={-D / 2 - 0.07} />
        <Lens x={-0.47} y={0.83} z={-D / 2 - 0.07} />
        <Lens x={-0.17} y={1.0} z={-D / 2 - 0.07} />
        <mesh position={[-0.12, 1.28, -D / 2 - 0.06]} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.03, 0.03, 0.01, 24]} />
          <meshBasicMaterial color="#d9d3c2" />
        </mesh>
        {/* side buttons */}
        <RoundedBox args={[0.03, 0.42, 0.06]} radius={0.012} position={[W / 2 + 0.004, 0.55, 0]}>
          <meshStandardMaterial color="#7b7a77" metalness={1} roughness={0.32} />
        </RoundedBox>
        <RoundedBox args={[0.03, 0.26, 0.06]} radius={0.012} position={[-W / 2 - 0.004, 0.75, 0]}>
          <meshStandardMaterial color="#7b7a77" metalness={1} roughness={0.32} />
        </RoundedBox>
        <RoundedBox args={[0.03, 0.26, 0.06]} radius={0.012} position={[-W / 2 - 0.004, 0.35, 0]}>
          <meshStandardMaterial color="#7b7a77" metalness={1} roughness={0.32} />
        </RoundedBox>
        {/* live screen */}
        <mesh position={[0, 0, D / 2 + 0.002]}>
          <planeGeometry args={[W - 0.07, H - 0.07]} />
          <meshBasicMaterial ref={screenMat} map={texture} transparent alphaTest={0.5} toneMapped={false} />
        </mesh>
      </group>

      {/* floor rings */}
      <mesh ref={ringA} rotation={[-Math.PI / 2, 0, 0]} position={[0, -H / 2 - 0.25, 0]}>
        <ringGeometry args={[1.55, 1.565, 128]} />
        <meshBasicMaterial color="#d4ff3a" transparent opacity={0.5} />
      </mesh>
      <mesh ref={ringB} rotation={[-Math.PI / 2, 0, 0]} position={[0, -H / 2 - 0.25, 0]}>
        <ringGeometry args={[2.1, 2.11, 128]} />
        <meshBasicMaterial color="#ebe7df" transparent opacity={0.22} />
      </mesh>
      <ContactShadows position={[0, -H / 2 - 0.24, 0]} opacity={0.7} scale={7} blur={2.8} far={2.2} color="#000000" />
    </group>
  );
}

export default function FloatingScene({ variant = "auth", active = true }: { variant?: "auth" | "hero"; active?: boolean }) {
  return (
    <Canvas
      camera={{ position: [0, 0.2, 8], fov: 36 }}
      dpr={[1, 1.6]}
      gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
      frameloop={active ? "always" : "never"}
    >
      {/* Studio lighting built from soft boxes: no network, no HDR file */}
      <Environment resolution={256} frames={1}>
        <Lightformer form="rect" intensity={2.6} position={[0, 5, 4]} scale={[10, 3, 1]} color="#fff4e2" />
        <Lightformer form="rect" intensity={1.6} position={[-6, 0, 2]} rotation-y={Math.PI / 2} scale={[2, 9, 1]} color="#ffffff" />
        <Lightformer form="rect" intensity={3} position={[6, 1, -2]} rotation-y={-Math.PI / 2} scale={[1.6, 9, 1]} color="#d4ff3a" />
        <Lightformer form="rect" intensity={1.2} position={[0, -4, 3]} scale={[8, 1.5, 1]} color="#9aa7ff" />
      </Environment>
      <Device variant={variant} />
    </Canvas>
  );
}
