import * as THREE from "three";
import {
  buildCacheHitMiss,
  buildDbIndex,
  buildDnsTlsHandshake,
  buildLoadBalancer,
  buildMessageQueue,
  buildMicroservices,
} from "./extraScenes";
import { resolveAccent } from "./themes";
import type { ThreeTheme, VoxelSceneInstance } from "./types";
import {
  clamp01,
  createCrossMarker,
  createGridFloor,
  createLabelSprite,
  createPhoneMockupTexture,
  createVoxelBot,
  createVoxelBox,
  createVoxelCpuChip,
  createVoxelDatabase,
  createVoxelGear,
  createVoxelPacket,
  createVoxelServer,
  createVoxelShield,
  createVoxelUser,
  easeOutCubic,
} from "./voxelBuilders";

function disposeGroup(root: THREE.Object3D): void {
  root.traverse((obj) => {
    const anyObj = obj as THREE.Mesh;
    if (anyObj.geometry) {
      anyObj.geometry.dispose();
    }
    const mat = anyObj.material;
    if (mat) {
      const mats = Array.isArray(mat) ? mat : [mat];
      mats.forEach((m) => {
        const sm = m as THREE.MeshBasicMaterial;
        if (sm.map) sm.map.dispose();
        m.dispose();
      });
    }
  });
}

