const status = document.querySelector("#load-status");
const picker = document.querySelector("#photo");
const camera = document.querySelector("#camera");
const takePhoto = document.querySelector("#take-photo");
const cameraPanel = document.querySelector("#camera-panel");
const cameraVideo = document.querySelector("#camera-video");
const cameraCapture = document.querySelector("#camera-capture");
const cameraClose = document.querySelector("#camera-close");
const addButton = document.querySelector("#add-photo");
const photoCount = document.querySelector("#photo-count");
const photoError = document.querySelector("#photo-error");
const button = document.querySelector("#recognize");
const resultsPanel = document.querySelector(".results");
const result = document.querySelector("#result");
const details = document.querySelector("#details");
const parts = document.querySelector("#parts");
const photoList = document.querySelector("#photo-list");
const photoRow = document.querySelector("#photo-row");
const views = document.querySelector("#views");
const cloudForm = document.querySelector("#cloud-form");
const cloudNotes = document.querySelector("#cloud-notes");
const consent = document.querySelector("#cloud-consent");
const cloudButton = document.querySelector("#cloud-review");
const cloudStatus = document.querySelector("#cloud-status");
const comparison = document.querySelector("#comparison");
const cloudCandidates = document.querySelector("#cloud-candidates");
const localActions = document.querySelector("#local-actions");
const knowledgeSelection = document.querySelector("#knowledge-selection");
const knowledgeLinks = document.querySelector("#knowledge-links");
const knowledgeFeedback = document.querySelector("#knowledge-feedback");
const clearKnowledge = document.querySelector("#clear-knowledge");
const maxPhotos = 3;
const selectedPhotos = [];
const partNames = Object.fromEntries(Array.from(photoRow.content.querySelectorAll("option"),
  option => [option.value, option.textContent]));

const recognitionBase = new URL("./", import.meta.url);
const manifestUrl = new URL("./models/manifest.json", recognitionBase);
const cacheName = "herbagent-onnx-pilot-v12";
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
let busy = false;
let cameraRequest = 0;
let localResult;
let session;
let upload;
let review;

async function get(url) {
  const response = await fetch(url, {cache: "no-store"});
  if (!response.ok) throw new Error(`请求失败（${response.status}）`);
  return response;
}

async function verifiedAsset(name, info, base) {
  const url = new URL(info?.url, recognitionBase);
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
  const workerUrl = new URL("./worker.js?v=12", recognitionBase);
  const workers = navigator.serviceWorker;
  const usesThisWorker = () => workers.controller?.scriptURL === workerUrl.href;
  if (!usesThisWorker()) {
    const scope = location.pathname === "/" ? "/" : new URL(".", workerUrl).pathname;
    await workers.register(workerUrl, {scope, updateViaCache: "none"});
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
      !Array.isArray(config.classes) || config.classes.length < 2 ||
      new Set(config.classes.map(entry => entry.herb_id)).size !== config.classes.length ||
      !config.classes.every((entry, index) => entry.index === index && entry.herb_id && entry.label)) {
    throw new Error("小样模型清单格式不匹配。");
  }
  const rejection = config.rejection;
  if (rejection && (
    rejection.version !== "softmax-cosine-v1" ||
    ![rejection.min_score, rejection.min_cosine].every(value => Number.isFinite(value) && value >= 0 && value <= 1) ||
    !Array.isArray(rejection.prototypes) || rejection.prototypes.length !== config.classes.length ||
    !rejection.prototypes.every(groups => Array.isArray(groups) && groups.length > 0 && groups.every(
      vector => Array.isArray(vector) && vector.length === featureSize && vector.every(Number.isFinite),
    ))
  )) {
    throw new Error("模型拒识配置无效。");
  }
  const base = new URL(`./assets/${config.model_version}/`, recognitionBase);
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
  const peak = logits.reduce((highest, logit) => Math.max(highest, logit), -Infinity);
  const powers = Array.from(logits, logit => Math.exp(logit - peak));
  const total = powers.reduce((sum, value) => sum + value, 0);
  const candidates = manifest.classes
    .map((candidate, index) => ({...candidate, score: powers[index] / total}))
    .sort((a, b) => b.score - a.score)
    .slice(0, 3);
  const [first] = candidates;
  const rule = manifest.rejection;
  if (!rule || first.score < rule.min_score) return [];
  const hasSupport = rule.prototypes[first.index].some(reference => {
    const cosine = features.reduce((sum, value, index) => sum + value * reference[index], 0);
    return cosine >= rule.min_cosine;
  });
  return hasSupport ? candidates : [];
}

