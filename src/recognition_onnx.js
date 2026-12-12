const status = document.querySelector("#load-status");
const picker = document.querySelector("#photo");
const addButton = document.querySelector("#add-photo");
const photoCount = document.querySelector("#photo-count");
const button = document.querySelector("#recognize");
const result = document.querySelector("#result");
const details = document.querySelector("#details");
const parts = document.querySelector("#parts");
const photoList = document.querySelector("#photo-list");
const photoRow = document.querySelector("#photo-row");
const views = document.querySelector("#views");
const maxPhotos = 3;
const selectedPhotos = [];

const manifestUrl = new URL("./models/manifest.json", location.href);
const cacheName = "herbagent-onnx-pilot-v6";
const modelNames = ["encoder.onnx", "head.onnx"];
const runtimeNames = ["ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"];
const assetNames = [...modelNames, ...runtimeNames];
const mean = [0.485, 0.456, 0.406];
const std = [0.229, 0.224, 0.225];
const cropSize = 224;
const pixelCount = cropSize * cropSize;
const featureSize = 576;
const defaultFusion = {
  version: "t05-laplacian-v1",
  method: "l2_quality_weighted_l2",
  quality: "laplacian_variance",
  quality_cap: 500,
};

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
  const workerUrl = new URL("./worker.js?v=6", location.href);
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
  const fusion = config.fusion ?? defaultFusion;
  if (fusion.version !== defaultFusion.version ||
      fusion.method !== defaultFusion.method || fusion.quality !== defaultFusion.quality ||
      !Number.isFinite(fusion.quality_cap) || fusion.quality_cap <= 0) {
    throw new Error("小样融合配置无效。");
  }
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
  manifest = {...config, fusion};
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
  updatePhotoControls();
}

function laplacianVariance(pixels) {
  const gray = new Float32Array(pixelCount);
  for (let index = 0; index < pixelCount; index += 1) {
    const offset = index * 4;
    gray[index] = pixels[offset] * 0.299 + pixels[offset + 1] * 0.587 + pixels[offset + 2] * 0.114;
  }

  let sum = 0;
  let sumSquares = 0;
  for (let row = 1; row < cropSize - 1; row += 1) {
    for (let column = 1; column < cropSize - 1; column += 1) {
      const index = row * cropSize + column;
      const laplacian = gray[index - cropSize] + gray[index + cropSize] +
        gray[index - 1] + gray[index + 1] - 4 * gray[index];
      sum += laplacian;
      sumSquares += laplacian * laplacian;
    }
  }
  const count = (cropSize - 2) ** 2;
  return Math.max(0, sumSquares / count - (sum / count) ** 2);
}

async function preprocess(file) {
  // The default applies EXIF orientation even on Chrome versions that reject "from-image".
  const bitmap = await createImageBitmap(file);
  try {
    const ratio = 256 / Math.min(bitmap.width, bitmap.height);
    const width = Math.round(bitmap.width * ratio);
    const height = Math.round(bitmap.height * ratio);
    const left = Math.floor((width - cropSize) / 2);
    const top = Math.floor((height - cropSize) / 2);
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = cropSize;
    const context = canvas.getContext("2d", {willReadFrequently: true});
    context.fillStyle = "#fff";
    context.fillRect(0, 0, cropSize, cropSize);
    context.imageSmoothingQuality = "low";
    context.drawImage(bitmap, -left, -top, width, height);
    const pixels = context.getImageData(0, 0, cropSize, cropSize).data;
    const values = new Float32Array(pixelCount * 3);
    for (let channel = 0; channel < 3; channel += 1) {
      for (let index = 0; index < pixelCount; index += 1) {
        values[channel * pixelCount + index] = (pixels[index * 4 + channel] / 255 - mean[channel]) / std[channel];
      }
    }
    return {
      images: new runtime.Tensor("float32", values, [1, 3, cropSize, cropSize]),
      quality: Math.min(manifest.fusion.quality_cap, laplacianVariance(pixels)),
    };
  } finally {
    bitmap.close();
  }
}

function normalize(features, message) {
  const norm = Math.sqrt(features.reduce((sum, value) => sum + value * value, 0));
  if (features.length !== featureSize || !Number.isFinite(norm) || norm <= 0) {
    throw new Error(message);
  }
  return Float32Array.from(features, value => value / norm);
}

async function predict(features) {
  const embedding = new runtime.Tensor("float32", features, [1, featureSize]);
  const logits = (await head.run({embedding})).logits.data;
  if (logits.length !== manifest.classes.length || !logits.every(Number.isFinite)) {
    throw new Error("模型输出无效。");
  }
  let best = 0;
  for (let index = 1; index < logits.length; index += 1) {
    if (logits[index] > logits[best]) best = index;
  }
  const total = logits.reduce((sum, logit) => sum + Math.exp(logit - logits[best]), 0);
  return {...manifest.classes[best], score: 1 / total};
}