// 1. Voxel Bot Swarm (matches Tricky_Software_Interview_Question!.mp4 hero shots!)
function buildBotSwarm(
  scene: THREE.Scene,
  cfg: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  const root = new THREE.Group();
  root.add(createGridFloor(theme, 26, 26));
  scene.add(root);

  const actorKind = String(cfg.actor_kind || "bots");
  const actorCount = Math.max(6, Math.min(42, Number(cfg.actor_count ?? 24)));
  const serverLabel = String(cfg.server_label || "POST /login");
  const serverCaption = String(cfg.server_caption || "LOGIN API");
  const showPhone = cfg.show_phone !== false;
  const showCustomer = cfg.show_customer !== false;
  const blockedMarkers = Math.max(0, Math.min(8, Number(cfg.blocked_markers ?? 4)));

  // Server rack in foreground
  const server = createVoxelServer(serverLabel, theme, theme.highlight_color);
  server.position.set(-0.6, 0, 3.6);
  server.rotation.y = 0.28;
  root.add(server);

  const apiLabel = createLabelSprite(serverCaption, {
    color: theme.highlight_color,
    fontSize: 54,
    scale: 0.015,
  });
  apiLabel.position.set(-0.6, 0.25, 5.75);
  root.add(apiLabel);

  // Army grid of voxel bots or users
  const actors: { obj: THREE.Group; base: THREE.Vector3; phase: number }[] = [];
  const cols = actorCount <= 12 ? 4 : actorCount <= 24 ? 6 : 7;
  const rows = Math.ceil(actorCount / cols);
  for (let i = 0; i < actorCount; i++) {
    const r = Math.floor(i / cols);
    const c = i % cols;
    const isUser =
      actorKind === "users" || (actorKind === "mixed" && (i + r) % 3 === 0);
    const obj = isUser
      ? createVoxelUser("#e2e8f0", theme.accent_color)
      : createVoxelBot(theme, true);
    const x = (c - (cols - 1) / 2) * 1.18 - 0.9;
    const z = (r - (rows - 1) / 2) * 1.25 - 2.3;
    const scale = isUser ? 0.88 : 0.86;
    obj.scale.setScalar(scale);
    obj.position.set(x, 0, z);
    obj.rotation.y = Math.atan2(-0.6 - x, 3.6 - z) * 0.35;
    root.add(obj);
    actors.push({ obj, base: new THREE.Vector3(x, 0, z), phase: (i * 0.73) % (Math.PI * 2) });
  }

  // Flying packet cubes streaming into the server top slot
  const packets: {
    obj: THREE.Group;
    start: THREE.Vector3;
    end: THREE.Vector3;
    offset: number;
    speed: number;
  }[] = [];
  const packetCount = 18;
  for (let i = 0; i < packetCount; i++) {
    const src = actors[i % actors.length];
    const col = i % 5 === 0 ? "#e2e8f0" : theme.secondary_color;
    const pkt = createVoxelPacket(col);
    root.add(pkt);
    packets.push({
      obj: pkt,
      start: src.base.clone().add(new THREE.Vector3(0, 1.0, 0.3)),
      end: new THREE.Vector3(-0.6 + ((i % 3) - 1) * 0.35, 2.05, 3.6 + ((i % 2) - 0.5) * 0.25),
      offset: i / packetCount,
      speed: 0.42 + (i % 4) * 0.08,
    });
  }

  // Piled packets resting on top intake slot
  const pileGroup = new THREE.Group();
  pileGroup.position.set(-0.6, 2.1, 3.6);
  for (let i = 0; i < 14; i++) {
    const col = i === 13 ? "#f8fafc" : theme.secondary_color;
    const p = createVoxelPacket(col);
    p.scale.setScalar(0.85);
    p.position.set(
      (((i * 37) % 10) / 10 - 0.5) * 1.35,
      Math.floor(i / 5) * 0.14,
      (((i * 23) % 10) / 10 - 0.5) * 0.85
    );
    p.rotation.y = ((i * 1.3) % Math.PI) - Math.PI / 2;
    pileGroup.add(p);
  }
  root.add(pileGroup);

  // Red X blocked markers around the swarm
  const crosses: THREE.Group[] = [];
  for (let i = 0; i < blockedMarkers; i++) {
    const host = actors[Math.min(actors.length - 1, Math.floor((i + 1) * (actors.length / (blockedMarkers + 1))))];
    const xMark = createCrossMarker(theme.danger_color);
    xMark.position.set(host.base.x + 0.15, 1.0, host.base.z + 0.75);
    root.add(xMark);
    crosses.push(xMark);
  }

  // Optional right-side customer figure
  let customer: THREE.Group | null = null;
  if (showCustomer) {
    customer = createVoxelUser("#f1f5f9", theme.success_color);
    customer.scale.setScalar(1.2);
    customer.position.set(2.9, 0, 2.3);
    customer.rotation.y = -0.35;
    root.add(customer);
    const custLbl = createLabelSprite(String(cfg.customer_label || "CUSTOMER"), {
      color: theme.text_color,
      fontSize: 40,
      scale: 0.0125,
    });
    custLbl.position.set(2.9, 0.25, 3.6);
    root.add(custLbl);
  }

  // Optional floating iPhone mockup card
  let phoneMesh: THREE.Mesh | null = null;
  let phoneTex: THREE.CanvasTexture | null = null;
  if (showPhone) {
    phoneTex = createPhoneMockupTexture(
      String(cfg.phone_title || "Welcome back"),
      String(cfg.phone_status || "Logging in..."),
      String(cfg.phone_timer || "10 s"),
      theme,
      0.55
    );
    phoneMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(2.15, 3.95),
      new THREE.MeshBasicMaterial({ map: phoneTex, transparent: true })
    );
    phoneMesh.position.set(2.95, 3.55, 0.35);
    phoneMesh.rotation.y = -0.22;
    root.add(phoneMesh);
  }

  return {
    overlay: {
      eyebrow: String(cfg.eyebrow || ""),
      title: String(cfg.title || ""),
      metric: String(cfg.metric_label || ""),
    },
    update(t: number, duration: number) {
      const intro = easeOutCubic(t / 1.1);
      // Actors bob subtly
      actors.forEach((a, idx) => {
        const delay = idx * 0.025;
        const pop = easeOutCubic((t - delay) / 0.5);
        a.obj.scale.setScalar(Math.max(0.01, pop * 0.86));
        a.obj.position.y = Math.sin(t * 2.8 + a.phase) * 0.06;
      });

      // Packets fly along parabolic arcs into the server slot
      packets.forEach((p) => {
        const u = ((t * p.speed + p.offset) % 1 + 1) % 1;
        const x = THREE.MathUtils.lerp(p.start.x, p.end.x, u);
        const z = THREE.MathUtils.lerp(p.start.z, p.end.z, u);
        const arc = Math.sin(u * Math.PI) * 1.9;
        const y = THREE.MathUtils.lerp(p.start.y, p.end.y, u) + arc;
        p.obj.position.set(x, y, z);
        p.obj.rotation.set(u * 2.2, t * 2 + p.offset * 5, u * 1.4);
        const fadeScale = u < 0.08 ? u / 0.08 : u > 0.92 ? (1 - u) / 0.08 : 1;
        p.obj.scale.setScalar(fadeScale * intro);
      });

      // Pile grows gently over scene duration
      const pileRatio = clamp01(t / Math.max(2.0, duration * 0.8));
      pileGroup.scale.setScalar(0.35 + 0.65 * pileRatio);

      crosses.forEach((c, idx) => {
        const pulse = 0.85 + Math.sin(t * 5.0 + idx) * 0.16;
        const appear = easeOutCubic((t - 0.6 - idx * 0.25) / 0.35);
        c.scale.setScalar(appear * pulse);
      });

      if (customer) {
        customer.position.y = Math.sin(t * 1.9) * 0.05;
      }
      if (phoneMesh) {
        phoneMesh.position.y = 3.55 + Math.sin(t * 1.6) * 0.1;
      }
    },
    dispose() {
      if (phoneTex) phoneTex.dispose();
      disposeGroup(root);
      scene.remove(root);
    },
  };
}