function clearReport() {
  localResult = null;
  localActions.replaceChildren();
  localActions.hidden = true;
  result.textContent = "";
  delete result.dataset.state;
  delete result.dataset.herbId;
  details.textContent = "";
  views.replaceChildren();
  views.hidden = true;
}

function updatePhotoControls() {
  const count = selectedPhotos.length;
  addButton.disabled = busy || count >= maxPhotos;
  takePhoto.disabled = addButton.disabled || !cameraPanel.hidden;
  button.disabled = busy || !encoder || count === 0;
  if (cloudButton) cloudButton.disabled = busy || !consent.checked || count === 0;
  parts.disabled = busy;
  if (cloudForm) cloudForm.disabled = busy;
  parts.hidden = count === 0;
  resultsPanel.hidden = count === 0;
  photoCount.hidden = count === 0;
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
    resetBatch();
    updatePhotoControls();
    addButton.focus();
  });
  photoList.append(row);
}

function stopCamera() {
  cameraRequest += 1;
  const stream = cameraVideo.srcObject;
  if (stream) stream.getTracks().forEach(track => track.stop());
  cameraVideo.srcObject = null;
  cameraCapture.disabled = true;
  cameraPanel.hidden = true;
  updatePhotoControls();
}

addButton.addEventListener("click", () => {
  stopCamera();
  picker.click();
});

takePhoto.addEventListener("click", async () => {
  if (!navigator.mediaDevices?.getUserMedia) {
    camera.click();
    return;
  }
  photoError.textContent = "";
  const request = ++cameraRequest;
  cameraPanel.hidden = false;
  updatePhotoControls();
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: false, video: {facingMode: {ideal: "environment"}, width: {ideal: 1280}, height: {ideal: 720}},
    });
    if (request !== cameraRequest) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    cameraVideo.srcObject = stream;
    await cameraVideo.play();
    if (request === cameraRequest) cameraCapture.disabled = false;
  } catch {
    if (request !== cameraRequest) return;
    stopCamera();
    photoError.textContent = "摄像头暂不可用。请检查浏览器权限，或点「选择图片」从设备添加。";
  }
});

cameraCapture.addEventListener("click", () => {
  if (cameraCapture.disabled || !cameraVideo.videoWidth) return;
  cameraCapture.disabled = true;
  const request = cameraRequest;
  const canvas = document.createElement("canvas");
  canvas.width = cameraVideo.videoWidth;
  canvas.height = cameraVideo.videoHeight;
  canvas.getContext("2d").drawImage(cameraVideo, 0, 0);
  canvas.toBlob(blob => {
    if (request !== cameraRequest) return;
    stopCamera();
    if (blob) addPhotos([new File([blob], `摄像头-${Date.now()}.jpg`, {type: "image/jpeg"})]);
    else photoError.textContent = "拍摄失败，请重试。";
  }, "image/jpeg", 0.9);
});

cameraClose.addEventListener("click", stopCamera);
window.addEventListener("pagehide", stopCamera);

function addPhotos(files) {
  if (files.length === 0) return;

  const remaining = maxPhotos - selectedPhotos.length;
  if (files.length > remaining) {
    photoError.textContent = `最多添加 ${maxPhotos} 张照片，请选择不超过 ${remaining} 张。`;
    return;
  }
  resetBatch();
  files.forEach(appendPhoto);
  updatePhotoControls();
}
function addPickedPhotos(event) {
  const input = event.currentTarget;
  const files = Array.from(input.files);
  input.value = "";
  addPhotos(files);
}
picker.addEventListener("change", addPickedPhotos);
camera.addEventListener("change", addPickedPhotos);

parts.addEventListener("change", () => {
  resetBatch();
  updatePhotoControls();
});

consent?.addEventListener("change", updatePhotoControls);

