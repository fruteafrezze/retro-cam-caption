const MAX_SLOTS = 3;
const BONUS_PHOTO_URL = "/static/asset/Retro-Cam_Logo.jpeg";

// ---- Dimensi kolase (satu sumber kebenaran) ----
const SLOT_W = 640;          // lebar tiap foto
const SLOT_H = 480;          // tinggi tiap foto (rasio 4:3)
const SLOT_GAP = 16;         // jarak antar foto
const MARGIN_X = 36;         // margin kiri & kanan
const COLLAGE_W = MARGIN_X * 2 + SLOT_W;   // = 712, foto pas di dalam kanvas
const COLLAGE_H = 2030;      // header 314 + 3 foto + footer, plus margin bawah

let selectedShotCount = 3;
let currentSessionId = null;
let capturedPhotos = [];
let selectedIds = new Set();
let isCapturing = false;
let renderToken = 0;

const shotBtns = document.querySelectorAll(".shot-btn[data-shots]");
const startBtn = document.getElementById("startBtn");
const captureSection = document.getElementById("captureSection");
const resultSection = document.getElementById("resultSection");
const countdownDisplay = document.getElementById("countdownDisplay");
const captureStatus = document.getElementById("captureStatus");
const sessionBadge = document.getElementById("sessionBadge");
const galleryEl = document.getElementById("gallery");
const selectionHint = document.getElementById("selectionHint");
const downloadZipBtn = document.getElementById("downloadZipBtn");
const downloadCollageBtn = document.getElementById("downloadCollageBtn");
const resetBtn = document.getElementById("resetBtn");
const canvas = document.getElementById("collageCanvas");
const ctx = canvas.getContext("2d");

// Ukuran kanvas diatur dari JS agar tidak bisa tidak sinkron dengan atribut di HTML.
canvas.width = COLLAGE_W;
canvas.height = COLLAGE_H;

shotBtns.forEach((btn) => {
  btn.addEventListener("click", () => {
    if (isCapturing) return;
    shotBtns.forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    selectedShotCount = Number(btn.dataset.shots);
  });
});

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = src;
  });
}

function pickInitialSelection(photos) {
  const sorted = [...photos].sort((a, b) => {
    const scoreA = a.expression === "happy" ? 0 : a.expression === "neutral" ? 1 : 2;
    const scoreB = b.expression === "happy" ? 0 : b.expression === "neutral" ? 1 : 2;
    if (scoreA !== scoreB) return scoreA - scoreB;
    return a.index - b.index;
  });
  return new Set(sorted.slice(0, MAX_SLOTS).map((p) => p.photo_id));
}

async function startSessionFlow() {
  if (isCapturing) return;
  isCapturing = true;
  startBtn.disabled = true;
  capturedPhotos = [];
  selectedIds = new Set();

  try {
    const res = await fetch("/api/session/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ shot_count: selectedShotCount }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Gagal membuat sesi");

    currentSessionId = data.session_id;
    sessionBadge.textContent = `Sesi #${currentSessionId} (${selectedShotCount} foto)`;
    downloadZipBtn.href = `/api/session/${currentSessionId}/download`;

    resultSection.classList.add("hidden");
    captureSection.classList.remove("hidden");

    for (let i = 1; i <= selectedShotCount; i++) {
      captureStatus.textContent = `Foto ${i} dari ${selectedShotCount} — bersiap...`;
      for (let c = 3; c >= 1; c--) {
        countdownDisplay.textContent = String(c);
        await sleep(1000);
      }

      countdownDisplay.textContent = "SNAP!";
      captureStatus.textContent = `Mengambil foto ${i}...`;

      const capRes = await fetch(`/api/session/${currentSessionId}/capture`, {
        method: "POST",
      });
      const capData = await capRes.json();
      if (!capRes.ok) throw new Error(capData.error || "Gagal mengambil foto");

      capturedPhotos.push(capData.photo);
      await sleep(450);
    }

    selectedIds = pickInitialSelection(capturedPhotos);
    captureSection.classList.add("hidden");
    resultSection.classList.remove("hidden");
    renderGallery();
    await renderCollage();
  } catch (err) {
    alert(`Terjadi kesalahan: ${err.message}`);
    captureSection.classList.add("hidden");
  } finally {
    isCapturing = false;
    startBtn.disabled = false;
  }
}