// 2. Voxel Title Stage (Hero Diorama)
function buildTitleStage(
  scene: THREE.Scene,
  cfg: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  const root = new THREE.Group();
  root.add(createGridFloor(theme, 24, 24));
  scene.add(root);

  const propKind = String(cfg.prop_kind || "server");
  const pedestal = createVoxelBox(5.2, 0.36, 5.2, "#12151d", theme.border_color);
  pedestal.position.y = 0.18;
  root.add(pedestal);

  const ring = new THREE.Mesh(
    new THREE.RingGeometry(2.9, 3.05, 48),
    new THREE.MeshBasicMaterial({
      color: theme.primary_color,
      transparent: true,
      opacity: 0.48,
      side: THREE.DoubleSide,
    })
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.03;
  root.add(ring);

  const hero = new THREE.Group();
  hero.position.y = 0.4;
  if (propKind === "cpu") {
    hero.add(createVoxelCpuChip("CPU", theme, theme.accent_color));
  } else if (propKind === "shield") {
    const sh = createVoxelShield(theme.primary_color, theme);
    sh.scale.setScalar(1.35);
    sh.position.y = 0.3;
    hero.add(sh);
  } else if (propKind === "cluster") {
    const offsets = [
      [-1.3, 0, -0.8],
      [1.3, 0, -0.8],
      [0, 0, 1.1],
    ];
    offsets.forEach(([ox, oy, oz], idx) => {
      const db = createVoxelDatabase(
        idx === 0 ? theme.accent_color : idx === 1 ? theme.secondary_color : theme.highlight_color,
        theme
      );
      db.position.set(ox, oy, oz);
      hero.add(db);
    });
  } else {
    hero.add(createVoxelServer("POST /api", theme, theme.highlight_color));
  }
  root.add(hero);

  const orbiters: { obj: THREE.Group; radius: number; angle: number; height: number }[] = [];
  const colors = [theme.primary_color, theme.highlight_color, theme.accent_color, theme.secondary_color];
  for (let i = 0; i < 8; i++) {
    const p = createVoxelPacket(colors[i % colors.length]);
    p.scale.setScalar(0.95);
    root.add(p);
    orbiters.push({
      obj: p,
      radius: 3.1 + (i % 2) * 0.55,
      angle: (i / 8) * Math.PI * 2,
      height: 1.5 + (i % 3) * 0.65,
    });
  }

  return {
    overlay: {
      eyebrow: String(cfg.eyebrow || ""),
      title: String(cfg.title || ""),
      subtitle: String(cfg.subtitle || ""),
      metric: String(cfg.badge || ""),
    },
    update(t: number) {
      const intro = easeOutCubic(t / 1.0);
      hero.scale.setScalar(Math.max(0.01, intro * 1.18));
      hero.rotation.y = Math.sin(t * 0.55) * 0.35 + 0.2;
      hero.position.y = 0.4 + Math.sin(t * 1.5) * 0.14;

      orbiters.forEach((o, idx) => {
        const a = o.angle + t * 0.65;
        o.obj.position.set(
          Math.cos(a) * o.radius,
          o.height + Math.sin(t * 2.2 + idx) * 0.22,
          Math.sin(a) * o.radius
        );
        o.obj.rotation.set(t * 0.8 + idx, a, 0.3);
      });
    },
    dispose() {
      disposeGroup(root);
      scene.remove(root);
    },
  };
}

// 3. Voxel Server Rack (Multi-Node Isometric Architecture)
function buildServerRack(
  scene: THREE.Scene,
  cfg: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  const root = new THREE.Group();
  root.add(createGridFloor(theme, 26, 26));
  scene.add(root);

  const rawNodes = Array.isArray(cfg.nodes) ? (cfg.nodes as Record<string, unknown>[]) : [];
  const rawLinks = Array.isArray(cfg.links) ? (cfg.links as Record<string, unknown>[]) : [];

  const nodeMap = new Map<string, { pos: THREE.Vector3; group: THREE.Group; color: string }>();
  const count = Math.max(1, rawNodes.length);

  rawNodes.forEach((n, idx) => {
    const id = String(n.id || `n${idx}`);
    const label = String(n.label || id);
    const sublabel = String(n.sublabel || "");
    const kind = String(n.kind || "server");
    const color = resolveAccent(theme, String(n.accent || "accent"));

    const cols = count <= 3 ? count : 3;
    const rows = Math.ceil(count / cols);
    const r = Math.floor(idx / cols);
    const c = idx % cols;
    const x = (c - (cols - 1) / 2) * 3.1;
    const z = (r - (rows - 1) / 2) * 3.45;
    const pos = new THREE.Vector3(x, 0, z);

    const g = new THREE.Group();
    g.position.copy(pos);

    const tile = createVoxelBox(2.5, 0.22, 2.5, theme.surface_color, color);
    tile.position.y = 0.11;
    g.add(tile);

    if (kind === "users") {
      const u1 = createVoxelUser("#f1f5f9", color);
      u1.scale.setScalar(0.85);
      u1.position.set(-0.42, 0.22, 0.15);
      const u2 = createVoxelUser("#cbd5e1", color);
      u2.scale.setScalar(0.75);
      u2.position.set(0.45, 0.22, -0.2);
      g.add(u1, u2);
    } else if (kind === "bots") {
      const b1 = createVoxelBot(theme, true);
      b1.scale.setScalar(0.82);
      b1.position.set(-0.42, 0.22, 0.15);
      const b2 = createVoxelBot(theme, true);
      b2.scale.setScalar(0.74);
      b2.position.set(0.46, 0.22, -0.2);
      g.add(b1, b2);
    } else if (kind === "database" || kind === "cache") {
      const db = createVoxelDatabase(color, theme);
      db.position.y = 0.22;
      g.add(db);
    } else if (kind === "gateway") {
      const sh = createVoxelShield(color, theme);
      sh.scale.setScalar(0.72);
      sh.position.y = 0.28;
      g.add(sh);
    } else if (kind === "cpu") {
      const cpu = createVoxelCpuChip(label, theme, color);
      cpu.scale.setScalar(0.55);
      cpu.position.y = 0.22;
      g.add(cpu);
    } else {
      const srv = createVoxelServer(label, theme, color);
      srv.scale.setScalar(0.66);
      srv.position.y = 0.22;
      g.add(srv);
    }

    const lbl = createLabelSprite(label, {
      color: theme.text_color,
      bg: "#0e1118ee",
      border: color,
      fontSize: 34,
      scale: 0.0085,
    });
    lbl.position.set(0, 2.25, 0);
    g.add(lbl);

    if (sublabel) {
      const sub = createLabelSprite(sublabel, {
        color: theme.muted_text_color,
        fontSize: 26,
        bold: false,
        scale: 0.0085,
      });
      sub.position.set(0, 0.22, 1.5);
      g.add(sub);
    }

    root.add(g);
    nodeMap.set(id, { pos, group: g, color });
  });

  const activePackets: {
    obj: THREE.Group;
    a: THREE.Vector3;
    b: THREE.Vector3;
    rate: number;
    phase: number;
  }[] = [];

  rawLinks.forEach((l, idx) => {
    const a = nodeMap.get(String(l.from_id));
    const b = nodeMap.get(String(l.to_id));
    if (!a || !b) return;
    const color = resolveAccent(theme, String(l.accent || "highlight"));
    const p1 = a.pos.clone().add(new THREE.Vector3(0, 0.65, 0));
    const p2 = b.pos.clone().add(new THREE.Vector3(0, 0.65, 0));
    const mid = p1.clone().lerp(p2, 0.5).add(new THREE.Vector3(0, 0.85, 0));
    const curve = new THREE.QuadraticBezierCurve3(p1, mid, p2);
    const tube = new THREE.Mesh(
      new THREE.TubeGeometry(curve, 24, 0.045, 6, false),
      new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.55 })
    );
    root.add(tube);

    if (l.label) {
      const tag = createLabelSprite(String(l.label), {
        color,
        bg: "#090b10ee",
        fontSize: 26,
        scale: 0.011,
        mono: true,
      });
      tag.position.copy(mid).add(new THREE.Vector3(0, 0.28, 0));
      root.add(tag);
    }

    for (let k = 0; k < 2; k++) {
      const pkt = createVoxelPacket(color);
      pkt.scale.setScalar(0.65);
      root.add(pkt);
      activePackets.push({
        obj: pkt,
        a: p1,
        b: p2,
        rate: Number(l.packet_rate || 1.0) * 0.45,
        phase: (k * 0.5 + idx * 0.23) % 1,
      });
    }
  });

  return {
    overlay: {
      eyebrow: String(cfg.eyebrow || ""),
      title: String(cfg.title || ""),
      footer: String(cfg.footer_note || ""),
    },
    update(t: number) {
      let i = 0;
      nodeMap.forEach((n) => {
        const pop = easeOutCubic((t - i * 0.14) / 0.55);
        n.group.scale.setScalar(Math.max(0.01, pop));
        i++;
      });

      activePackets.forEach((p) => {
        const u = ((t * p.rate + p.phase) % 1 + 1) % 1;
        const pos = p.a.clone().lerp(p.b, u);
        pos.y += Math.sin(u * Math.PI) * 0.85;
        p.obj.position.copy(pos);
        p.obj.rotation.y = t * 2.5;
      });
    },
    dispose() {
      disposeGroup(root);
      scene.remove(root);
    },
  };
}

