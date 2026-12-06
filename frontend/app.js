"use strict";

const STORAGE_KEY = "blc-history";
const STATE_RESET_MS = 1400;
const ERROR_TEXT = "Sorry, something went wrong on my end. Please try again.";

const messagesEl = document.getElementById("messages");
const emptyEl = document.getElementById("empty");
const formEl = document.getElementById("form");
const inputEl = document.getElementById("input");
const sendEl = document.getElementById("send");
const inputLaurel = document.getElementById("laurel-input");
const photoButton = document.getElementById("photo-button");
const photoInput = document.getElementById("photo-input");
const trayEl = document.getElementById("photo-tray");

const PHOTO_URL = "/api/pull-sheet";
const MAX_PHOTOS = 6;
const MAX_SIDE = 2000;
const JPEG_QUALITY = 0.85;
const READING_TEXT = "Reading the BEO...";
const TOO_MANY_NOTE = "Only the first 6 photos are kept.";
let photos = [];
let trayNote = "";

let history = loadHistory();
let busy = false;
let resetTimer = null;

function loadHistory() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(saved) ? saved : [];
  } catch (e) {
    return [];
  }
}

function saveHistory() {
  try { sessionStorage.setItem(STORAGE_KEY, JSON.stringify(history)); } catch (e) { /* ignore */ }
}

function laurelSvg() {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("class", "laurel active");
  svg.setAttribute("data-state", "idle");
  svg.setAttribute("viewBox", "0 0 64 64");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  fillLaurel(svg);
  return svg;
}

// Each Laurel gets its own copy of the drawing. A <use> reference would hide the
// parts from the state CSS, so they would never animate.
function fillLaurel(svg) {
  const symbol = document.getElementById("laurel");
  Array.from(symbol.children).forEach((part) => svg.appendChild(part.cloneNode(true)));
}

// Only the Laurel by the input and the one on the newest bot message move.
function retireOldLaurels(except) {
  messagesEl.querySelectorAll(".row .laurel.active").forEach((s) => {
    if (s !== except) s.classList.remove("active");
  });
}

function addRow(kind, text) {
  emptyEl.hidden = true;
  const row = document.createElement("div");
  row.className = "row " + kind;
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  let laurel = null;
  if (kind !== "user") {
    laurel = laurelSvg();
    retireOldLaurels(laurel);
    row.appendChild(laurel);
  }
  row.appendChild(bubble);
  messagesEl.appendChild(row);
  scrollDown();
  return { row, bubble, laurel };
}

function scrollDown() {
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function setState(svgs, state, thenIdle) {
  clearTimeout(resetTimer);
  svgs.filter(Boolean).forEach((s) => s.setAttribute("data-state", state));
  if (thenIdle) {
    resetTimer = setTimeout(() => svgs.filter(Boolean).forEach((s) => s.setAttribute("data-state", "idle")), STATE_RESET_MS);
  }
}

function setBusy(value) {
  busy = value;
  inputEl.disabled = value;
  sendEl.disabled = value;
  photoButton.disabled = value;
}

function showDots(bubble) {
  const dots = document.createElement("span");
  dots.className = "dots";
  dots.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 3; i++) dots.appendChild(document.createElement("i"));
  bubble.appendChild(dots);
}

async function ask(question) {
  if (busy) return;
  question = question.trim();
  if (!question) return;
  setBusy(true);
  addRow("user", question);
  inputEl.value = "";
  autoGrow();

  const bot = addRow("bot thinking", "");
  showDots(bot.bubble);
  const faces = [bot.laurel, inputLaurel];
  setState(faces, "thinking");

  let text = "";
  let finished = false;
  const onLine = (msg) => {
    if (msg.type === "token") {
      if (!text) {
        bot.row.classList.remove("thinking");
        bot.bubble.textContent = "";
        setState(faces, "talking");
      }
      text += msg.text;
      bot.bubble.textContent = text;
      scrollDown();
    } else if (msg.type === "done") {
      finished = true;
      bot.row.classList.remove("thinking");
      bot.bubble.textContent = msg.reply;
      history = msg.history;
      saveHistory();
      setState(faces, "happy", true);
    } else if (msg.type === "error") {
      fail(bot, faces, msg.message);
      finished = true;
    }
  };

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, history }),
    });
    if (!res.ok || !res.body) throw new Error("bad response");
    await readLines(res.body, onLine);
    if (!finished) throw new Error("stream ended early");
  } catch (e) {
    if (!bot.row.classList.contains("error")) fail(bot, faces, ERROR_TEXT);
  } finally {
    setBusy(false);
    inputEl.focus();
    scrollDown();
  }
}

function fail(bot, faces, message) {
  bot.row.classList.remove("thinking");
  bot.row.classList.add("error");
  bot.bubble.textContent = message || ERROR_TEXT;
  setState(faces, "oops", true);
}

async function readLines(body, onLine) {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx;
    while ((idx = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, idx).trim();
      buffer = buffer.slice(idx + 1);
      if (line) onLine(JSON.parse(line));
    }
  }
  buffer += decoder.decode();
  if (buffer.trim()) onLine(JSON.parse(buffer));
}

// ---- BEO photos (spec 055) ----

function addPhotos(files) {
  trayNote = "";
  files.forEach((file) => {
    if (photos.length >= MAX_PHOTOS) {
      trayNote = TOO_MANY_NOTE;
      return;
    }
    photos.push({ file, url: URL.createObjectURL(file) });
  });
  renderTray();
}

function removePhoto(item) {
  photos = photos.filter((p) => p !== item);
  URL.revokeObjectURL(item.url);
  trayNote = "";
  renderTray();
}

