import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { chromium } from "playwright-core";

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
};

function startStaticServer(distDir) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const urlPath = (req.url || "/").split("?")[0];
      const safeRel = path.normalize(urlPath).replace(/^(\.\.(\/|\\|$))+/, "");
      let filePath = path.join(distDir, safeRel === "/" ? "render3d.html" : safeRel);
      if (!filePath.startsWith(distDir) || !fs.existsSync(filePath)) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      const ext = path.extname(filePath).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
      fs.createReadStream(filePath).pipe(res);
    });
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      resolve({ server, port: addr.port });
    });
  });
}

async function main() {
  const specPath = process.argv[2];
  if (!specPath || !fs.existsSync(specPath)) {
    throw new Error(`Missing render spec JSON: ${specPath}`);
  }
  const spec = JSON.parse(fs.readFileSync(specPath, "utf-8"));
  const width = Math.max(160, Number(spec.width || 540));
  const height = Math.max(160, Number(spec.height || 960));
  const fps = Math.max(10, Math.min(60, Number(spec.fps || 24)));
  const duration = Math.max(3, Number(spec.duration_seconds || 6));
  const totalFrames = Math.max(1, Math.round(duration * fps));
  const distDir = path.dirname(path.resolve(spec.bundle_html));

  const { server, port } = await startStaticServer(distDir);
  let browser;
  let ffmpeg;
  try {
    browser = await chromium.launch({
      executablePath: spec.browser_path,
      headless: true,
      args: [
        "--use-gl=angle",
        "--use-angle=metal",
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--disable-dev-shm-usage",
        "--no-sandbox",
      ],
    });

    const context = await browser.newContext({
      viewport: { width, height },
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();
    page.on("pageerror", (err) => console.error("[pageerror]", err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") console.error("[console.error]", msg.text());
    });

    await page.goto(`http://127.0.0.1:${port}/render3d.html`, { waitUntil: "networkidle" });
    await page.waitForFunction(() => Boolean(window.__STUDIO_3D__ && window.__STUDIO_3D__.ready), {
      timeout: 15000,
    });

    await page.evaluate((payload) => {
      window.__STUDIO_3D__.init(payload);
    }, {
      template_id: spec.template_id,
      visual_config: spec.visual_config,
      theme: spec.theme,
      width,
      height,
      fps,
      duration_seconds: duration,
    });

    // Wait one tick for textures & shaders to flush
    await page.waitForTimeout(80);

    const outDir = path.dirname(path.resolve(spec.output_path));
    fs.mkdirSync(outDir, { recursive: true });

    const ffmpegArgs = [
      "-y",
      "-f", "image2pipe",
      "-vcodec", "png",
      "-r", String(fps),
      "-i", "-",
      "-c:v", "libx264",
      "-preset", spec.quality === "final" ? "medium" : "veryfast",
      "-crf", spec.quality === "final" ? "18" : "24",
      "-pix_fmt", "yuv420p",
      "-movflags", "+faststart",
      path.resolve(spec.output_path),
    ];

    ffmpeg = spawn("ffmpeg", ffmpegArgs, { stdio: ["pipe", "ignore", "pipe"] });
    let ffmpegErr = "";
    ffmpeg.stderr.on("data", (chunk) => {
      ffmpegErr += chunk.toString();
      if (ffmpegErr.length > 4000) ffmpegErr = ffmpegErr.slice(-4000);
    });

    const ffmpegDone = new Promise((resolve, reject) => {
      ffmpeg.on("error", reject);
      ffmpeg.on("close", (code) => {
        if (code === 0) resolve();
        else reject(new Error(`ffmpeg exited ${code}: ${ffmpegErr}`));
      });
    });

    for (let i = 0; i < totalFrames; i++) {
      const t = i / fps;
      await page.evaluate((timeVal) => window.__STUDIO_3D__.seek(timeVal), t);
      const png = await page.screenshot({ type: "png" });
      if (!ffmpeg.stdin.write(png)) {
        await new Promise((res) => ffmpeg.stdin.once("drain", res));
      }
    }
    ffmpeg.stdin.end();
    await ffmpegDone;
    console.log(`Rendered ${totalFrames} frames (${width}x${height}@${fps}fps) -> ${spec.output_path}`);
  } finally {
    if (browser) await browser.close().catch(() => {});
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