// 4. Voxel Request Flow (Two-Lane Risk Check Pipeline)
function buildRequestFlow(
  scene: THREE.Scene,
  cfg: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  const root = new THREE.Group();
  root.add(createGridFloor(theme, 26, 26));
  scene.add(root);

  const stages = Array.isArray(cfg.stages) ? (cfg.stages as Record<string, unknown>[]) : [];
  const showBotLane = cfg.show_bot_lane !== false;

  const startZ = -4.2;
  const endZ = 4.2;
  const userX = showBotLane ? -2.0 : 0;
  const botX = 2.0;

  // Sources
  const userNode = createVoxelUser("#f8fafc", theme.success_color);
  userNode.position.set(userX, 0, startZ);
  root.add(userNode);
  const userLbl = createLabelSprite(String(cfg.source_label || "IPHONE APP"), {
    color: theme.text_color,
    fontSize: 38,
    scale: 0.012,
  });
  userLbl.position.set(userX, 2.2, startZ);
  root.add(userLbl);

  if (showBotLane) {
    const botNode = createVoxelBot(theme, true);
    botNode.position.set(botX, 0, startZ);
    root.add(botNode);
    const botLbl = createLabelSprite(String(cfg.bot_label || "BOT SWARM"), {
      color: theme.secondary_color,
      fontSize: 38,
      scale: 0.012,
    });
    botLbl.position.set(botX, 2.2, startZ);
    root.add(botLbl);
  }

  // Lane rails
  const laneUser = createVoxelBox(0.18, 0.06, endZ - startZ, theme.accent_color, undefined, theme.accent_color, 0.35);
  laneUser.position.set(userX, 0.04, 0);
  root.add(laneUser);
  if (showBotLane) {
    const laneBot = createVoxelBox(0.18, 0.06, endZ - startZ, theme.secondary_color, undefined, theme.secondary_color, 0.35);
    laneBot.position.set(botX, 0.04, 0);
    root.add(laneBot);
  }

  // Checkpoints / Risk Gates
  const gates: THREE.Group[] = [];
  stages.forEach((st, idx) => {
    const z = THREE.MathUtils.lerp(-1.9, 1.8, stages.length === 1 ? 0.5 : idx / (stages.length - 1));
    const statusStr = String(st.status || "active");
    const col =
      statusStr === "pass"
        ? theme.success_color
        : statusStr === "block"
        ? theme.danger_color
        : statusStr === "warn"
        ? theme.highlight_color
        : theme.accent_color;

    const gateW = showBotLane ? 6.4 : 3.6;
    const plate = createVoxelBox(gateW, 0.24, 1.05, theme.surface_color, col, col, 0.14);
    plate.position.set(0, 0.42, z);
    root.add(plate);

    const tag = createLabelSprite(String(st.label || `Stage ${idx + 1}`), {
      color: col,
      bg: "#090b10ee",
      border: col,
      fontSize: 34,
      scale: 0.0115,
    });
    tag.position.set(-gateW / 2 + 1.5, 1.35, z);
    root.add(tag);

    if (showBotLane && statusStr === "block") {
      const barrier = createVoxelBox(1.8, 0.9, 0.18, theme.danger_color, "#ffffff", theme.danger_color, 0.6);
      barrier.position.set(botX, 0.95, z);
      root.add(barrier);
      const xm = createCrossMarker(theme.danger_color);
      xm.position.set(botX, 1.75, z);
      root.add(xm);
    }
    gates.push(plate);
  });

  // Destination server
  const target = createVoxelServer(String(cfg.target_label || "LOGIN API"), theme, theme.highlight_color);
  target.scale.setScalar(0.85);
  target.position.set(0, 0, endZ + 0.4);
  root.add(target);

  // Moving user & bot packets
  const userPackets: THREE.Group[] = [];
  const botPackets: THREE.Group[] = [];
  for (let i = 0; i < 4; i++) {
    const up = createVoxelPacket(theme.success_color);
    root.add(up);
    userPackets.push(up);
    if (showBotLane) {
      const bp = createVoxelPacket(theme.secondary_color);
      root.add(bp);
      botPackets.push(bp);
    }
  }

  return {
    overlay: {
      eyebrow: String(cfg.eyebrow || ""),
      title: String(cfg.title || ""),
    },
    update(t: number) {
      gates.forEach((g, idx) => {
        const pop = easeOutCubic((t - idx * 0.18) / 0.45);
        g.scale.setScalar(Math.max(0.01, pop));
      });
      userPackets.forEach((p, idx) => {
        const u = ((t * 0.34 + idx * 0.25) % 1 + 1) % 1;
        const z = THREE.MathUtils.lerp(startZ + 0.4, endZ, u);
        p.position.set(userX * (1 - Math.max(0, (u - 0.8) / 0.2)), 1.0 + Math.sin(u * Math.PI * 3) * 0.12, z);
      });
      botPackets.forEach((p, idx) => {
        const u = ((t * 0.48 + idx * 0.25) % 1 + 1) % 1;
        if (u < 0.56) {
          const z = THREE.MathUtils.lerp(startZ + 0.4, 0.2, u / 0.56);
          p.position.set(botX, 1.0, z);
          p.scale.setScalar(1);
        } else {
          // Deflect upward & shrink at barrier
          const b = (u - 0.56) / 0.44;
          p.position.set(botX + Math.sin(b * 3) * 0.4, 1.0 + b * 1.4, 0.2 - b * 0.9);
          p.scale.setScalar(Math.max(0.01, 1 - b));
        }
      });
    },
    dispose() {
      disposeGroup(root);
      scene.remove(root);
    },
  };
}