button.addEventListener("click", async () => {
  if (button.disabled) return;
  stopCamera();
  const photos = selectedPhotos.slice();
  busy = true;
  updatePhotoControls();
  clearReport();
  clearCloudReport();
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
    const candidates = await predict(normalize(combined, "融合特征无效。"));
    const [candidate] = candidates;

    for (const [index, view] of encodedViews.entries()) {
      const [single] = photos.length === 1 ? candidates : await predict(view.features);
      const item = document.createElement("li");
      item.dataset.weight = weights[index];
      const viewLabel = `第 ${index + 1} 张（${partNames[photos[index].part.value]}），权重 ${(weights[index] * 100).toFixed(1)}%`;
      if (single && candidate) {
        item.dataset.herbId = single.herb_id;
        item.textContent = `${viewLabel}，单图首选 ${single.label}（${single.herb_id}），模型分数 ${single.score.toFixed(3)}`;
      } else {
        item.textContent = `${viewLabel}，单图未确认`;
      }
      views.append(item);
    }
    if (cloudForm && manifest.graph_version && manifest.class_map_version && candidates.every(item => item.class_id)) {
      localResult = {
        model_version: manifest.model_version,
        class_map_version: manifest.class_map_version,
        status: candidate ? "recognized" : "unknown",
        candidates: candidates.map(({class_id, herb_id, score}) => ({class_id, herb_id, score})),
        fusion_weights: weights,
      };
    }
    views.hidden = false;
    const elapsed = Math.round(performance.now() - start);
    details.textContent = `编码 ${encodedViews.length} 次，模型版本 ${manifest.model_version}，用时 ${elapsed} 毫秒。`;
    if (!candidate) {
      result.dataset.state = "unknown";
      if (manifest.rejection) {
        result.textContent = "无法确认属于当前识别范围。可以补拍同一株的整株、叶或花。";
        if (knowledgeSelection) result.textContent += "也可以按名称查找。";
      } else {
        result.textContent = "当前模型缺少拒识配置，请切换到已校准的模型版本。";
      }
      return;
    }
    result.dataset.state = "complete";
    result.dataset.herbId = candidate.herb_id;
    result.textContent = photos.length === 1 ? "本地识别候选" : "多图融合候选";
    for (const item of candidates) {
      const row = document.createElement("li");
      const name = document.createElement("strong");
      const score = document.createElement("span");
      name.textContent = item.label;
      score.className = "candidate-score";
      score.textContent = `模型分数 ${(item.score * 100).toFixed(1)}%`;
      row.dataset.herbId = item.herb_id;
      row.dataset.score = item.score;
      row.append(name, score);
      localActions.append(row);
      offerKnowledge(row, item.herb_id, "local_candidate");
    }
    localActions.hidden = false;
  } catch (error) {
    clearReport();
    result.dataset.state = "error";
    result.textContent = `无法运行识别：${error.message}`;
  } finally {
    busy = false;
    updatePhotoControls();
  }
});

function clearCloudReport() {
  if (!cloudForm) return;
  cloudStatus.textContent = "";
  comparison.textContent = "";
  delete comparison.dataset.state;
  cloudCandidates.replaceChildren();
  cloudCandidates.hidden = true;
}

function resetBatch() {
  photoError.textContent = "";
  upload = null;
  review = null;
  if (consent) consent.checked = false;
  clearReport();
  clearCloudReport();
}

async function sendApi(path, body, {method = "POST", key, auth = Boolean(key)} = {}) {
  let response;
  try {
    const headers = {};
    if (typeof body === "string") headers["Content-Type"] = "application/json";
    if (auth) headers.Authorization = `Bearer ${session.access_token}`;
    if (key) headers["Idempotency-Key"] = key;
    response = await fetch(`/api/v1/${path}`, {method, headers, body});
  } catch {
    throw new Error("连接中断，可以保留当前选图重试。");
  }
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw Object.assign(new Error(payload.message || "云端复核失败，请重试。"), {
      status: response.status,
      code: payload.code,
    });
  }
  return payload.data;
}

const hasExpired = expiresAt => Date.parse(expiresAt) <= Date.now();

async function ensureSession() {
  if (session && !hasExpired(session.expires_at)) return;
  session = await sendApi("sessions", "{}");
  upload = null;
  review = null;
  showKnowledgeSelection(null);
}

async function uploadPhotos() {
  await ensureSession();
  if (upload?.images && upload.images.some(image => hasExpired(image.expires_at))) upload = null;
  upload ??= {key: crypto.randomUUID()};
  if (!upload.images) {
    const form = new FormData();
    form.append("session_id", session.session_id);
    form.append("consent_cloud", "true");
    for (const {file, part} of selectedPhotos) {
      form.append("files", file);
      form.append("parts", part.value);
    }
    const {images} = await sendApi("images", form, {key: upload.key});
    upload.images = images;
  }
  return upload.images;
}

function showCloudReport(data, images) {
  const messages = {
    recognized: "复核完成。",
    unknown: "云端暂时无法确认库内候选。",
    need_more_views: `建议补拍 ${data.missing_views.map(part => partNames[part]).join("、")}，当前候选仅供参考。`,
  };
  cloudStatus.textContent = messages[data.status];
  const labels = {
    agreement: "端云首选一致",
    conflict: "端云首选不同，请核对照片或补拍其他部位",
    not_comparable: "暂时无法比较端云首选",
  };
  comparison.dataset.state = data.comparison;
  comparison.textContent = labels[data.comparison];
  if (data.local_input_status === "version_mismatch") {
    comparison.textContent += "，端侧版本与服务配置未对齐";
  }
  for (const candidate of data.candidates) {
    const item = document.createElement("li");
    item.textContent = candidate.herb_id ? `${candidate.name}（${candidate.herb_id}）` : candidate.name;
    for (const evidence of candidate.evidence) {
      const note = document.createElement("p");
      const index = images.findIndex(image => image.image_id === evidence.image_id);
      note.textContent = `第 ${index + 1} 张（${partNames[evidence.part]}）${evidence.observation}`;
      item.append(note);
    }
    if (data.status === "recognized" && candidate.herb_id) {
      offerKnowledge(item, candidate.herb_id, "cloud_candidate", data.recognition_id);
    }
    cloudCandidates.append(item);
  }
  cloudCandidates.hidden = data.candidates.length === 0;
}

