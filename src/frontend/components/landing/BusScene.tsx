"use client";

import { Canvas, useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

const GREEN = "#00ff88";
const CYAN = "#00ffff";
const LIME = "#ccff33";

function Edges({ geometry, color, opacity = 0.9 }: { geometry: THREE.BufferGeometry; color: string; opacity?: number }) {
  const edges = useMemo(() => new THREE.EdgesGeometry(geometry, 20), [geometry]);
  return (
    <lineSegments geometry={edges}>
      <lineBasicMaterial color={color} transparent opacity={opacity} />
    </lineSegments>
  );
}

function Wheel({ position }: { position: [number, number, number] }) {
  const tyre = useMemo(() => new THREE.CylinderGeometry(0.34, 0.34, 0.26, 10), []);
  return (
    <group position={position} rotation={[Math.PI / 2, 0, 0]}>
      <mesh geometry={tyre}>
        <meshStandardMaterial color="#070908" roughness={0.9} />
      </mesh>
      <Edges geometry={tyre} color={GREEN} opacity={0.55} />
    </group>
  );
}

function Bus({ animate }: { animate: boolean }) {
  const group = useRef<THREE.Group>(null);
  const ring = useRef<THREE.Mesh>(null);
  const body = useMemo(() => new THREE.BoxGeometry(4.6, 1.3, 1.25, 1, 1, 1), []);
  const roof = useMemo(() => new THREE.BoxGeometry(2.6, 0.22, 0.9), []);
  const windows = useMemo(() => new THREE.BoxGeometry(3.7, 0.42, 1.27), []);
  const windshield = useMemo(() => new THREE.BoxGeometry(0.06, 0.62, 1.05), []);

  useFrame(({ clock, pointer }) => {
    if (!group.current) return;
    const t = clock.getElapsedTime();
    if (animate) {
      group.current.rotation.y = -0.6 + Math.sin(t * 0.25) * 0.35 + pointer.x * 0.25;
      group.current.rotation.x = pointer.y * -0.06;
      group.current.position.y = Math.sin(t * 1.2) * 0.04;
      if (ring.current) {
        const k = (t * 0.45) % 1;
        ring.current.scale.setScalar(1 + k * 1.6);
        (ring.current.material as THREE.MeshBasicMaterial).opacity = 0.45 * (1 - k);
      }
    }
  });

  return (
    <group ref={group} rotation={[0, -0.6, 0]}>
      <group position={[0, 0.95, 0]}>
        <mesh geometry={body}>
          <meshStandardMaterial color="#0e1813" metalness={0.5} roughness={0.4} />
        </mesh>
        <Edges geometry={body} color={GREEN} />
        <mesh geometry={windows} position={[-0.25, 0.22, 0]}>
          <meshStandardMaterial color={CYAN} emissive={CYAN} emissiveIntensity={0.5} transparent opacity={0.22} />
        </mesh>
        <Edges geometry={windows} color={CYAN} opacity={0.6} />
        <mesh geometry={windshield} position={[2.31, 0.18, 0]}>
          <meshStandardMaterial color={CYAN} emissive={CYAN} emissiveIntensity={0.7} transparent opacity={0.35} />
        </mesh>
        <mesh geometry={roof} position={[-0.3, 0.77, 0]}>
          <meshStandardMaterial color={LIME} emissive={LIME} emissiveIntensity={0.35} transparent opacity={0.25} />
        </mesh>
        <Edges geometry={roof} color={LIME} />
        {[-0.38, 0.38].map((z) => (
          <mesh key={z} position={[2.31, -0.42, z]}>
            <boxGeometry args={[0.05, 0.1, 0.22]} />
            <meshBasicMaterial color="#e8fff4" />
          </mesh>
        ))}
        {/* charging port glow */}
        <mesh position={[-1.9, -0.2, 0.63]}>
          <boxGeometry args={[0.22, 0.22, 0.02]} />
          <meshBasicMaterial color={GREEN} />
        </mesh>
      </group>
      <Wheel position={[1.45, 0.34, 0.6]} />
      <Wheel position={[1.45, 0.34, -0.6]} />
      <Wheel position={[-1.45, 0.34, 0.6]} />
      <Wheel position={[-1.45, 0.34, -0.6]} />
      <mesh ref={ring} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, 0]}>
        <ringGeometry args={[2.4, 2.46, 64]} />
        <meshBasicMaterial color={GREEN} transparent opacity={0.4} side={THREE.DoubleSide} />
      </mesh>
    </group>
  );
}

function Telemetry({ animate }: { animate: boolean }) {
  const points = useRef<THREE.Points>(null);
  const geo = useMemo(() => {
    const n = 260;
    const pos = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      // deterministic pseudo-random spread
      const a = Math.sin(i * 12.9898) * 43758.5453;
      const b = Math.sin(i * 78.233) * 12345.678;
      const c = Math.sin(i * 39.425) * 24634.634;
      pos[i * 3] = (a - Math.floor(a) - 0.5) * 14;
      pos[i * 3 + 1] = (b - Math.floor(b)) * 5;
      pos[i * 3 + 2] = (c - Math.floor(c) - 0.5) * 8;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    return g;
  }, []);
  useFrame((_, dt) => {
    if (!animate || !points.current) return;
    const attr = points.current.geometry.getAttribute("position") as THREE.BufferAttribute;
    const arr = attr.array as Float32Array;
    for (let i = 1; i < arr.length; i += 3) {
      arr[i] += dt * 0.35;
      if (arr[i] > 5) arr[i] = 0;
    }
    attr.needsUpdate = true;
  });
  return (
    <points ref={points} geometry={geo}>
      <pointsMaterial color={GREEN} size={0.035} transparent opacity={0.7} sizeAttenuation />
    </points>
  );
}

export default function BusScene({ animate }: { animate: boolean }) {
  const grid = useMemo(() => {
    const g = new THREE.GridHelper(30, 30, "#0f5a37", "#0b2a1c");
    (g.material as THREE.Material).transparent = true;
    (g.material as THREE.Material).opacity = 0.55;
    return g;
  }, []);
  return (
    <Canvas
      dpr={[1, 1.75]}
      camera={{ position: [6.6, 3.1, 7.6], fov: 36 }}
      frameloop={animate ? "always" : "demand"}
      gl={{ antialias: true, alpha: true, powerPreference: "low-power" }}
      onCreated={({ camera }) => camera.lookAt(0, 0.8, 0)}
    >
      <fog attach="fog" args={["#050505", 8, 20]} />
      <ambientLight intensity={0.35} />
      <directionalLight position={[4, 6, 3]} intensity={1.2} color="#d8fff0" />
      <pointLight position={[-3, 2, 2]} intensity={6} color={GREEN} distance={8} />
      <pointLight position={[3, 1.5, -2]} intensity={4} color={CYAN} distance={8} />
      <primitive object={grid} />
      <Bus animate={animate} />
      <Telemetry animate={animate} />
    </Canvas>
  );
}