function renderGallery() {
  galleryEl.innerHTML = "";
  const chosenList = capturedPhotos.filter((p) => selectedIds.has(p.photo_id));
  selectionHint.textContent = `${chosenList.length} / ${MAX_SLOTS} foto dipilih untuk kolase`;

  capturedPhotos.forEach((photo, idx) => {
    const isSelected = selectedIds.has(photo.photo_id);
    const card = document.createElement("div");
    card.className = `photo-card ${isSelected ? "selected" : ""}`;

    const recLabel = idx === 0 && photo.expression === "happy" ? " • Rec" : "";
    card.innerHTML = `
      <img src="${photo.url}" alt="Shot ${photo.index}" />
      <div class="photo-meta">
        <span>#${photo.index}</span>
        <span class="tag">${photo.expression}${recLabel}</span>
      </div>
    `;

    card.addEventListener("click", async () => {
      if (selectedIds.has(photo.photo_id)) {
        selectedIds.delete(photo.photo_id);
      } else {
        if (selectedIds.size >= MAX_SLOTS) {
          alert("Maksimal 3 foto yang bisa dipilih untuk kolase.");
          return;
        }
        selectedIds.add(photo.photo_id);
      }
      renderGallery();
      await renderCollage();
    });

    galleryEl.appendChild(card);
  });
}

function drawRoundedRect(x, y, w, h, r) {
  const radius = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + radius, y);
  ctx.arcTo(x + w, y, x + w, y + h, radius);
  ctx.arcTo(x + w, y + h, x, y + h, radius);
  ctx.arcTo(x, y + h, x, y, radius);
  ctx.arcTo(x, y, x + w, y, radius);
  ctx.closePath();
}

// Menggambar gambar penuh 640x480 (rasio 4:3) tanpa cropping berlebih
function drawFrame4x3(img, x, y, w = 640, h = 480, radius = 14) {
  ctx.save();
  drawRoundedRect(x, y, w, h, radius);
  ctx.clip();

  if (collageColorMode === "bw") {
    ctx.filter = "grayscale(100%) contrast(1.08)";
  }

  const imgRatio = img.width / img.height;
  const targetRatio = w / h;

  if (Math.abs(imgRatio - targetRatio) < 0.02) {
    ctx.drawImage(img, x, y, w, h);
  } else {
    let sx = 0, sy = 0, sw = img.width, sh = img.height;
    if (imgRatio > targetRatio) {
      sw = img.height * targetRatio;
      sx = (img.width - sw) / 2;
    } else {
      sh = img.width / targetRatio;
      sy = (img.height - sh) / 2;
    }
    ctx.drawImage(img, sx, sy, sw, sh, x, y, w, h);
  }

  ctx.restore();
}

function drawReceiptPlaceholderSlot(x, y, w, h, label, radius = 14) {
  ctx.save();
  drawRoundedRect(x, y, w, h, radius);
  ctx.fillStyle = "#ece9e2";
  ctx.fill();
  ctx.lineWidth = 2;
  ctx.strokeStyle = "#b8b2a6";
  ctx.stroke();

  ctx.fillStyle = "#44403c";
  ctx.font = "700 18px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.textAlign = "center";
  ctx.fillText(label, x + w / 2, y + h / 2 + 6);
  ctx.restore();
}

function drawBarcode(centerX, topY, height, scale = 2.5) {
  const widths = [3, 1, 2, 4, 1, 2, 1, 3, 2, 1, 4, 1, 2, 3, 1, 2, 1, 3, 2, 1, 2, 4, 1, 2]
    .map((w) => w * scale);
  const gap = 3 * scale;
  const patternWidth = widths.reduce((sum, w) => sum + w + gap, 0) - gap;
  let cursorX = centerX - patternWidth / 2;

  ctx.save();
  ctx.fillStyle = "#18181b";
  widths.forEach((barW) => {
    ctx.fillRect(cursorX, topY, barW, height);
    cursorX += barW + gap;
  });
  ctx.restore();
}