function clearReport() {
  result.textContent = "";
  delete result.dataset.state;
  delete result.dataset.herbId;
  details.textContent = "";
  views.replaceChildren();
  views.hidden = true;
}

function updatePhotoControls() {
  const count = selectedPhotos.length;
  addButton.disabled = count >= maxPhotos;
  button.disabled = count === 0;
  parts.hidden = count === 0;
  photoCount.textContent = `已添加 ${count}/${maxPhotos} 张`;
}

function appendPhoto(file) {
  const row = photoRow.content.firstElementChild.cloneNode(true);
  row.querySelector(".photo-name").textContent = file.name;
  const preview = row.querySelector(".photo-preview");
  const previewUrl = URL.createObjectURL(file);
  preview.alt = file.name;
  preview.addEventListener("error", () => {
    preview.hidden = true;
    row.querySelector(".preview-error").hidden = false;
  }, {once: true});
  preview.src = previewUrl;
  const part = row.querySelector("select");
  part.setAttribute("aria-label", `${file.name} 的拍摄部位`);
  const photo = {file, part};
  selectedPhotos.push(photo);

  const remove = row.querySelector(".remove-photo");
  remove.setAttribute("aria-label", `移除照片 ${file.name}`);
  remove.addEventListener("click", () => {
    selectedPhotos.splice(selectedPhotos.indexOf(photo), 1);
    URL.revokeObjectURL(previewUrl);
    row.remove();
    clearReport();
    updatePhotoControls();
    addButton.focus();
  });
  photoList.append(row);
}

addButton.addEventListener("click", () => picker.click());

picker.addEventListener("change", () => {
  const files = Array.from(picker.files);
  picker.value = "";
  if (files.length === 0) return;

  clearReport();
  const remaining = maxPhotos - selectedPhotos.length;
  if (files.length > remaining) {
    result.dataset.state = "error";
    result.textContent = `最多添加 ${maxPhotos} 张照片，请选择不超过 ${remaining} 张。`;
    return;
  }
  files.forEach(appendPhoto);
  updatePhotoControls();
});

parts.addEventListener("change", clearReport);

button.addEventListener("click", async () => {
  if (selectedPhotos.length === 0) return;
  const photos = selectedPhotos.map(({file, part}) => ({file, label: part.options[part.selectedIndex].textContent}));
  addButton.disabled = true;
  parts.disabled = true;
  button.disabled = true;
  clearReport();
  result.dataset.state = "running";
  result.textContent = "正在本地推理…";
  const start = performance.now();

  try {
    const encodedViews = [];
    for (const [index, {file}] of photos.entries()) {
      try {
        const {images, quality} = await preprocess(file);
        const features = (await encoder.run({images})).features.data;
        encodedViews.push({features: normalize(features, "图像特征无效。"), quality});
      } catch (error) {
        throw new Error(`第 ${index + 1} 张图读取或编码失败：${error.message}`);
      }
    }

    const total = encodedViews.reduce((sum, view) => sum + view.quality, 0);
    const weights = encodedViews.map(view => total > 0 ? view.quality / total : 1 / encodedViews.length);
    const combined = new Float64Array(featureSize);
    for (const [viewIndex, view] of encodedViews.entries()) {
      for (let index = 0; index < combined.length; index += 1) {
        combined[index] += weights[viewIndex] * view.features[index];
      }
    }
    const candidate = await predict(normalize(combined, "融合特征无效。"));

    for (const [index, view] of encodedViews.entries()) {
      const single = photos.length === 1 ? candidate : await predict(view.features);
      const item = document.createElement("li");
      item.dataset.weight = weights[index];
      item.dataset.herbId = single.herb_id;
      item.textContent = `第 ${index + 1} 张（${photos[index].label}），权重 ${(weights[index] * 100).toFixed(1)}%，单图首选 ${single.label}（${single.herb_id}），模型分数 ${single.score.toFixed(3)}`;
      views.append(item);
    }
    views.hidden = false;
    result.dataset.state = "complete";
    result.dataset.herbId = candidate.herb_id;
    const prefix = photos.length === 1 ? "本地候选" : "融合候选";
    result.textContent = `${prefix}：${candidate.label}（${candidate.herb_id}），模型分数 ${candidate.score.toFixed(3)}`;
    const elapsed = Math.round(performance.now() - start);
    details.textContent = `编码 ${encodedViews.length} 次，模型版本 ${manifest.model_version}，用时 ${elapsed} 毫秒。`;
  } catch (error) {
    clearReport();
    result.dataset.state = "error";
    result.textContent = `无法运行识别：${error.message}`;
  } finally {
    parts.disabled = false;
    updatePhotoControls();
  }
});

loadPilot().catch(error => {
  status.dataset.state = "error";
  status.textContent = `模型加载失败：${error.message}。请接通电脑服务并刷新。`;
});
