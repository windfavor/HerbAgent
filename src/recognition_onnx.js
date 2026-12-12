const status = document.querySelector("#load-status");
const picker = document.querySelector("#photo");
const button = document.querySelector("#recognize");
const result = document.querySelector("#result");
const details = document.querySelector("#details");

const manifestUrl = new URL("./models/manifest.json", location.href);
const cacheName = "herbagent-onnx-pilot-v2";
const modelNames = ["encoder.onnx", "head.onnx"];
const runtimeNames = ["ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"];
const assetNames = [...modelNames, ...runtimeNames];
const mean = [0.485, 0.456, 0.406];
const std = [0.229, 0.224, 0.225];

let runtime;
let manifest;
let encoder;
let head;

async function get(url) {
  const response = await fetch(url, {cache: "no-store"});
  if (!response.ok) throw new Error(`请求失败（${response.status}）`);
  return response;
}

async function verifiedAsset(name, info, base) {
  const url = new URL(info?.url, location.href);
  if (url.href !== new URL(name, base).href || !/^[a-f0-9]{64}$/.test(info.sha256)) {
    throw new Error("模型资源地址或哈希无效。");
  }
  const response = await get(url);
  const bytes = await response.clone().arrayBuffer();
  const raw = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  const digest = Array.from(raw, part => part.toString(16).padStart(2, "0")).join("");
  if (digest !== info.sha256) throw new Error(`资源校验失败：${name}`);
  return {url, bytes, response};
}

async function cacheOffline(assets, manifestResponse) {
  const workerUrl = new URL("./worker.js?v=2", location.href);
  const workers = navigator.serviceWorker;
  const usesThisWorker = () => workers.controller?.scriptURL === workerUrl.href;
  if (!usesThisWorker()) {
    await workers.register(workerUrl, {updateViaCache: "none"});
    await new Promise((resolve, reject) => {
      const finish = error => {
        clearTimeout(timer);
        workers.removeEventListener("controllerchange", onControllerChange);
        if (error) reject(error);
        else resolve();
      };
      const onControllerChange = () => {
        if (usesThisWorker()) finish();
      };
      const timer = setTimeout(() => finish(new Error("新版离线组件未能接管页面。")), 10000);
      workers.addEventListener("controllerchange", onControllerChange);
      onControllerChange();
    });
  }

  const cache = await caches.open(cacheName);
  for (const asset of Object.values(assets)) {
    await cache.put(asset.url, asset.response);
  }
  await cache.put(manifestUrl, manifestResponse);
}

async function loadPilot() {
  const response = await get(manifestUrl);
  const config = await response.clone().json();
  if (config.schema_version !== "herbagent-onnx-pilot-v1" ||
      !/^[a-f0-9]{16}$/.test(config.model_version) ||
      config.classes.length !== 2 ||
      !config.classes.every((entry, index) => entry.index === index)) {
    throw new Error("小样模型清单格式不匹配。");
  }
  const base = new URL(`./assets/${config.model_version}/`, location.href);
  const assets = Object.fromEntries(await Promise.all(
    assetNames.map(async name => [name, await verifiedAsset(name, config.assets[name], base)]),
  ));

  const ort = await import(assets[runtimeNames[0]].url.href);
  ort.env.wasm.numThreads = 1;
  ort.env.wasm.proxy = false;
  ort.env.wasm.wasmPaths = {
    mjs: assets[runtimeNames[1]].url.href,
    wasm: assets[runtimeNames[2]].url.href,
  };
  const options = {executionProviders: ["wasm"]};
  const imageEncoder = await ort.InferenceSession.create(assets["encoder.onnx"].bytes, options);
  const classifier = await ort.InferenceSession.create(assets["head.onnx"].bytes, options);
  runtime = ort;
  manifest = config;
  encoder = imageEncoder;
  head = classifier;

  try {
    await cacheOffline(assets, response);
    status.dataset.state = "offline-ready";
    status.textContent = "模型和页面已缓存，可以测试离线推理。";
  } catch (error) {
    status.dataset.state = "ready";
    status.textContent = `模型已就绪。离线缓存未完成：${error.message}`;
  }
  picker.disabled = false;
}

async function preprocess(file) {
  // The default applies EXIF orientation even on Chrome versions that reject "from-image".
  const bitmap = await createImageBitmap(file);
  try {
    const ratio = 256 / Math.min(bitmap.width, bitmap.height);
    const width = Math.round(bitmap.width * ratio);
    const height = Math.round(bitmap.height * ratio);
    const left = Math.floor((width - 224) / 2);
    const top = Math.floor((height - 224) / 2);
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 224;
    const context = canvas.getContext("2d", {willReadFrequently: true});
    context.fillStyle = "#fff";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.imageSmoothingQuality = "low";
    context.drawImage(bitmap, -left, -top, width, height);
    const pixels = context.getImageData(0, 0, 224, 224).data;
    const length = 224 * 224;
    const values = new Float32Array(length * 3);
    for (let channel = 0; channel < 3; channel += 1) {
      for (let index = 0; index < length; index += 1) {
        values[channel * length + index] = (pixels[index * 4 + channel] / 255 - mean[channel]) / std[channel];
      }
    }
    return new runtime.Tensor("float32", values, [1, 3, 224, 224]);
  } finally {
    bitmap.close();
  }
}

picker.addEventListener("change", () => {
  button.disabled = picker.files.length !== 1;
  result.textContent = "";
  details.textContent = "";
});

button.addEventListener("click", async () => {
  const file = picker.files[0];
  if (!file) return;
  picker.disabled = true;
  button.disabled = true;
  result.dataset.state = "running";
  result.textContent = "正在本地推理…";
  const start = performance.now();
  try {
    const images = await preprocess(file);
    const encoded = (await encoder.run({images})).features.data;
    const norm = Math.sqrt(encoded.reduce((sum, value) => sum + value * value, 0));
    if (encoded.length !== 576 || !Number.isFinite(norm) || norm <= 0) throw new Error("图像特征无效。");
    const embedding = new runtime.Tensor("float32", Float32Array.from(encoded, value => value / norm), [1, 576]);
    const scores = (await head.run({embedding})).logits.data;
    if (scores.length !== manifest.classes.length || !scores.every(Number.isFinite)) {
      throw new Error("模型输出无效。");
    }
    const index = scores[1] > scores[0] ? 1 : 0;
    const candidate = manifest.classes[index];
    result.dataset.state = "complete";
    result.dataset.herbId = candidate.herb_id;
    result.textContent = `本地候选：${candidate.label}（${candidate.herb_id}）`;
    details.textContent = `模型版本 ${manifest.model_version}，用时 ${Math.round(performance.now() - start)} 毫秒。`;
  } catch (error) {
    result.dataset.state = "error";
    result.textContent = `无法运行识别：${error.message}`;
    details.textContent = "";
  } finally {
    picker.disabled = false;
    button.disabled = false;
  }
});

loadPilot().catch(error => {
  status.dataset.state = "error";
  status.textContent = `模型加载失败：${error.message}。请接通电脑服务并刷新。`;
});