// The URLs stay alive: the sent message still shows these thumbnails.
function clearPhotos() {
  photos = [];
  trayNote = "";
  renderTray();
}

function renderTray() {
  trayEl.textContent = "";
  trayEl.hidden = !photos.length;
  photos.forEach((item) => {
    const box = document.createElement("div");
    box.className = "thumb";
    const img = document.createElement("img");
    img.src = item.url;
    img.alt = item.file.name;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "\u00d7";
    remove.setAttribute("aria-label", "Remove " + item.file.name);
    remove.addEventListener("click", () => { if (!busy) removePhoto(item); });
    box.append(img, remove);
    trayEl.appendChild(box);
  });
  if (trayNote && photos.length) {
    const note = document.createElement("p");
    note.className = "note";
    note.textContent = trayNote;
    trayEl.appendChild(note);
  }
}

function loadImage(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => { URL.revokeObjectURL(url); resolve(img); };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("cannot open")); };
    img.src = url;
  });
}

// Redraw one photo as a JPEG, at most MAX_SIDE px on its long side.
async function shrinkToJpeg(file) {
  const img = await loadImage(file);
  const scale = Math.min(1, MAX_SIDE / Math.max(img.naturalWidth, img.naturalHeight));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(img.naturalWidth * scale));
  canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
  canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", JPEG_QUALITY));
  if (!blob) throw new Error("cannot encode");
  return blob;
}

function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] || "");
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

function jpegName(name) {
  return name.replace(/\.[^.]*$/, "") + ".jpg";
}

async function encodePhotos(items) {
  const out = [];
  for (const item of items) {
    let blob;
    try {
      blob = await shrinkToJpeg(item.file);
    } catch (e) {
      const err = new Error("open");
      err.photoName = item.file.name;
      throw err;
    }
    out.push({ name: jpegName(item.file.name), media_type: "image/jpeg", data: await blobToBase64(blob) });
  }
  return out;
}

function addThumbsRow(items) {
  const user = addRow("user", "");
  const wrap = document.createElement("div");
  wrap.className = "thumbs";
  items.forEach((item) => {
    const img = document.createElement("img");
    img.src = item.url;
    img.alt = item.file.name;
    wrap.appendChild(img);
  });
  user.bubble.appendChild(wrap);
  scrollDown();
  return user;
}

function showSheet(bot, reply) {
  bot.row.classList.remove("thinking");
  bot.bubble.textContent = "";
  bot.bubble.classList.add("wide");
  if (reply.needs_checking) {
    const warn = document.createElement("p");
    warn.className = "sheet-warning";
    warn.textContent = "Please check this against the BEO before using it.";
    bot.bubble.appendChild(warn);
  }
  const pre = document.createElement("pre");
  pre.className = "sheet-text";
  pre.textContent = reply.text;
  const copy = document.createElement("button");
  copy.type = "button";
  copy.className = "copy-button";
  copy.textContent = "Copy";
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(reply.text);
      copy.textContent = "Copied";
    } catch (e) {
      copy.textContent = "Copy failed";
    }
    setTimeout(() => { copy.textContent = "Copy"; }, STATE_RESET_MS);
  });
  bot.bubble.append(pre, copy);
}

async function sendPhotos() {
  if (busy || !photos.length) return;
  setBusy(true);
  const items = photos.slice();
  addThumbsRow(items.map((p) => ({ file: p.file, url: p.url })));
  const bot = addRow("bot thinking", READING_TEXT);
  showDots(bot.bubble);
  const faces = [bot.laurel, inputLaurel];
  setState(faces, "thinking");
  try {
    let body;
    try {
      body = JSON.stringify({ photos: await encodePhotos(items) });
    } catch (e) {
      const which = e.photoName ? "I couldn't open " + e.photoName + ". " : "I couldn't open a photo. ";
      fail(bot, faces, which + "Please try a JPEG.");
      return;
    }
    const res = await fetch(PHOTO_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body,
    });
    let reply = null;
    try { reply = await res.json(); } catch (e) { /* not JSON */ }
    if (!res.ok || !reply) {
      fail(bot, faces, reply && reply.error ? reply.error : ERROR_TEXT);
      return;
    }
    showSheet(bot, reply);
    setState(faces, "happy", true);
    clearPhotos();
  } catch (e) {
    fail(bot, faces, ERROR_TEXT);
  } finally {
    setBusy(false);
    scrollDown();
  }
}

function autoGrow() {
  inputEl.style.height = "auto";
  inputEl.style.height = Math.min(inputEl.scrollHeight, 140) + "px";
}

function renderSaved() {
  history.forEach((item) => {
    if (item.role === "user") addRow("user", item.content);
    else if (item.role === "assistant") addRow("bot", item.content);
  });
}

function newChat() {
  if (busy) return;
  history = [];
  saveHistory();
  messagesEl.querySelectorAll(".row").forEach((r) => r.remove());
  emptyEl.hidden = false;
  setState([inputLaurel], "idle");
}

function submit() {
  if (photos.length) sendPhotos();
  else ask(inputEl.value);
}

formEl.addEventListener("submit", (e) => {
  e.preventDefault();
  submit();
});
inputEl.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    submit();
  }
});
inputEl.addEventListener("input", autoGrow);
document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => ask(chip.textContent));
});
document.getElementById("new-chat").addEventListener("click", newChat);

photoButton.addEventListener("click", () => { if (!busy) photoInput.click(); });
photoInput.addEventListener("change", () => {
  addPhotos(Array.from(photoInput.files || []));
  photoInput.value = "";
});

document.querySelectorAll("svg.laurel").forEach(fillLaurel);
renderSaved();