// 5. Voxel CPU Compute Load
function buildCpuCompute(
  scene: THREE.Scene,
  cfg: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  const root = new THREE.Group();
  root.add(createGridFloor(theme, 24, 24));
  scene.add(root);

  const loadPct = Math.max(5, Math.min(100, Number(cfg.core_load_percent ?? 92)));
  const stackCount = Math.max(2, Math.min(10, Number(cfg.stack_count ?? 7)));

  const cpu = createVoxelCpuChip(String(cfg.chip_label || "CPU"), theme, theme.highlight_color);
  cpu.position.set(1.8, 0, 0.2);
  root.add(cpu);

  const gear1 = createVoxelGear(theme.highlight_color, 0.72, 8);
  gear1.position.set(1.8, 1.45, 0.2);
  gear1.rotation.x = Math.PI / 2;
  const gear2 = createVoxelGear(theme.primary_color, 0.48, 6);
  gear2.position.set(2.55, 1.32, 0.95);
  gear2.rotation.x = Math.PI / 2;
  root.add(gear1, gear2);

  // Stacked workload blocks on left (e.g. Bcrypt cost stack)
  const stackBlocks: THREE.Group[] = [];
  for (let i = 0; i < stackCount; i++) {
    const col = i >= stackCount - 2 ? theme.highlight_color : theme.accent_color;
    const b = createVoxelBox(2.2, 0.34, 2.2, theme.surface_color, col, col, 0.18 + i * 0.04);
    b.position.set(-2.3, 0.26 + i * 0.42, 0.2);
    root.add(b);
    stackBlocks.push(b);
  }
  const stackLbl = createLabelSprite(String(cfg.workload_label || "BCRYPT HASH"), {
    color: theme.highlight_color,
    fontSize: 40,
    scale: 0.013,
  });
  stackLbl.position.set(-2.3, 0.26 + stackCount * 0.44 + 0.55, 0.2);
  root.add(stackLbl);

  const hashTag = createLabelSprite(String(cfg.hash_badge || "$2b$12$..."), {
    color: "#090b10",
    bg: theme.highlight_color,
    fontSize: 36,
    mono: true,
    scale: 0.012,
  });
  hashTag.position.set(-2.3, 0.2, 2.2);
  root.add(hashTag);

  // Utilization bars behind CPU
  const bars: THREE.Group[] = [];
  for (let i = 0; i < 4; i++) {
    const isHot = (i + 1) / 4 <= loadPct / 100 + 0.15;
    const barCol = isHot ? theme.danger_color : theme.success_color;
    const bar = createVoxelBox(0.55, 1.0, 0.55, barCol, "#f8fafc", barCol, 0.35);
    bar.position.set(0.6 + i * 0.78, 0.5, -2.5);
    root.add(bar);
    bars.push(bar);
  }

  return {
    overlay: {
      eyebrow: String(cfg.eyebrow || ""),
      title: String(cfg.title || ""),
      metric: `${loadPct}% CPU`,
      footer: String(cfg.caption || ""),
    },
    update(t: number) {
      gear1.rotation.z = t * 1.9;
      gear2.rotation.z = -t * 2.85;
      stackBlocks.forEach((b, idx) => {
        const pop = easeOutCubic((t - idx * 0.14) / 0.35);
        b.scale.setScalar(Math.max(0.01, pop));
        b.position.y = 0.26 + idx * 0.42 + (1 - pop) * 0.8;
      });
      bars.forEach((bar, idx) => {
        const h = (loadPct / 100) * 2.8 + Math.sin(t * 4.5 + idx * 1.1) * 0.28;
        const clamped = Math.max(0.25, h);
        bar.scale.y = clamped;
        bar.position.y = clamped / 2;
      });
    },
    dispose() {
      disposeGroup(root);
      scene.remove(root);
    },
  };
}

