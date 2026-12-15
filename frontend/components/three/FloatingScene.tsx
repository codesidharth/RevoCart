"use client";

/**
 * Reusable 3D background (React Three Fiber). Shared building block for the whole team:
 *
 *   import { Scene3D } from "@/components/three/Scene3D";   // <- always import THIS (SSR-safe wrapper)
 *   <Scene3D variant="auth" className="absolute inset-0" />
 *
 * Variants: "auth" (a glowing phone-like device + orbiting orbs), "hero" (bigger, more objects).
 * It follows the mouse gently (parallax) and pauses when the tab is hidden.
 */
import { Float, MeshDistortMaterial, RoundedBox, Sparkles } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { useRef } from "react";
import type { Group, Mesh } from "three";

type Variant = "auth" | "hero";

function Device() {
  const group = useRef<Group>(null);
  useFrame((state, dt) => {
    if (!group.current) return;
    // ease towards the mouse position
    const { x, y } = state.pointer;
    group.current.rotation.y += (x * 0.6 - group.current.rotation.y + 0.4) * Math.min(dt * 2, 1);
    group.current.rotation.x += (-y * 0.35 - group.current.rotation.x) * Math.min(dt * 2, 1);
  });
  return (
    <Float speed={1.6} rotationIntensity={0.3} floatIntensity={1.2}>
      <group ref={group}>
        {/* body */}
        <RoundedBox args={[1.5, 3, 0.18]} radius={0.22} smoothness={6}>
          <meshStandardMaterial color="#14142a" metalness={0.9} roughness={0.25} />
        </RoundedBox>
        {/* glowing screen */}
        <RoundedBox args={[1.32, 2.82, 0.02]} radius={0.16} smoothness={4} position={[0, 0, 0.1]}>
          <meshStandardMaterial color="#7c55f7" emissive="#6a3de8" emissiveIntensity={1.4} roughness={0.4} />
        </RoundedBox>
        {/* camera pill */}
        <mesh position={[0, 1.25, 0.125]}>
          <capsuleGeometry args={[0.07, 0.25, 4, 12]} />
          <meshStandardMaterial color="#05050a" />
        </mesh>
      </group>
    </Float>
  );
}

function Orb({ position, color, size = 0.5, speed = 1 }: { position: [number, number, number]; color: string; size?: number; speed?: number }) {
  const ref = useRef<Mesh>(null);
  useFrame((s) => {
    if (ref.current) ref.current.position.y = position[1] + Math.sin(s.clock.elapsedTime * speed) * 0.25;
  });
  return (
    <Float speed={speed} floatIntensity={2}>
      <mesh ref={ref} position={position}>
        <sphereGeometry args={[size, 48, 48]} />
        <MeshDistortMaterial color={color} distort={0.45} speed={2} roughness={0.15} metalness={0.6} />
      </mesh>
    </Float>
  );
}

export default function FloatingScene({ variant = "auth" }: { variant?: Variant }) {
  return (
    <Canvas
      camera={{ position: [0, 0, 7], fov: 42 }}
      dpr={[1, 1.75]}
      gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
      frameloop="always"
    >
      <ambientLight intensity={0.5} />
      <pointLight position={[5, 5, 5]} intensity={60} color="#9575ff" />
      <pointLight position={[-6, -3, 3]} intensity={50} color="#22d3ee" />
      <Device />
      <Orb position={[-2.6, 1.2, -1]} color="#22d3ee" size={0.55} speed={1.1} />
      <Orb position={[2.7, -1.2, -0.5]} color="#f472b6" size={0.42} speed={1.5} />
      {variant === "hero" && <Orb position={[3.2, 1.8, -2]} color="#7c55f7" size={0.8} speed={0.8} />}
      <Sparkles count={variant === "hero" ? 90 : 55} scale={[10, 7, 6]} size={2.2} speed={0.35} color="#b29bff" />
    </Canvas>
  );
}
