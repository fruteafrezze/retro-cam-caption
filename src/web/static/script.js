const MAX_SLOTS = 3;
const BONUS_PHOTO_URL = "/static/asset/Retro-Cam_Logo.jpeg";

let selectedShotCount = 3;
let currentSessionId = null;
let capturedPhotos = [];
let selectedIds = new Set();
let isCapturing = false;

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

function drawImageCover(img, x, y, w, h) {
  const imgRatio = img.width / img.height;
  const slotRatio = w / h;
  let sx = 0, sy = 0, sw = img.width, sh = img.height;

  if (imgRatio > slotRatio) {
    sw = img.height * slotRatio;
    sx = (img.width - sw) / 2;
  } else {
    sh = img.width / slotRatio;
    sy = (img.height - sh) / 2;
  }
  ctx.drawImage(img, sx, sy, sw, sh, x, y, w, h);
}

function drawPlaceholderSlot(x, y, w, h, text) {
  ctx.fillStyle = "#efe6d5";
  ctx.fillRect(x, y, w, h);
  ctx.strokeStyle = "#c8b99f";
  ctx.lineWidth = 2;
  ctx.strokeRect(x + 1, y + 1, w - 2, h - 2);

  ctx.fillStyle = "#5c5246";
  ctx.font = "600 18px sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(text, x + w / 2, y + h / 2);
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

function drawMonoImageCover(img, x, y, w, h, radius = 14) {
  ctx.save();
  drawRoundedRect(x, y, w, h, radius);
  ctx.clip();

  // Terapkan nuansa monokrom ala photo strip struk
  ctx.filter = "grayscale(100%) contrast(1.08)";

  const imgRatio = img.width / img.height;
  const slotRatio = w / h;
  let sx = 0, sy = 0, sw = img.width, sh = img.height;

  if (imgRatio > slotRatio) {
    sw = img.height * slotRatio;
    sx = (img.width - sw) / 2;
  } else {
    sh = img.width / slotRatio;
    sy = (img.height - sh) / 2;
  }

  ctx.drawImage(img, sx, sy, sw, sh, x, y, w, h);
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

function drawBarcode(centerX, topY, totalWidth, height) {
  const widths = [3, 1, 2, 4, 1, 2, 1, 3, 2, 1, 4, 1, 2, 3, 1, 2, 1, 3, 2, 1, 2, 4, 1, 2];
  const gap = 3;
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
  // Latar belakang kertas struk putih hangat
  ctx.fillStyle = "#fbfaf7";
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  const chosen = capturedPhotos
    .filter((p) => selectedIds.has(p.photo_id))
    .slice(0, MAX_SLOTS);

  let bonusImg = null;
  if (chosen.length === 2) {
    try {
      bonusImg = await loadImage(BONUS_PHOTO_URL);
    } catch (err) {
      console.warn("Gagal memuat foto bonus:", err);
      bonusImg = null;
    }
  }

  // 1. Tiga slot foto di bagian atas
  const marginX = 36;
  const startY = 34;
  const slotW = canvas.width - marginX * 2;
  const slotH = 290;
  const slotGap = 18;

  const slotItems = [];

  for (let slot = 0; slot < MAX_SLOTS; slot++) {
    const y = startY + slot * (slotH + slotGap);
    const photo = chosen[slot];

    if (photo) {
      try {
        const img = await loadImage(photo.url);
        drawMonoImageCover(img, marginX, y, slotW, slotH, 14);
      } catch (_) {
        drawReceiptPlaceholderSlot(marginX, y, slotW, slotH, `SHOT #${photo.index}`);
      }
      slotItems.push({
        no: `${slot + 1}.`,
        caption: (photo.expression || "CAPTURED").toUpperCase(),
        qty: "1",
        price: "FREE",
      });
    } else if (chosen.length === 2 && slot === 2 && bonusImg) {
      drawMonoImageCover(bonusImg, marginX, y, slotW, slotH, 14);
      slotItems.push({
        no: "3.",
        caption: "RETRO CAM BONUS",
        qty: "1",
        price: "GIFT",
      });
    } else if (chosen.length === 2 && slot === 2) {
      drawReceiptPlaceholderSlot(marginX, y, slotW, slotH, "BONUS PHOTO");
      slotItems.push({
        no: "3.",
        caption: "BONUS PHOTO",
        qty: "1",
        price: "GIFT",
      });
    } else {
      drawReceiptPlaceholderSlot(marginX, y, slotW, slotH, `SLOT ${slot + 1} EMPTY`);
      slotItems.push({
        no: `${slot + 1}.`,
        caption: "EMPTY SLOT",
        qty: "0",
        price: "-",
      });
    }
  }

  // 2. Header Struk
  let cursorY = startY + MAX_SLOTS * (slotH + slotGap) + 34;
  ctx.fillStyle = "#18181b";
  ctx.textAlign = "center";
  ctx.font = "800 44px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.fillText("RECEIPT", canvas.width / 2, cursorY);

  cursorY += 28;
  ctx.font = "500 17px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.fillStyle = "#3f3f46";
  ctx.fillText("great memories captured here", canvas.width / 2, cursorY);

  // 3. Tabel Item Struk
  cursorY += 32;
  const colNoX = marginX;
  const colItemX = marginX + 54;
  const colQtyX = canvas.width - marginX - 135;
  const colPriceX = canvas.width - marginX;

  ctx.font = "700 15px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.fillStyle = "#18181b";
  ctx.textAlign = "left";
  ctx.fillText("No.", colNoX, cursorY);
  ctx.fillText("Item / Caption", colItemX, cursorY);
  ctx.textAlign = "center";
  ctx.fillText("Qty.", colQtyX, cursorY);
  ctx.textAlign = "right";
  ctx.fillText("Price", colPriceX, cursorY);

  cursorY += 12;
  ctx.strokeStyle = "#18181b";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(marginX, cursorY);
  ctx.lineTo(canvas.width - marginX, cursorY);
  ctx.stroke();

  ctx.font = "600 15px ui-monospace, SFMono-Regular, Menlo, monospace";
  for (const item of slotItems) {
    cursorY += 30;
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

  // 4. Penutup, Barcode & Handle
  cursorY += 34;
  ctx.textAlign = "center";
  ctx.font = "700 17px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.fillStyle = "#18181b";
  ctx.fillText("******** Have A Nice Day:) ********", canvas.width / 2, cursorY);

  cursorY += 20;
  drawBarcode(canvas.width / 2, cursorY, 260, 56);

  cursorY += 80;
  ctx.font = "600 15px ui-monospace, SFMono-Regular, Menlo, monospace";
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