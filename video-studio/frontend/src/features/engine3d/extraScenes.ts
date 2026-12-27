import * as THREE from "three";
import { resolveAccent } from "./themes";
import type { ThreeTheme, VoxelSceneInstance } from "./types";
import {
  createCrossMarker,
  createGridFloor,
  createLabelSprite,
  createVoxelBox,
  createVoxelCpuChip,
  createVoxelDatabase,
  createVoxelPacket,
  createVoxelServer,
  createVoxelShield,
  createVoxelUser,
  easeOutCubic,
} from "./voxelBuilders";

function disposeGroup(root: THREE.Object3D): void {
  root.traverse((obj) => {
    const anyObj = obj as THREE.Mesh;
    if (anyObj.geometry) anyObj.geometry.dispose();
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

// 7. Voxel Load Balancer & Pod Health Draining
export function buildLoadBalancer(
  scene: THREE.Scene,
  cfg: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  const root = new THREE.Group();
  root.add(createGridFloor(theme, 26, 26));
  scene.add(root);

  const backends = Array.isArray(cfg.backends)
    ? (cfg.backends as Record<string, unknown>[])
    : [];
  const count = Math.max(2, backends.length);

  // Incoming client cluster at top-back
  const client = createVoxelUser("#f1f5f9", theme.accent_color);
  client.position.set(0, 0, -4.4);
  root.add(client);

  // Central Load Balancer hub
  const lb = createVoxelShield(theme.highlight_color, theme);
  lb.scale.setScalar(0.95);
  lb.position.set(0, 0.25, -1.6);
  root.add(lb);

  const lbLbl = createLabelSprite(String(cfg.lb_label || "LOAD BALANCER"), {
    color: theme.highlight_color,
    bg: "#090b10ee",
    border: theme.highlight_color,
    fontSize: 32,
    scale: 0.0095,
  });
  lbLbl.position.set(0, 2.75, -1.6);
  root.add(lbLbl);

  const algoTag = createLabelSprite(String(cfg.algorithm || "Round Robin"), {
    color: theme.accent_color,
    fontSize: 24,
    mono: true,
    scale: 0.009,
  });
  algoTag.position.set(0, 0.25, -0.35);
  root.add(algoTag);

  const span = Math.min(7.8, (count - 1) * 2.15);
  const pods: { pos: THREE.Vector3; healthy: boolean; bar: THREE.Group; load: number }[] = [];
  const packets: { obj: THREE.Group; a: THREE.Vector3; b: THREE.Vector3; phase: number; speed: number }[] = [];

  backends.forEach((b, idx) => {
    const x = count === 1 ? 0 : -span / 2 + (idx / (count - 1)) * span;
    const z = 2.6;
    const status = String(b.status || "healthy");
    const healthy = status !== "down";
    const col =
      status === "down"
        ? theme.danger_color
        : status === "degraded"
        ? theme.highlight_color
        : theme.success_color;

    const srv = createVoxelServer(String(b.label || `API-${idx + 1}`), theme, col);
    srv.scale.setScalar(0.56);
    srv.position.set(x, 0, z);
    root.add(srv);

    const lbl = createLabelSprite(String(b.label || `API-${idx + 1}`), {
      color: col,
      bg: "#090b10ee",
      border: col,
      fontSize: 30,
      scale: 0.0085,
    });
    lbl.position.set(x, 1.85, z);
    root.add(lbl);

    const load = Math.max(0, Math.min(100, Number(b.load_percent ?? 50)));
    const bar = createVoxelBox(0.32, 1.0, 0.32, col, "#f8fafc", col, 0.35);
    bar.position.set(x, 0.5, z + 1.25);
    root.add(bar);

    const pStart = new THREE.Vector3(0, 1.1, -1.2);
    const pEnd = new THREE.Vector3(x, 0.9, z - 0.3);
    const mid = pStart.clone().lerp(pEnd, 0.5).add(new THREE.Vector3(0, 0.75, 0));
    const tube = new THREE.Mesh(
      new THREE.TubeGeometry(new THREE.QuadraticBezierCurve3(pStart, mid, pEnd), 20, 0.038, 6, false),
      new THREE.MeshBasicMaterial({
        color: col,
        transparent: true,
        opacity: healthy ? 0.62 : 0.2,
      })
    );
    root.add(tube);

    if (!healthy) {
      const xm = createCrossMarker(theme.danger_color);
      xm.scale.setScalar(1.1);
      xm.position.set(x, 1.35, z - 0.7);
      root.add(xm);
    } else {
      for (let k = 0; k < 2; k++) {
        const pkt = createVoxelPacket(col);
        pkt.scale.setScalar(0.55);
        root.add(pkt);
        packets.push({
          obj: pkt,
          a: pStart,
          b: pEnd,
          phase: (k * 0.5 + idx * 0.22) % 1,
          speed: 0.48,
        });
      }
    }

    pods.push({ pos: new THREE.Vector3(x, 0, z), healthy, bar, load });
  });

  // Incoming traffic stream into LB
  const inPackets: { obj: THREE.Group; phase: number }[] = [];
  for (let i = 0; i < 4; i++) {
    const pkt = createVoxelPacket(theme.accent_color);
    pkt.scale.setScalar(0.6);
    root.add(pkt);
    inPackets.push({ obj: pkt, phase: i * 0.25 });
  }

  return {
    overlay: {
      eyebrow: String(cfg.eyebrow || ""),
      title: String(cfg.title || ""),
      footer: String(cfg.footer_note || ""),
    },
    update(t: number) {
      inPackets.forEach((p) => {
        const u = (t * 0.55 + p.phase) % 1;
        p.obj.position.set(0, 1.15 + Math.sin(u * Math.PI) * 0.45, THREE.MathUtils.lerp(-4.0, -1.7, u));
      });
      packets.forEach((p) => {
        const u = (t * p.speed + p.phase) % 1;
        const pos = p.a.clone().lerp(p.b, u);
        pos.y += Math.sin(u * Math.PI) * 0.75;
        p.obj.position.copy(pos);
        p.obj.rotation.y = t * 2.4;
      });
      pods.forEach((pod, idx) => {
        if (!pod.healthy) {
          pod.bar.scale.y = 0.08;
          pod.bar.position.y = 0.04;
          return;
        }
        const h = 0.35 + (pod.load / 100) * 1.4 + Math.sin(t * 3.8 + idx) * 0.16;
        pod.bar.scale.y = h;
        pod.bar.position.y = h / 2;
      });
    },
    dispose() {
      disposeGroup(root);
      scene.remove(root);
    },
  };
}

// 8. Voxel Cache Hit vs Miss
export function buildCacheHitMiss(
  scene: THREE.Scene,
  cfg: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  const root = new THREE.Group();
  root.add(createGridFloor(theme, 26, 26));
  scene.add(root);

  const ratio = Math.max(5, Math.min(99, Number(cfg.hit_ratio_percent ?? 84)));

  // Client source
  const user = createVoxelUser("#f8fafc", theme.accent_color);
  user.position.set(0, 0, -4.1);
  root.add(user);

  // Cache layer (fast elevated Redis block on left)
  const cachePos = new THREE.Vector3(-2.1, 0, -0.3);
  const cache = createVoxelDatabase(theme.success_color, theme);
  cache.scale.setScalar(0.95);
  cache.position.copy(cachePos);
  root.add(cache);

  const cacheLbl = createLabelSprite(String(cfg.cache_label || "REDIS CACHE"), {
    color: theme.success_color,
    bg: "#090b10ee",
    border: theme.success_color,
    fontSize: 32,
    scale: 0.009,
  });
  cacheLbl.position.set(cachePos.x, 2.3, cachePos.z);
  root.add(cacheLbl);

  const hitBadge = createLabelSprite(String(cfg.hit_latency || "2 ms HIT"), {
    color: "#090b10",
    bg: theme.success_color,
    fontSize: 28,
    mono: true,
    scale: 0.009,
  });
  hitBadge.position.set(cachePos.x, 0.28, cachePos.z + 1.55);
  root.add(hitBadge);

  // DB layer (deep disk storage on right-front)
  const dbPos = new THREE.Vector3(2.1, 0, 2.5);
  const db = createVoxelDatabase(theme.highlight_color, theme);
  db.scale.setScalar(1.05);
  db.position.copy(dbPos);
  root.add(db);

  const dbLbl = createLabelSprite(String(cfg.db_label || "POSTGRES DB"), {
    color: theme.highlight_color,
    bg: "#090b10ee",
    border: theme.highlight_color,
    fontSize: 32,
    scale: 0.009,
  });
  dbLbl.position.set(dbPos.x, 2.45, dbPos.z);
  root.add(dbLbl);

  const missBadge = createLabelSprite(String(cfg.miss_latency || "85 ms MISS"), {
    color: "#090b10",
    bg: theme.danger_color,
    fontSize: 28,
    mono: true,
    scale: 0.009,
  });
  missBadge.position.set(dbPos.x, 0.28, dbPos.z + 1.65);
  root.add(missBadge);

  // Curved tubes
  const start = new THREE.Vector3(0, 1.0, -3.7);
  const hitMid = new THREE.Vector3(-1.8, 1.7, -2.0);
  const hitCurve = new THREE.QuadraticBezierCurve3(start, hitMid, new THREE.Vector3(cachePos.x, 1.2, cachePos.z));
  root.add(
    new THREE.Mesh(
      new THREE.TubeGeometry(hitCurve, 24, 0.05, 6, false),
      new THREE.MeshBasicMaterial({ color: theme.success_color, transparent: true, opacity: 0.65 })
    )
  );

  const missCurve = new THREE.QuadraticBezierCurve3(
    start,
    new THREE.Vector3(2.2, 2.1, -1.1),
    new THREE.Vector3(dbPos.x, 1.2, dbPos.z)
  );
  root.add(
    new THREE.Mesh(
      new THREE.TubeGeometry(missCurve, 28, 0.045, 6, false),
      new THREE.MeshBasicMaterial({ color: theme.danger_color, transparent: true, opacity: 0.48 })
    )
  );

  const hitPkts: THREE.Group[] = [];
  for (let i = 0; i < 4; i++) {
    const p = createVoxelPacket(theme.success_color);
    p.scale.setScalar(0.58);
    root.add(p);
    hitPkts.push(p);
  }
  const missPkts: THREE.Group[] = [];
  for (let i = 0; i < 2; i++) {
    const p = createVoxelPacket(theme.danger_color);
    p.scale.setScalar(0.58);
    root.add(p);
    missPkts.push(p);
  }

  return {
    overlay: {
      eyebrow: String(cfg.eyebrow || ""),
      title: String(cfg.title || ""),
      metric: `${ratio}% HIT`,
      footer: String(cfg.footer_note || ""),
    },
    update(t: number) {
      hitPkts.forEach((p, idx) => {
        // Fast ping-pong bounce on cache hit
        const cycle = (t * 0.85 + idx * 0.25) % 1;
        const u = cycle < 0.5 ? cycle * 2 : (1 - cycle) * 2;
        p.position.copy(hitCurve.getPoint(u));
        p.rotation.y = t * 3.0;
      });
      missPkts.forEach((p, idx) => {
        // Slower round-trip to disk DB
        const cycle = (t * 0.34 + idx * 0.5) % 1;
        const u = cycle < 0.5 ? cycle * 2 : (1 - cycle) * 2;
        p.position.copy(missCurve.getPoint(u));
        p.rotation.y = -t * 1.8;
      });
    },
    dispose() {
      disposeGroup(root);
      scene.remove(root);
    },
  };
}

// 9. Voxel Message Queue & Worker Pool
export function buildMessageQueue(
  scene: THREE.Scene,
  cfg: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  const root = new THREE.Group();
  root.add(createGridFloor(theme, 26, 26));
  scene.add(root);

  const workerCount = Math.max(1, Math.min(5, Number(cfg.worker_count ?? 3)));
  const queuedJobs = Math.max(2, Math.min(12, Number(cfg.queued_jobs ?? 6)));

  // Producer node (back)
  const prod = createVoxelServer(String(cfg.producer_label || "PRODUCERS"), theme, theme.primary_color);
  prod.scale.setScalar(0.62);
  prod.position.set(0, 0, -4.1);
  root.add(prod);

  // Conveyor belt / Kafka queue channel in center
  const belt = createVoxelBox(2.2, 0.28, 4.6, theme.surface_color, theme.highlight_color, theme.highlight_color, 0.12);
  belt.position.set(0, 0.18, -0.4);
  root.add(belt);

  const qLbl = createLabelSprite(String(cfg.queue_label || "KAFKA TOPIC"), {
    color: theme.highlight_color,
    bg: "#090b10ee",
    border: theme.highlight_color,
    fontSize: 30,
    scale: 0.0088,
  });
  qLbl.position.set(0, 1.55, -0.4);
  root.add(qLbl);

  const jobColors = [theme.accent_color, theme.secondary_color, theme.primary_color, theme.highlight_color];
  const jobs: { obj: THREE.Group; phase: number }[] = [];
  for (let i = 0; i < queuedJobs; i++) {
    const col = jobColors[i % jobColors.length];
    const cube = createVoxelBox(0.62, 0.42, 0.56, col, "#f8fafc", col, 0.28);
    root.add(cube);
    jobs.push({ obj: cube, phase: i / queuedJobs });
  }

  // Worker pool across foreground
  const span = Math.min(6.4, (workerCount - 1) * 2.3);
  const workers: THREE.Group[] = [];
  for (let i = 0; i < workerCount; i++) {
    const x = workerCount === 1 ? 0 : -span / 2 + (i / (workerCount - 1)) * span;
    const w = createVoxelCpuChip(`W${i + 1}`, theme, theme.success_color);
    w.scale.setScalar(0.45);
    w.position.set(x, 0, 3.2);
    root.add(w);
    workers.push(w);
  }

  return {
    overlay: {
      eyebrow: String(cfg.eyebrow || ""),
      title: String(cfg.title || ""),
      metric: String(cfg.metric_label || ""),
      footer: String(cfg.footer_note || ""),
    },
    update(t: number) {
      jobs.forEach((j, idx) => {
        const u = ((t * 0.24 + j.phase) % 1 + 1) % 1;
        const z = THREE.MathUtils.lerp(-2.5, 1.75, u);
        const lane = ((idx % 2) - 0.5) * 0.72;
        j.obj.position.set(lane, 0.58 + Math.sin(t * 4 + idx) * 0.04, z);
        const s = u < 0.08 ? u / 0.08 : u > 0.92 ? (1 - u) / 0.08 : 1;
        j.obj.scale.setScalar(Math.max(0.01, s));
      });
      workers.forEach((w, idx) => {
        w.position.y = Math.sin(t * 3.2 + idx * 1.1) * 0.05;
      });
    },
    dispose() {
      disposeGroup(root);
      scene.remove(root);
    },
  };
}

// 10. Voxel Database B-Tree Index vs Full Scan
export function buildDbIndex(
  scene: THREE.Scene,
  cfg: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  const root = new THREE.Group();
  root.add(createGridFloor(theme, 26, 26));
  scene.add(root);

  const rowCount = Math.max(4, Math.min(12, Number(cfg.row_count ?? 8)));
  const targetIdx = Math.floor(rowCount * 0.7);

  // LEFT: Full Table Scan O(n)
  const leftLbl = createLabelSprite(String(cfg.left_label || "FULL SCAN O(n)"), {
    color: theme.danger_color,
    fontSize: 32,
    scale: 0.009,
  });
  leftLbl.position.set(-2.2, 0.25, 3.6);
  root.add(leftLbl);

  const scanRows: THREE.Mesh[] = [];
  for (let i = 0; i < rowCount; i++) {
    const z = THREE.MathUtils.lerp(-2.8, 2.5, i / Math.max(1, rowCount - 1));
    const isTarget = i === targetIdx;
    const mat = new THREE.MeshStandardMaterial({
      color: isTarget ? theme.highlight_color : theme.surface_color,
      roughness: 0.5,
      emissive: new THREE.Color(isTarget ? theme.highlight_color : theme.danger_color),
      emissiveIntensity: 0.08,
    });
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.34, 0.42), mat);
    mesh.position.set(-2.2, 0.2, z);
    root.add(mesh);
    scanRows.push(mesh);
  }
  const scanBeam = createVoxelBox(2.7, 0.14, 0.55, theme.danger_color, "#ffffff", theme.danger_color, 0.75);
  scanBeam.position.set(-2.2, 0.52, -2.8);
  root.add(scanBeam);

  // RIGHT: B-Tree O(log n)
  const rightLbl = createLabelSprite(String(cfg.right_label || "B-TREE O(log n)"), {
    color: theme.success_color,
    fontSize: 32,
    scale: 0.009,
  });
  rightLbl.position.set(2.2, 0.25, 3.6);
  root.add(rightLbl);

  const treeLevels = [
    [new THREE.Vector3(2.2, 3.1, -1.6)],
    [new THREE.Vector3(1.2, 1.8, 0.0), new THREE.Vector3(3.2, 1.8, 0.0)],
    [
      new THREE.Vector3(0.7, 0.5, 1.5),
      new THREE.Vector3(1.7, 0.5, 1.5),
      new THREE.Vector3(2.7, 0.5, 1.5),
      new THREE.Vector3(3.7, 0.5, 1.5),
    ],
  ];
  const activePath = [treeLevels[0][0], treeLevels[1][1], treeLevels[2][2]];

  treeLevels.forEach((lvl, li) => {
    lvl.forEach((pos, ni) => {
      const onPath = activePath[li] === pos;
      const col = onPath ? theme.success_color : theme.accent_color;
      const node = createVoxelBox(0.72, 0.52, 0.62, onPath ? col : theme.surface_color, col, col, onPath ? 0.55 : 0.1);
      node.position.copy(pos);
      root.add(node);

      if (li > 0) {
        const parent = treeLevels[li - 1][Math.floor(ni / 2)];
        const isEdgeActive = activePath[li] === pos && activePath[li - 1] === parent;
        const curve = new THREE.LineCurve3(parent, pos);
        root.add(
          new THREE.Mesh(
            new THREE.TubeGeometry(curve, 6, 0.04, 6, false),
            new THREE.MeshBasicMaterial({
              color: isEdgeActive ? theme.success_color : theme.border_color,
              transparent: true,
              opacity: isEdgeActive ? 0.9 : 0.45,
            })
          )
        );
      }
    });
  });

  const hopDot = createVoxelPacket(theme.highlight_color);
  hopDot.scale.setScalar(0.65);
  root.add(hopDot);

  return {
    overlay: {
      eyebrow: String(cfg.eyebrow || ""),
      title: String(cfg.title || ""),
      metric: String(cfg.target_key || ""),
      footer: String(cfg.footer_note || ""),
    },
    update(t: number, duration: number) {
      const loop = (t % Math.max(3.5, duration * 0.7)) / Math.max(3.5, duration * 0.7);
      // Scan beam walks linearly across every row
      const curIdx = Math.min(rowCount - 1, Math.floor(loop * rowCount));
      const z = THREE.MathUtils.lerp(-2.8, 2.5, (loop * rowCount) / rowCount);
      scanBeam.position.z = z;
      scanRows.forEach((mesh, i) => {
        const m = mesh.material as THREE.MeshStandardMaterial;
        m.emissiveIntensity = i === targetIdx ? 0.75 : i <= curIdx ? 0.42 : 0.05;
      });

      // B-Tree hops straight down 3 nodes fast
      const fast = Math.min(1, loop * 2.1);
      if (fast < 0.5) {
        hopDot.position.lerpVectors(activePath[0], activePath[1], fast * 2);
      } else {
        hopDot.position.lerpVectors(activePath[1], activePath[2], (fast - 0.5) * 2);
      }
      hopDot.position.y += 0.42;
    },
    dispose() {
      disposeGroup(root);
      scene.remove(root);
    },
  };
}

// 11. Voxel Microservices Mesh & Circuit Breaker
export function buildMicroservices(
  scene: THREE.Scene,
  cfg: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  const root = new THREE.Group();
  root.add(createGridFloor(theme, 26, 26));
  scene.add(root);

  const services = Array.isArray(cfg.services)
    ? (cfg.services as Record<string, unknown>[])
    : [];

  const gwPos = new THREE.Vector3(0, 0, -2.5);
  const gw = createVoxelServer(String(cfg.gateway_label || "API GATEWAY"), theme, theme.accent_color);
  gw.scale.setScalar(0.66);
  gw.position.copy(gwPos);
  root.add(gw);

  const gwLbl = createLabelSprite(String(cfg.gateway_label || "API GATEWAY"), {
    color: theme.accent_color,
    bg: "#090b10ee",
    border: theme.accent_color,
    fontSize: 30,
    scale: 0.0088,
  });
  gwLbl.position.set(0, 2.15, -2.5);
  root.add(gwLbl);

  const radius = 3.9;
  const packets: { obj: THREE.Group; curve: THREE.QuadraticBezierCurve3; phase: number; tripped: boolean }[] = [];
  const svcObjs: THREE.Group[] = [];

  services.forEach((s, idx) => {
    const tNorm = services.length === 1 ? 0.5 : idx / (services.length - 1);
    const angle = THREE.MathUtils.lerp(-Math.PI * 0.42, Math.PI * 0.42, tNorm);
    const x = Math.sin(angle) * radius;
    const z = -1.2 + Math.cos(angle) * radius;
    const status = String(s.status || "healthy");
    const tripped = status === "tripped";
    const col = tripped
      ? theme.danger_color
      : status === "degraded"
      ? theme.highlight_color
      : resolveAccent(theme, String(s.accent || "success"));

    const g = new THREE.Group();
    g.position.set(x, 0, z);
    const box = createVoxelBox(1.25, 1.25, 1.25, theme.surface_color, col, col, tripped ? 0.4 : 0.16);
    box.position.y = 0.65;
    g.add(box);
    const lbl = createLabelSprite(String(s.label || `S${idx + 1}`), {
      color: col,
      bg: "#090b10ee",
      border: col,
      fontSize: 28,
      scale: 0.0085,
    });
    lbl.position.set(0, 1.85, 0);
    g.add(lbl);

    if (tripped) {
      const xm = createCrossMarker(theme.danger_color);
      xm.scale.setScalar(1.2);
      xm.position.set(0, 0.9, -0.95);
      g.add(xm);
    }
    root.add(g);
    svcObjs.push(g);

    const p1 = new THREE.Vector3(0, 0.85, -2.0);
    const p2 = new THREE.Vector3(x, 0.75, z);
    const mid = p1.clone().lerp(p2, 0.5).add(new THREE.Vector3(0, 0.85, 0));
    const curve = new THREE.QuadraticBezierCurve3(p1, mid, p2);
    root.add(
      new THREE.Mesh(
        new THREE.TubeGeometry(curve, 22, 0.04, 6, false),
        new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: tripped ? 0.25 : 0.62 })
      )
    );

    const pkt = createVoxelPacket(col);
    pkt.scale.setScalar(0.54);
    root.add(pkt);
    packets.push({ obj: pkt, curve, phase: idx * 0.19, tripped });
  });

  return {
    overlay: {
      eyebrow: String(cfg.eyebrow || ""),
      title: String(cfg.title || ""),
      footer: String(cfg.footer_note || ""),
    },
    update(t: number) {
      svcObjs.forEach((g, idx) => {
        const pop = easeOutCubic((t - idx * 0.12) / 0.5);
        g.scale.setScalar(Math.max(0.01, pop));
      });
      packets.forEach((p) => {
        const u = ((t * 0.45 + p.phase) % 1 + 1) % 1;
        if (p.tripped && u > 0.55) {
          p.obj.scale.setScalar(0.01);
          return;
        }
        p.obj.scale.setScalar(0.54);
        p.obj.position.copy(p.curve.getPoint(u));
        p.obj.rotation.y = t * 2.1;
      });
    },
    dispose() {
      disposeGroup(root);
      scene.remove(root);
    },
  };
}