cloudButton?.addEventListener("click", async () => {
  if (cloudButton.disabled || !consent.checked) return;
  busy = true;
  updatePhotoControls();
  clearCloudReport();
  cloudStatus.textContent = "正在提交照片并复核…";
  try {
    const images = await uploadPhotos();
    const body = JSON.stringify({
      session_id: session.session_id,
      image_ids: images.map(image => image.image_id),
      notes: cloudNotes.value,
      consent_cloud: true,
      local_result: localResult ?? null,
    });
    if (review?.body !== body) review = {body, key: crypto.randomUUID()};
    const data = await sendApi("recognitions", body, {key: review.key});
    review = null;
    showCloudReport(data, images);
  } catch (error) {
    if (error.status && error.code !== "REQUEST_IN_PROGRESS") {
      if (error.status === 401) session = null;
      if (error.status === 404 || !upload?.images) upload = null;
      review = null;
    }
    cloudStatus.textContent = error.message;
  } finally {
    busy = false;
    updatePhotoControls();
  }
});

function showKnowledgeSelection(herb) {
  knowledgeLinks.replaceChildren();
  knowledgeLinks.hidden = !herb;
  clearKnowledge.hidden = !herb;
  knowledgeSelection.textContent = herb
    ? `当前查询对象：${herb.name}`
    : "请从识别候选中选择，或按名称查找。";
  if (!herb) return;

  const id = encodeURIComponent(herb.herb_id);
  const card = `/herbs/${id}`;
  for (const [label, href] of [
    ["知识卡", card],
    ["知识图谱", `${card}#knowledge-graph`],
    ["配伍注意", `${card}#cautions`],
    ["鉴别资料", `${card}#authenticity_guide`],
    ["采集季节", `${card}#harvest_season`],
    ["既有方剂", `/formulas?herb_id=${id}`],
    ["关联规则", `/association-rules?herb_id=${id}`],
    ["古籍问答", `/chat?herb=${id}`],
  ]) {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.textContent = label;
    link.href = href;
    item.append(link);
    knowledgeLinks.append(item);
  }
}

function offerKnowledge(container, herbId, origin, recognitionId) {
  if (!knowledgeSelection) return;
  const slot = document.createElement("div");
  container.append(slot);
  void addKnowledgeAction(slot, herbId, origin, recognitionId);
}

async function addKnowledgeAction(slot, herbId, origin, recognitionId) {
  try {
    const response = await fetch(`/api/v1/herbs/${encodeURIComponent(herbId)}`);
    if (!response.ok || !slot.isConnected) return;
    const {data: herb} = await response.json();
    const select = document.createElement("button");
    select.type = "button";
    select.textContent = `选择${herb.name}查看知识`;
    select.addEventListener("click", () => changeKnowledge(herb, origin, recognitionId));
    slot.append(select);
  } catch {
    // Local inference stays usable while the knowledge service is offline.
  }
}

async function changeKnowledge(herb, origin, recognitionId) {
  if (busy) return;
  busy = true;
  updatePhotoControls();
  knowledgeFeedback.textContent = "";
  try {
    await ensureSession();
    const state = await sendApi(`sessions/${encodeURIComponent(session.session_id)}/context`, JSON.stringify({
      herb_id: herb?.herb_id ?? null,
      origin,
      recognition_id: recognitionId,
      expected_revision: session.context_revision,
    }), {method: "PATCH", auth: true});
    session = {...session, ...state};
    showKnowledgeSelection(herb);
    document.querySelector("#knowledge").scrollIntoView({block: "nearest"});
  } catch (error) {
    if (error.status === 401) session = null;
    knowledgeFeedback.textContent = error.message;
  } finally {
    busy = false;
    updatePhotoControls();
  }
}

clearKnowledge?.addEventListener("click", () => changeKnowledge(null, "clear"));

loadPilot().catch(error => {
  status.dataset.state = "error";
  status.textContent = `模型加载失败：${error.message}。请刷新重试。`;
});