async function renderCollage() {
  // Token mencegah render lama menimpa render baru saat user klik cepat.
  const token = ++renderToken;

  const chosen = capturedPhotos
    .filter((p) => selectedIds.has(p.photo_id))
    .slice(0, MAX_SLOTS);

  // Muat SEMUA gambar dulu (paralel), baru menggambar secara sinkron.
  const [photoImgs, bonusImg] = await Promise.all([
    Promise.all(chosen.map((p) => loadImage(p.url).catch(() => null))),
    chosen.length === 2
      ? loadImage(BONUS_PHOTO_URL).catch((err) => {
          console.warn("Gagal memuat foto bonus:", err);
          return null;
        })
      : Promise.resolve(null),
  ]);
  if (token !== renderToken) return; // ada render yang lebih baru

  ctx.fillStyle = "#fbfaf7";
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  const slotItems = [];
  for (let slot = 0; slot < MAX_SLOTS; slot++) {
    const photo = chosen[slot];
    if (photo) {
      slotItems.push({
        no: `${slot + 1}.`,
        caption: (photo.expression || "CAPTURED").toUpperCase(),
        qty: "1",
        price: "FREE",
      });
    } else if (chosen.length === 2 && slot === 2) {
      slotItems.push({ no: "3.", caption: "RETRO CAM BONUS", qty: "1", price: "GIFT" });
    } else {
      slotItems.push({ no: `${slot + 1}.`, caption: "EMPTY SLOT", qty: "0", price: "-" });
    }
  }

  const marginX = MARGIN_X;
  let cursorY = 68;

  // 1. RECEIPT & tabel item di atas
  ctx.fillStyle = "#18181b";
  ctx.textAlign = "center";
  ctx.font = "800 60px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.fillText("RECEIPT", canvas.width / 2, cursorY);

  cursorY += 32;
  ctx.font = "500 22px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.fillStyle = "#3f3f46";
  ctx.fillText("great memories captured here", canvas.width / 2, cursorY);

  cursorY += 44;
  const colNoX = marginX;
  const colItemX = marginX + 60;
  const colQtyX = canvas.width - marginX - 170;
  const colPriceX = canvas.width - marginX;

  ctx.font = "700 22px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.fillStyle = "#18181b";
  ctx.textAlign = "left";
  ctx.fillText("No.", colNoX, cursorY);
  ctx.fillText("Item / Caption", colItemX, cursorY);
  ctx.textAlign = "center";
  ctx.fillText("Qty.", colQtyX, cursorY);
  ctx.textAlign = "right";
  ctx.fillText("Price", colPriceX, cursorY);

  cursorY += 14;
  ctx.strokeStyle = "#18181b";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(marginX, cursorY);
  ctx.lineTo(canvas.width - marginX, cursorY);
  ctx.stroke();

  ctx.font = "600 22px ui-monospace, SFMono-Regular, Menlo, monospace";
  for (const item of slotItems) {
    cursorY += 36;
    ctx.textAlign = "left";
    ctx.fillStyle = "#18181b";
    ctx.fillText(item.no, colNoX, cursorY);
    ctx.fillText(item.caption, colItemX, cursorY);

    ctx.textAlign = "center";
    ctx.fillText(item.qty, colQtyX, cursorY);

    ctx.textAlign = "right";
    ctx.fillText(item.price, colPriceX, cursorY);
  }

  cursorY += 18;
  ctx.beginPath();
  ctx.moveTo(marginX, cursorY);
  ctx.lineTo(canvas.width - marginX, cursorY);
  ctx.stroke();

  // 2. Tiga frame 4:3 (640x480) di bagian tengah
  cursorY += 30;

  for (let slot = 0; slot < MAX_SLOTS; slot++) {
    const y = cursorY + slot * (SLOT_H + SLOT_GAP);
    const photo = chosen[slot];

    if (photo && photoImgs[slot]) {
      drawFrame4x3(photoImgs[slot], marginX, y, SLOT_W, SLOT_H, 14);
    } else if (photo) {
      drawReceiptPlaceholderSlot(marginX, y, SLOT_W, SLOT_H, `SHOT #${photo.index}`);
    } else if (chosen.length === 2 && slot === 2 && bonusImg) {
      drawFrame4x3(bonusImg, marginX, y, SLOT_W, SLOT_H, 14);
    } else if (chosen.length === 2 && slot === 2) {
      drawReceiptPlaceholderSlot(marginX, y, SLOT_W, SLOT_H, "BONUS PHOTO");
    } else {
      drawReceiptPlaceholderSlot(marginX, y, SLOT_W, SLOT_H, `SLOT ${slot + 1} EMPTY`);
    }
  }

  // 3. Penutup, barcode & handle di bagian bawah
  cursorY += MAX_SLOTS * (SLOT_H + SLOT_GAP) + 46;
  ctx.textAlign = "center";
  ctx.font = "700 26px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.fillStyle = "#18181b";
  ctx.fillText("******** Have A Nice Day:) ********", canvas.width / 2, cursorY);

  cursorY += 28;
  drawBarcode(canvas.width / 2, cursorY, 72, 2.5);

  cursorY += 72 + 36;
  ctx.font = "600 24px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.fillStyle = "#27272a";
  ctx.fillText("@retro_cam_caption", canvas.width / 2, cursorY);
}

downloadCollageBtn.addEventListener("click", () => {
  const link = document.createElement("a");
  link.download = `collage_${currentSessionId || "session"}.png`;
  link.href = canvas.toDataURL("image/png");
  link.click();
});

resetBtn.addEventListener("click", () => {
  if (isCapturing) return;
  resultSection.classList.add("hidden");
  sessionBadge.textContent = "Siap mulai";
});

startBtn.addEventListener("click", startSessionFlow);

let collageColorMode = "color"; // "color" | "bw"
const modeBtns = document.querySelectorAll(".mode-btn[data-mode]");

modeBtns.forEach((btn) => {
  btn.addEventListener("click", async () => {
    if (isCapturing) return;
    collageColorMode = btn.dataset.mode === "bw" ? "bw" : "color";
    modeBtns.forEach((b) => {
      b.classList.toggle("active", b.dataset.mode === collageColorMode);
    });
    if (!resultSection.classList.contains("hidden")) {
      await renderCollage();
    }
  });
});