// 12. Voxel DNS / TLS Handshake Sequence
export function buildDnsTlsHandshake(
  scene: THREE.Scene,
  cfg: Record<string, unknown>,
  theme: ThreeTheme
): VoxelSceneInstance {
  const root = new THREE.Group();
  root.add(createGridFloor(theme, 26, 26));
  scene.add(root);

  const steps = Array.isArray(cfg.steps)
    ? (cfg.steps as Record<string, unknown>[])
    : [];
  const leftX = -2.35;
  const rightX = 2.35;

  const client = createVoxelUser("#f8fafc", theme.accent_color);
  client.position.set(leftX, 0, -3.4);
  root.add(client);
  const cLbl = createLabelSprite(String(cfg.client_label || "BROWSER"), {
    color: theme.accent_color,
    bg: "#090b10ee",
    border: theme.accent_color,
    fontSize: 30,
    scale: 0.0088,
  });
  cLbl.position.set(leftX, 2.2, -3.4);
  root.add(cLbl);

  const server = createVoxelServer(String(cfg.server_label || "ORIGIN TLS"), theme, theme.success_color);
  server.scale.setScalar(0.62);
  server.position.set(rightX, 0, -3.4);
  root.add(server);
  const sLbl = createLabelSprite(String(cfg.server_label || "ORIGIN TLS"), {
    color: theme.success_color,
    bg: "#090b10ee",
    border: theme.success_color,
    fontSize: 30,
    scale: 0.0088,
  });
  sLbl.position.set(rightX, 2.2, -3.4);
  root.add(sLbl);

  // Lifelines
  const lineLen = 6.2;
  const railL = createVoxelBox(0.12, 0.08, lineLen, theme.accent_color, undefined, theme.accent_color, 0.35);
  railL.position.set(leftX, 0.08, 0.2);
  const railR = createVoxelBox(0.12, 0.08, lineLen, theme.success_color, undefined, theme.success_color, 0.35);
  railR.position.set(rightX, 0.08, 0.2);
  root.add(railL, railR);

  const stepItems: { pkt: THREE.Group; bar: THREE.Mesh; startX: number; endX: number; z: number }[] = [];
  steps.forEach((st, idx) => {
    const z = THREE.MathUtils.lerp(-1.5, 2.7, steps.length === 1 ? 0.5 : idx / (steps.length - 1));
    const toRight = String(st.direction || "right") === "right";
    const col = resolveAccent(theme, String(st.accent || "accent"));

    const bar = new THREE.Mesh(
      new THREE.BoxGeometry(Math.abs(rightX - leftX), 0.06, 0.08),
      new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.55 })
    );
    bar.position.set(0, 0.45, z);
    root.add(bar);

    const lbl = createLabelSprite(String(st.label || `Step ${idx + 1}`), {
      color: col,
      bg: "#090b10f0",
      border: col,
      fontSize: 28,
      scale: 0.0082,
    });
    lbl.position.set(0, 1.05, z);
    root.add(lbl);

    const pkt = createVoxelPacket(col);
    pkt.scale.setScalar(0.62);
    root.add(pkt);
    stepItems.push({
      pkt,
      bar,
      startX: toRight ? leftX : rightX,
      endX: toRight ? rightX : leftX,
      z,
    });
  });

  return {
    overlay: {
      eyebrow: String(cfg.eyebrow || ""),
      title: String(cfg.title || ""),
      footer: String(cfg.footer_note || ""),
    },
    update(t: number, duration: number) {
      const seg = Math.max(0.8, (duration * 0.8) / Math.max(1, stepItems.length));
      stepItems.forEach((item, idx) => {
        const local = (t - idx * seg) / seg;
        const u = Math.max(0, Math.min(1, local));
        item.pkt.position.set(
          THREE.MathUtils.lerp(item.startX, item.endX, u),
          0.62 + Math.sin(u * Math.PI) * 0.35,
          item.z
        );
        item.pkt.visible = local >= 0;
        item.bar.visible = local >= 0;
      });
    },
    dispose() {
      disposeGroup(root);
      scene.remove(root);
    },
  };
}