// 6. Voxel 3D Comparison (Dual Isometric Platforms & Rising Metric Towers)
function buildComparison(
  scene: THREE.Scene,
  cfg: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  const root = new THREE.Group();
  root.add(createGridFloor(theme, 26, 26));
  scene.add(root);

  const left = (cfg.left as Record<string, unknown>) || {};
  const right = (cfg.right as Record<string, unknown>) || {};
  const towers: { bar: THREE.Group; targetH: number; delay: number }[] = [];

  const sides = [
    { data: left, x: -2.65 },
    { data: right, x: 2.65 },
  ];

  sides.forEach(({ data, x }, sIdx) => {
    const color = resolveAccent(theme, String(data.accent || (sIdx === 0 ? "danger" : "success")));
    const platform = createVoxelBox(3.7, 0.32, 3.4, theme.surface_color, color);
    platform.position.set(x, 0.16, 0);
    root.add(platform);

    const heading = createLabelSprite(String(data.label || "Option"), {
      color,
      fontSize: 40,
      scale: 0.0115,
    });
    heading.position.set(x, 0.24, 2.25);
    root.add(heading);

    if (data.subtitle) {
      const sub = createLabelSprite(String(data.subtitle), {
        color: theme.muted_text_color,
        fontSize: 26,
        bold: false,
        scale: 0.0095,
      });
      sub.position.set(x, 0.24, 2.72);
      root.add(sub);
    }

    const metrics = Array.isArray(data.metrics) ? data.metrics.map(Number) : [60, 75, 80];
    const labels = Array.isArray(data.metric_labels) ? data.metric_labels.map(String) : [];
    const span = metrics.length > 1 ? 2.3 : 0;

    metrics.forEach((val, mIdx) => {
      const mx = x + (metrics.length === 1 ? 0 : -span / 2 + (mIdx / (metrics.length - 1)) * span);
      const targetH = Math.max(0.35, (Math.max(5, Math.min(100, val)) / 100) * 3.8);
      const bar = createVoxelBox(0.68, 1.0, 0.68, color, "#f8fafc", color, 0.25);
      bar.position.set(mx, 0.32 + 0.5, -0.1);
      root.add(bar);
      towers.push({ bar, targetH, delay: 0.25 + sIdx * 0.22 + mIdx * 0.12 });

      if (labels[mIdx]) {
        const ml = createLabelSprite(labels[mIdx], {
          color: theme.text_color,
          fontSize: 24,
          scale: 0.0072,
        });
        ml.position.set(mx, 0.42, 1.02);
        root.add(ml);
      }
    });
  });

  return {
    overlay: {
      eyebrow: String(cfg.eyebrow || ""),
      title: String(cfg.title || ""),
      footer: String(cfg.verdict || ""),
    },
    update(t: number) {
      towers.forEach(({ bar, targetH, delay }) => {
        const p = easeOutCubic((t - delay) / 0.85);
        const h = Math.max(0.05, targetH * p);
        bar.scale.y = h;
        bar.position.y = 0.32 + h / 2;
      });
    },
    dispose() {
      disposeGroup(root);
      scene.remove(root);
    },
  };
}

