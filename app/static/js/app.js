/**
 * app.js – Client-side logic for the AI UML Diagram Generator.
 *
 * Handles:
 *   • Sending requirements text to the backend.
 *   • Displaying extracted components in the side panel.
 *   • Populating the PlantUML editor and diagram preview.
 *   • Copy-to-clipboard and download actions.
 *   • Re-rendering after manual edits.
 */

"use strict";

// ── DOM references ──────────────────────────────────────────────────────────

const $requirements   = document.getElementById("requirements");
const $btnGenerate    = document.getElementById("btn-generate");
const $btnText        = document.getElementById("btn-text");
const $spinner        = document.getElementById("spinner");
const $editor         = document.getElementById("uml-editor");
const $diagramImg     = document.getElementById("diagram-img");
const $placeholder    = document.getElementById("preview-placeholder");
const $highlightedSec = document.getElementById("highlighted-section");
const $highlightedTxt = document.getElementById("highlighted-text");
const $compPanel      = document.getElementById("components-panel");
const $classesList    = document.getElementById("classes-list");
const $relsList       = document.getElementById("relationships-list");
const $btnCopy        = document.getElementById("btn-copy");
const $btnDownload    = document.getElementById("btn-download");
const $btnReRender    = document.getElementById("btn-re-render");
const $toast          = document.getElementById("toast");
const $toastMsg       = document.getElementById("toast-msg");

// ── Helpers ─────────────────────────────────────────────────────────────────

function showToast(message) {
  $toastMsg.textContent = message;
  $toast.classList.remove("hidden");
  setTimeout(() => $toast.classList.add("hidden"), 5000);
}

function setLoading(loading) {
  $btnGenerate.disabled = loading;
  $spinner.classList.toggle("hidden", !loading);
  $btnText.textContent = loading ? "Analysing…" : "Generate UML";
}

/** Build a tiny confidence bar (coloured green/yellow/red). */
function confBar(confidence) {
  const pct  = Math.round(confidence * 100);
  const colour =
    confidence >= 0.8 ? "bg-emerald-500" :
    confidence >= 0.6 ? "bg-amber-400"   : "bg-red-400";
  return `
    <div class="flex items-center gap-2 mt-0.5">
      <div class="w-20 bg-slate-700 rounded-full overflow-hidden">
        <div class="conf-bar ${colour}" style="width: ${pct}%"></div>
      </div>
      <span class="text-[10px] text-slate-500">${pct}%</span>
    </div>`;
}

// ── Render extracted components in the side panel ───────────────────────────

function renderComponents(classes, relationships) {
  // Classes
  let html = "";
  for (const cls of classes) {
    const attrs = cls.attributes.length
      ? cls.attributes.map(a =>
          `<li class="flex justify-between items-center">
             <span class="text-slate-400">+ ${a.name}</span>
             ${confBar(a.confidence)}
           </li>`
        ).join("")
      : '<li class="text-slate-600 italic text-xs">no attributes detected</li>';

    html += `
      <div class="mb-3 rounded-lg bg-slate-800 border border-slate-700 p-3">
        <div class="flex justify-between items-start">
          <span class="font-mono text-sm font-semibold text-amber-300">${cls.name}</span>
          ${confBar(cls.confidence)}
        </div>
        <ul class="mt-2 space-y-1 text-xs">${attrs}</ul>
      </div>`;
  }
  $classesList.innerHTML = html;

  // Relationships
  let relsHtml = "";
  for (const rel of relationships) {
    const badge =
      rel.relation_type === "inheritance"
        ? '<span class="px-1.5 py-0.5 rounded text-[10px] font-bold bg-purple-700 text-purple-200">inherits</span>'
        : '<span class="px-1.5 py-0.5 rounded text-[10px] font-bold bg-sky-700 text-sky-200">assoc</span>';
    relsHtml += `
      <div class="flex items-center gap-2 text-xs mb-2">
        ${badge}
        <span class="font-mono text-slate-300">${rel.source}</span>
        <span class="text-slate-600">→</span>
        <span class="font-mono text-slate-300">${rel.target}</span>
        ${rel.label ? `<span class="text-slate-500 italic">(${rel.label})</span>` : ""}
        ${confBar(rel.confidence)}
      </div>`;
  }
  $relsList.innerHTML = relsHtml || '<p class="text-xs text-slate-600 italic">none detected</p>';

  $compPanel.classList.remove("hidden");
}

// ── Main generate flow ──────────────────────────────────────────────────────

async function generate() {
  const text = $requirements.value.trim();
  if (!text) { showToast("Please enter system requirements."); return; }
  if (text.split(/\s+/).length < 3) { showToast("Please provide at least a few sentences."); return; }

  setLoading(true);

  try {
    const res = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Server error (${res.status})`);
    }

    const data = await res.json();

    // Populate editor
    $editor.value = data.plantuml_code;

    // Show diagram
    $diagramImg.src = data.diagram_url;
    $diagramImg.classList.remove("hidden");
    $placeholder.classList.add("hidden");

    // Show highlighted text
    $highlightedTxt.innerHTML = data.highlighted_text;
    $highlightedSec.classList.remove("hidden");

    // Show components
    renderComponents(data.classes, data.relationships);

    // Show action buttons
    $btnCopy.classList.remove("hidden");
    $btnDownload.classList.remove("hidden");
    $btnReRender.classList.remove("hidden");

  } catch (err) {
    showToast(err.message);
  } finally {
    setLoading(false);
  }
}

// ── Re-render after manual edits ────────────────────────────────────────────

async function reRender() {
  const code = $editor.value.trim();
  if (!code) { showToast("Editor is empty."); return; }

  try {
    const res = await fetch("/api/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ plantuml_code: code }),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Render error (${res.status})`);
    }

    const data = await res.json();
    $diagramImg.src = data.diagram_url;
    $diagramImg.classList.remove("hidden");
    $placeholder.classList.add("hidden");

  } catch (err) {
    showToast(err.message);
  }
}

// ── Copy & Download ─────────────────────────────────────────────────────────

function copyToClipboard() {
  navigator.clipboard.writeText($editor.value).then(
    ()  => { $btnCopy.textContent = "✓ Copied!"; setTimeout(() => { $btnCopy.textContent = "📋 Copy"; }, 2000); },
    ()  => showToast("Failed to copy."),
  );
}

function downloadUml() {
  const blob = new Blob([$editor.value], { type: "text/plain" });
  const url  = URL.createObjectURL(blob);
  const a    = document.createElement("a");
  a.href     = url;
  a.download = "diagram.puml";
  a.click();
  URL.revokeObjectURL(url);
}

// ── Event listeners ─────────────────────────────────────────────────────────

$btnGenerate.addEventListener("click", generate);
$btnCopy.addEventListener("click", copyToClipboard);
$btnDownload.addEventListener("click", downloadUml);
$btnReRender.addEventListener("click", reRender);

// Allow Ctrl+Enter to submit
$requirements.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") generate();
});
