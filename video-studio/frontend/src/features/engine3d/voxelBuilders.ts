import * as THREE from "three";
import type { ThreeTheme } from "./types";

export function clamp01(v: number): number {
  return Math.max(0, Math.min(1, v));
}

export function easeOutCubic(x: number): number {
  const t = clamp01(x);
  return 1 - Math.pow(1 - t, 3);
}

export function easeInOutQuad(x: number): number {
  const t = clamp01(x);
  return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
}

export function createEdgeLine(
  geometry: THREE.BufferGeometry,
  color: string,
  opacity = 0.72
): THREE.LineSegments {
  const edges = new THREE.EdgesGeometry(geometry);
  const mat = new THREE.LineBasicMaterial({
    color,
    transparent: opacity < 1,
    opacity,
  });
  return new THREE.LineSegments(edges, mat);
}

export function createVoxelBox(
  w: number,
  h: number,
  d: number,
  color: string,
  edgeColor?: string,
  emissive?: string,
  emissiveIntensity = 0.0,
  metalness = 0.15,
  roughness = 0.62
): THREE.Group {
  const group = new THREE.Group();
  const geo = new THREE.BoxGeometry(w, h, d);
  const mat = new THREE.MeshStandardMaterial({
    color,
    roughness,
    metalness,
    emissive: emissive ? new THREE.Color(emissive) : new THREE.Color("#000000"),
    emissiveIntensity,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  group.add(mesh);

  if (edgeColor) {
    group.add(createEdgeLine(geo, edgeColor, 0.78));
  }
  return group;
}

export function createGridFloor(theme: ThreeTheme, size = 28, divisions = 28): THREE.Group {
  const group = new THREE.Group();
  const plane = new THREE.Mesh(
    new THREE.PlaneGeometry(size * 2, size * 2),
    new THREE.MeshStandardMaterial({
      color: theme.background_color,
      roughness: 0.96,
      metalness: 0.05,
    })
  );
  plane.rotation.x = -Math.PI / 2;
  plane.position.y = -0.02;
  plane.receiveShadow = true;
  group.add(plane);

  const grid = new THREE.GridHelper(size, divisions, theme.border_color, theme.grid_color);
  grid.position.y = 0;
  const mats = Array.isArray(grid.material) ? grid.material : [grid.material];
  mats.forEach((m) => {
    m.transparent = true;
    m.opacity = 0.4;
  });
  group.add(grid);
  return group;
}

export function createLabelSprite(
  text: string,
  opts: {
    color?: string;
    bg?: string;
    border?: string;
    fontSize?: number;
    scale?: number;
    bold?: boolean;
    mono?: boolean;
    paddingX?: number;
    paddingY?: number;
  } = {}
): THREE.Sprite {
  const {
    color = "#F8FAFC",
    bg,
    border,
    fontSize = 44,
    scale = 0.014,
    bold = true,
    mono = false,
    paddingX = 24,
    paddingY = 12,
  } = opts;

  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d")!;
  const family = mono
    ? '"SF Mono", Menlo, Consolas, monospace'
    : 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
  const font = `${bold ? "800" : "600"} ${fontSize}px ${family}`;
  ctx.font = font;
  const measured = ctx.measureText(text);
  const w = Math.ceil(measured.width + paddingX * 2);
  const h = Math.ceil(fontSize * 1.38 + paddingY * 2);
  canvas.width = Math.max(4, w);
  canvas.height = Math.max(4, h);

  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (bg || border) {
    const r = Math.min(18, h / 2.4);
    ctx.beginPath();
    ctx.roundRect(3, 3, canvas.width - 6, canvas.height - 6, r);
    if (bg) {
      ctx.fillStyle = bg;
      ctx.fill();
    }
    if (border) {
      ctx.lineWidth = 3;
      ctx.strokeStyle = border;
      ctx.stroke();
    }
  }
  ctx.font = font;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillStyle = color;
  ctx.fillText(text, canvas.width / 2, canvas.height / 2 + 1);

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.needsUpdate = true;
  const mat = new THREE.SpriteMaterial({
    map: texture,
    transparent: true,
    depthTest: false,
  });
  const sprite = new THREE.Sprite(mat);
  sprite.scale.set(canvas.width * scale, canvas.height * scale, 1);
  return sprite;
}

function createServerFrontTexture(label: string, theme: ThreeTheme, accentHex: string): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 384;
  const ctx = canvas.getContext("2d")!;

  ctx.fillStyle = "#12141a";
  ctx.fillRect(0, 0, 512, 384);

  // Subtle top accent border
  ctx.strokeStyle = accentHex;
  ctx.lineWidth = 6;
  ctx.strokeRect(20, 20, 472, 92);

  ctx.fillStyle = accentHex;
  ctx.font = '700 40px "SF Mono", Menlo, monospace';
  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  ctx.fillText(label.slice(0, 15), 40, 68);

  // Mini lock icon on right of banner
  ctx.strokeStyle = accentHex;
  ctx.lineWidth = 5;
  ctx.strokeRect(434, 62, 32, 26);
  ctx.beginPath();
  ctx.arc(450, 62, 11, Math.PI, 0);
  ctx.stroke();

  // Drive bay louver slots
  for (let row = 0; row < 4; row++) {
    const y = 148 + row * 52;
    ctx.fillStyle = "#1c2029";
    ctx.fillRect(26, y, 310, 32);
    for (let dot = 0; dot < 12; dot++) {
      ctx.fillStyle = "#2d3340";
      ctx.fillRect(38 + dot * 24, y + 8, 12, 16);
    }
    // Status LED bars
    ctx.fillStyle = row === 0 ? theme.highlight_color : accentHex;
    ctx.fillRect(360, y + 10, 116, 10);
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function createVoxelServer(
  label: string,
  theme: ThreeTheme,
  accentHex?: string
): THREE.Group {
  const accent = accentHex || theme.highlight_color;
  const g = new THREE.Group();

  // Pedestal base plate
  const base = createVoxelBox(3.6, 0.14, 2.7, "#11141a", theme.border_color);
  base.position.y = 0.07;
  g.add(base);

  // Main server chassis
  const body = createVoxelBox(2.8, 1.85, 1.9, "#171a22", "#3a404f");
  body.position.y = 1.06;
  g.add(body);

  // Front painted panel (POST /login)
  const panelTex = createServerFrontTexture(label, theme, accent);
  const panel = new THREE.Mesh(
    new THREE.PlaneGeometry(2.62, 1.66),
    new THREE.MeshBasicMaterial({ map: panelTex })
  );
  panel.position.set(0, 1.06, 0.96);
  g.add(panel);

  // Top glowing intake slot (where packets drop in)
  const slotFrame = createVoxelBox(1.75, 0.08, 0.78, "#08090c", accent, accent, 0.25);
  slotFrame.position.set(0, 2.01, 0);
  g.add(slotFrame);

  return g;
}

export function createVoxelBot(theme: ThreeTheme, outlined = true): THREE.Group {
  const g = new THREE.Group();
  const edge = outlined ? theme.secondary_color : undefined;
  const bodyCol = outlined ? "#151226" : theme.secondary_color;

  // Antenna stem + tip
  const ant = createVoxelBox(0.06, 0.22, 0.06, bodyCol, edge, theme.secondary_color, 0.4);
  ant.position.set(0, 1.38, 0);
  g.add(ant);
  const tip = createVoxelBox(0.14, 0.14, 0.14, theme.secondary_color, edge, theme.secondary_color, 0.8);
  tip.position.set(0, 1.52, 0);
  g.add(tip);

  // Head
  const head = createVoxelBox(0.56, 0.44, 0.44, bodyCol, edge);
  head.position.set(0, 1.06, 0);
  g.add(head);

  // Glowing visor eyes
  const eyeMat = new THREE.MeshBasicMaterial({ color: "#c4b5fd" });
  const eyeGeo = new THREE.BoxGeometry(0.1, 0.1, 0.04);
  const eyeL = new THREE.Mesh(eyeGeo, eyeMat);
  eyeL.position.set(-0.13, 1.08, 0.23);
  const eyeR = eyeL.clone();
  eyeR.position.x = 0.13;
  g.add(eyeL, eyeR);

  // Torso
  const torso = createVoxelBox(0.62, 0.48, 0.36, bodyCol, edge);
  torso.position.set(0, 0.56, 0);
  g.add(torso);

  // Arms
  const armL = createVoxelBox(0.16, 0.36, 0.16, bodyCol, edge);
  armL.position.set(-0.4, 0.58, 0);
  const armR = armL.clone();
  armR.position.x = 0.4;
  g.add(armL, armR);

  // Legs
  const legL = createVoxelBox(0.18, 0.32, 0.18, bodyCol, edge);
  legL.position.set(-0.16, 0.16, 0);
  const legR = legL.clone();
  legR.position.x = 0.16;
  g.add(legL, legR);

  return g;
}

export function createVoxelUser(bodyColor = "#e2e8f0", phoneGlow = "#38bdf8"): THREE.Group {
  const g = new THREE.Group();
  const edge = "#94a3b8";

  // Head
  const head = createVoxelBox(0.42, 0.42, 0.42, bodyColor, edge, undefined, 0, 0.08, 0.45);
  head.position.set(0, 1.24, 0);
  g.add(head);

  // Torso
  const torso = createVoxelBox(0.52, 0.54, 0.32, bodyColor, edge, undefined, 0, 0.08, 0.45);
  torso.position.set(0, 0.72, 0);
  g.add(torso);

  // Legs
  const legL = createVoxelBox(0.2, 0.44, 0.22, bodyColor, edge, undefined, 0, 0.08, 0.45);
  legL.position.set(-0.14, 0.22, 0);
  const legR = legL.clone();
  legR.position.x = 0.14;
  g.add(legL, legR);

  // Tiny glowing smartphone in right hand
  const phone = createVoxelBox(0.18, 0.32, 0.06, "#1e293b", "#f8fafc", phoneGlow, 0.65);
  phone.position.set(0.36, 0.8, 0.16);
  phone.rotation.z = -0.18;
  g.add(phone);

  return g;
}

export function createVoxelPacket(color: string): THREE.Group {
  const g = new THREE.Group();
  const pkt = createVoxelBox(0.42, 0.09, 0.28, color, "#f8fafc", color, 0.45);
  g.add(pkt);
  const stripe = new THREE.Mesh(
    new THREE.BoxGeometry(0.3, 0.1, 0.05),
    new THREE.MeshBasicMaterial({ color: "#08090c" })
  );
  stripe.position.set(0, 0.005, -0.02);
  g.add(stripe);
  return g;
}

export function createCrossMarker(color: string): THREE.Group {
  const g = new THREE.Group();
  const b1 = createVoxelBox(0.46, 0.12, 0.12, color, undefined, color, 0.65);
  b1.rotation.z = Math.PI / 4;
  const b2 = createVoxelBox(0.46, 0.12, 0.12, color, undefined, color, 0.65);
  b2.rotation.z = -Math.PI / 4;
  g.add(b1, b2);
  return g;
}

export function createPhoneMockupTexture(
  title: string,
  statusText: string,
  timerText: string,
  theme: ThreeTheme,
  progress: number
): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 360;
  canvas.height = 660;
  const ctx = canvas.getContext("2d")!;

  ctx.clearRect(0, 0, 360, 660);
  // Outer shell
  ctx.fillStyle = "#0e1015";
  ctx.strokeStyle = "#374151";
  ctx.lineWidth = 8;
  ctx.beginPath();
  ctx.roundRect(10, 10, 340, 640, 44);
  ctx.fill();
  ctx.stroke();

  // Dynamic island
  ctx.fillStyle = "#050608";
  ctx.beginPath();
  ctx.roundRect(126, 28, 108, 28, 14);
  ctx.fill();

  // Time
  ctx.fillStyle = "#cbd5e1";
  ctx.font = "600 20px Inter, sans-serif";
  ctx.textAlign = "left";
  ctx.fillText("9:41", 38, 48);

  // Heading
  ctx.fillStyle = "#f8fafc";
  ctx.font = "800 34px Inter, sans-serif";
  ctx.fillText(title.slice(0, 16), 34, 134);

  ctx.fillStyle = "#94a3b8";
  ctx.font = "500 18px Inter, sans-serif";
  ctx.fillText("Sign in to continue", 34, 166);

  // Email field
  ctx.fillStyle = "#94a3b8";
  ctx.font = "600 15px Inter, sans-serif";
  ctx.fillText("Email", 34, 218);
  ctx.fillStyle = "#181b22";
  ctx.strokeStyle = "#2f3542";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.roundRect(34, 232, 292, 54, 14);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = "#e2e8f0";
  ctx.font = "500 19px Inter, sans-serif";
  ctx.fillText("alex@studio.dev", 52, 266);

  // Password field
  ctx.fillStyle = "#94a3b8";
  ctx.font = "600 15px Inter, sans-serif";
  ctx.fillText("Password", 34, 326);
  ctx.fillStyle = "#181b22";
  ctx.beginPath();
  ctx.roundRect(34, 340, 292, 54, 14);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = "#e2e8f0";
  ctx.font = "700 22px monospace";
  ctx.fillText("•••••••••••", 52, 374);
  ctx.fillStyle = theme.success_color;
  ctx.beginPath();
  ctx.arc(298, 367, 13, 0, Math.PI * 2);
  ctx.fill();

  // Button
  ctx.fillStyle = "#f1f5f9";
  ctx.beginPath();
  ctx.roundRect(34, 434, 292, 62, 16);
  ctx.fill();
  ctx.fillStyle = "#0f172a";
  ctx.font = "700 22px Inter, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(statusText.slice(0, 18), 186, 472);

  // Progress bar + timer
  ctx.fillStyle = "#232833";
  ctx.beginPath();
  ctx.roundRect(34, 536, 200, 12, 6);
  ctx.fill();
  ctx.fillStyle = theme.danger_color;
  ctx.beginPath();
  ctx.roundRect(34, 536, Math.max(16, 200 * clamp01(progress)), 12, 6);
  ctx.fill();

  ctx.textAlign = "right";
  ctx.fillStyle = "#f8fafc";
  ctx.font = '700 26px "SF Mono", monospace';
  ctx.fillText(timerText, 324, 550);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function createVoxelDatabase(color: string, theme: ThreeTheme): THREE.Group {
  const g = new THREE.Group();
  for (let i = 0; i < 3; i++) {
    const slab = createVoxelBox(1.5, 0.38, 1.5, theme.surface_color, color, color, i === 2 ? 0.25 : 0.08);
    slab.position.y = 0.26 + i * 0.48;
    g.add(slab);
    const led = createVoxelBox(0.32, 0.08, 0.08, color, undefined, color, 0.9);
    led.position.set(0.45, 0.26 + i * 0.48, 0.77);
    g.add(led);
  }
  return g;
}

export function createVoxelGear(color: string, radius = 0.68, teeth = 8): THREE.Group {
  const g = new THREE.Group();
  const hub = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius, 0.24, 16),
    new THREE.MeshStandardMaterial({
      color: "#1e222b",
      roughness: 0.45,
      metalness: 0.4,
      emissive: new THREE.Color(color),
      emissiveIntensity: 0.14,
    })
  );
  hub.rotation.x = Math.PI / 2;
  g.add(hub);

  const hole = new THREE.Mesh(
    new THREE.CylinderGeometry(radius * 0.38, radius * 0.38, 0.26, 12),
    new THREE.MeshBasicMaterial({ color: "#08090c" })
  );
  hole.rotation.x = Math.PI / 2;
  g.add(hole);

  for (let i = 0; i < teeth; i++) {
    const angle = (i / teeth) * Math.PI * 2;
    const tooth = createVoxelBox(0.22, 0.28, 0.22, color, "#0f172a", color, 0.3);
    tooth.position.set(
      Math.cos(angle) * (radius + 0.08),
      Math.sin(angle) * (radius + 0.08),
      0
    );
    tooth.rotation.z = angle;
    g.add(tooth);
  }
  return g;
}

export function createVoxelCpuChip(
  label: string,
  theme: ThreeTheme,
  accentHex: string
): THREE.Group {
  const g = new THREE.Group();
  const substrate = createVoxelBox(3.2, 0.28, 3.8, "#161920", accentHex);
  substrate.position.y = 0.35;
  g.add(substrate);

  const die = createVoxelBox(2.2, 0.34, 2.7, "#0f1218", theme.border_color, accentHex, 0.15);
  die.position.y = 0.64;
  g.add(die);

  // Golden side pins
  for (let i = -3; i <= 3; i++) {
    const pinL = createVoxelBox(0.32, 0.08, 0.12, theme.highlight_color, undefined, theme.highlight_color, 0.35);
    pinL.position.set(-1.72, 0.28, i * 0.44);
    const pinR = pinL.clone();
    pinR.position.x = 1.72;
    g.add(pinL, pinR);
  }
  for (let i = -2; i <= 2; i++) {
    const pinF = createVoxelBox(0.12, 0.08, 0.32, theme.highlight_color, undefined, theme.highlight_color, 0.35);
    pinF.position.set(i * 0.48, 0.28, 2.02);
    const pinB = pinF.clone();
    pinB.position.z = -2.02;
    g.add(pinF, pinB);
  }

  const lbl = createLabelSprite(label, {
    color: theme.text_color,
    fontSize: 48,
    scale: 0.015,
  });
  lbl.position.set(0, 1.5, -0.6);
  g.add(lbl);
  return g;
}

export function createVoxelShield(color: string, theme: ThreeTheme): THREE.Group {
  const g = new THREE.Group();
  const rows = [
    [1, 1, 1, 1, 1],
    [1, 1, 1, 1, 1],
    [1, 1, 1, 1, 1],
    [0, 1, 1, 1, 0],
    [0, 0, 1, 0, 0],
  ];
  const s = 0.44;
  rows.forEach((row, rIdx) => {
    row.forEach((cell, cIdx) => {
      if (!cell) return;
      const isEdge = rIdx === 0 || cIdx === 0 || cIdx === 4 || rIdx >= 3;
      const vox = createVoxelBox(
        s * 0.94,
        s * 0.94,
        s * 0.65,
        isEdge ? color : theme.surface_color,
        color,
        isEdge ? color : undefined,
        isEdge ? 0.35 : 0.0
      );
      vox.position.set((cIdx - 2) * s, (4 - rIdx) * s + 0.35, 0);
      g.add(vox);
    });
  });
  return g;
}