export function buildVoxelScene(
  templateId: string,
  scene: THREE.Scene,
  visualConfig: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  switch (templateId) {
    case "voxel_bot_swarm":
      return buildBotSwarm(scene, visualConfig, theme);
    case "voxel_title_stage":
      return buildTitleStage(scene, visualConfig, theme);
    case "voxel_server_rack":
      return buildServerRack(scene, visualConfig, theme);
    case "voxel_request_flow":
      return buildRequestFlow(scene, visualConfig, theme);
    case "voxel_cpu_compute":
      return buildCpuCompute(scene, visualConfig, theme);
    case "voxel_comparison":
      return buildComparison(scene, visualConfig, theme);
    case "voxel_load_balancer":
      return buildLoadBalancer(scene, visualConfig, theme);
    case "voxel_cache_hit_miss":
      return buildCacheHitMiss(scene, visualConfig, theme);
    case "voxel_message_queue":
      return buildMessageQueue(scene, visualConfig, theme);
    case "voxel_db_index":
      return buildDbIndex(scene, visualConfig, theme);
    case "voxel_microservices":
      return buildMicroservices(scene, visualConfig, theme);
    case "voxel_dns_tls_handshake":
      return buildDnsTlsHandshake(scene, visualConfig, theme);
    default:
      return buildTitleStage(scene, visualConfig, theme);
  }
}
