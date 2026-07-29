"use strict";

const $ = (id) => document.getElementById(id);
let currentTaskId = null;

/** 顶部轻提示（3 秒自动消失，不挡操作） */
function _toast(msg, ms) {
  const el = document.createElement("div");
  el.textContent = msg;
  el.style.cssText =
    "position:fixed;top:12px;left:50%;transform:translateX(-50%);" +
    "background:#1e293b;color:#fff;padding:8px 18px;border-radius:8px;" +
    "font-size:13px;z-index:9999;box-shadow:0 4px 16px rgba(0,0,0,.2);opacity:1;" +
    "transition:opacity .4s;pointer-events:none;";
  document.body.appendChild(el);
  setTimeout(() => { el.style.opacity = "0"; }, ms || 2500);
  setTimeout(() => el.remove(), (ms || 2500) + 400);
}

$("upload-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = $("upload-form");
  const fd = new FormData();
  const urlVal = $("url").value.trim();
  const fileEl = $("file").files[0];
  if (urlVal) {
    fd.append("url", urlVal);
  } else if (fileEl) {
    fd.append("file", fileEl);
  } else {
    alert("请选择文件，或粘贴一个链接。");
    return;
  }
  fd.append("title", $("title").value);
  fd.append("author", $("author").value);
  fd.append("year", $("year").value);
  fd.append("content_type", $("content_type").value);
  fd.append("lang", $("lang").value);
  fd.append("base_url", $("base_url").value);
  fd.append("model", $("model").value);
  fd.append("api_key", $("api_key").value);
  fd.append("auto_confirm", $("auto_confirm").checked ? "true" : "false");

  $("submit-btn").disabled = true;
  $("submit-btn").textContent = "提交中…";
  resetUI();

  try {
    const res = await fetch("/api/distill", { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "提交失败");
    currentTaskId = data.task_id;
    $("progress-card").classList.remove("hidden");
    connectStream(currentTaskId);
  } catch (err) {
    alert("错误：" + err.message);
    $("submit-btn").disabled = false;
    $("submit-btn").textContent = "开始蒸馏";
  }
});

function resetUI() {
  $("log").innerHTML = "";
  $("progress-bar").style.width = "0%";
  $("stage-badge").textContent = "等待中…";
  $("result-card").classList.add("hidden");
}

function connectStream(tid) {
  const es = new EventSource(`/api/tasks/${tid}/stream`);
  es.onmessage = (ev) => {
    const e = JSON.parse(ev.data);
    if (e.type === "stage") {
      $("stage-badge").textContent = "当前阶段：" + stageLabel(e.stage);
    } else if (e.type === "progress") {
      $("progress-bar").style.width = e.progress + "%";
    } else if (e.type === "log") {
      const div = document.createElement("div");
      div.className = "log-line";
      div.innerHTML = `<span class="ts">${e.t}</span> ${escapeHtml(e.msg)}`;
      $("log").appendChild(div);
      $("log").scrollTop = $("log").scrollHeight;
    } else if (e.type === "done") {
      es.close();
      onDone(tid, e.result);
    } else if (e.type === "error") {
      es.close();
      const div = document.createElement("div");
      div.className = "log-line err";
      div.textContent = "❌ " + e.error;
      $("log").appendChild(div);
      $("submit-btn").disabled = false;
      $("submit-btn").textContent = "开始蒸馏";
    } else if (e.type === "confirm") {
      showConfirmModal(e.items, e.gate);
    }
  };
  es.onerror = () => { /* 浏览器会自动重连或关闭 */ };
}

// ---------- 人工确认弹窗（阶段0 骨架 / 阶段1.5 入选 / 装包前安全确认） ----------

/** 空候选项时自动确认，不弹窗挡操作 */
async function _autoConfirmEmpty(gate) {
  try {
    await fetch(`/api/tasks/${currentTaskId}/confirm`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ selected: [] }),
    });
  } catch (_) { /* 忽略网络错误 */ }
  _toast(`「${gate || "确认"}」无候选项，已自动继续`);
}

/** 判断 items 是否有可展示的有效内容 */
function _hasVisibleItems(items) {
  if (!items || !items.length) return false;
  return items.some((it) => (it.title || it.id || "").trim());
}

function showConfirmModal(items, gate) {
  // 三层防护：空数组 / 全是空对象 / 无可见标题 → 自动跳过
  if (!_hasVisibleItems(items)) {
    _autoConfirmEmpty(gate);
    return;
  }
  const titles = {
    stage0: "阶段 0 · 确认全书骨架",
    stage1_5: "阶段 1.5 · 确认入选名单",
    preinstall: "装包前 · 安全确认",
  };
  const subs = {
    stage0: "以下为全书骨架的主要板块，勾选你希望本次蒸馏重点覆盖的；取消勾选的板块将不在本次重点范围内。确认后继续。",
    stage1_5: "以下单元通过了三重验证，勾选要保留的，取消则淘汰。确认后继续阶段 2 构建 Skill。",
    preinstall: "以下为每个 skill 的安全审查结果（红旗）。装包前请复核风险：取消勾选可在打包时剔除该 skill。确认后打包。",
  };
  $("confirm-title").textContent = titles[gate] || "确认";
  $("confirm-sub").textContent = subs[gate] || "";
  $("confirm-submit").textContent = gate === "preinstall" ? "确认并打包" : "确认并继续";

  const list = $("confirm-list");
  list.innerHTML = "";
  items.forEach((it) => {
    const label = document.createElement("label");
    const riskCls = it.risk ? "cf-risk-" + it.risk.toLowerCase() : "";
    label.className = "cf-item " + riskCls;
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = true;
    cb.dataset.id = it.id;
    label.appendChild(cb);
    const b = document.createElement("b");
    b.textContent = it.title || it.id;
    label.appendChild(b);
    if (it.type && it.type !== "vet") {
      const sp = document.createElement("span");
      sp.className = "cf-type";
      sp.textContent = it.type || "";
      label.appendChild(sp);
    }
    if (it.risk) {
      const badge = document.createElement("span");
      badge.className = "badge-risk " + it.risk;
      badge.textContent = "风险 " + it.risk;
      label.appendChild(badge);
    }
    if (it.flags && it.flags.length) {
      const ul = document.createElement("ul");
      ul.className = "cf-flags";
      it.flags.forEach((f) => {
        const li = document.createElement("li");
        li.textContent = f;
        ul.appendChild(li);
      });
      label.appendChild(ul);
    }
    list.appendChild(label);
  });
  $("confirm-mask").classList.remove("hidden");
}

/** 关闭弹窗：全选 + 提交确认（等价于用户手动全选后点确认） */
async function _dismissModal() {
  // 全选所有 checkbox（包括不可见的），然后提交
  const cbs = document.querySelectorAll("#confirm-list input[type=checkbox]");
  const selected = Array.from(cbs).map((c) => c.dataset.id);
  try {
    await fetch(`/api/tasks/${currentTaskId}/confirm`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ selected }),
    });
  } catch (_) { /* ignore */ }
  $("confirm-mask").classList.add("hidden");
}

$("confirm-all").onclick = () => {
  document.querySelectorAll("#confirm-list input[type=checkbox]").forEach((c) => (c.checked = true));
};
$("confirm-none").onclick = () => {
  document.querySelectorAll("#confirm-list input[type=checkbox]").forEach((c) => (c.checked = false));
};
$("confirm-close").onclick = () => _dismissModal();
// 点击遮罩背景也关闭
$("confirm-mask").addEventListener("click", (e) => {
  if (e.target === e.currentTarget) _dismissModal();
});
$("confirm-submit").onclick = async () => {
  const cbs = document.querySelectorAll("#confirm-list input[type=checkbox]");
  const selected = Array.from(cbs).filter((c) => c.checked).map((c) => c.dataset.id);
  try {
    await fetch(`/api/tasks/${currentTaskId}/confirm`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ selected }),
    });
  } catch (err) {
    alert("提交确认失败：" + err.message);
  }
  $("confirm-mask").classList.add("hidden");
};

// ---------- 模型后端预设 ----------
async function loadProviders() {
  try {
    const r = await fetch("/api/providers");
    const d = await r.json();
    const sel = $("backend");
    sel.innerHTML = "";
    d.providers.forEach((p) => {
      const o = document.createElement("option");
      o.value = p.id;
      o.textContent = p.name;
      o.dataset.base = p.base_url;
      o.dataset.model = p.model;
      o.dataset.key = p.key_hint;
      sel.appendChild(o);
    });
  } catch (e) {
    /* 忽略：保留默认空选项 */
  }
}
$("backend").addEventListener("change", () => {
  const o = $("backend").selectedOptions[0];
  if (!o) return;
  $("base_url").value = o.dataset.base || "";
  $("model").value = o.dataset.model || "";
  $("api_key").placeholder = o.dataset.key || "可留空";
});
loadProviders();

function stageLabel(s) {
  const map = {
    ingest: "摄取（转写/抽取文本）",
    stage0: "阶段0 · 整书理解",
    stage1: "阶段1 · 并行提取",
    stage1_5: "阶段1.5 · 三重验证",
    stage2: "阶段2 · RIA++ 构造 Skill",
    stage3: "阶段3 · Zettelkasten 链接",
    stage4: "阶段4 · 压力测试",
    stage5: "阶段5 · 交付 DIGEST",
  };
  return map[s] || s;
}

async function onDone(tid, result) {
  $("submit-btn").disabled = false;
  $("submit-btn").textContent = "开始蒸馏";
  $("result-card").classList.remove("hidden");
  $("result-summary").innerHTML =
    `✅ 蒸馏完成，产出 <b>${result.skill_count}</b> 个 skill。<br>slug: <code>${result.slug}</code>`;
  $("download-btn").href = `/api/tasks/${tid}/download`;
  await loadTree(tid, result.slug);
}

async function loadTree(tid, slug) {
  const res = await fetch(`/api/tasks/${tid}/tree`);
  const data = await res.json();
  const tree = $("tree");
  tree.innerHTML = "";
  data.files.forEach((f) => {
    const div = document.createElement("div");
    div.className = "tree-item";
    div.textContent = (f.path.includes("/") ? "  " : "▸ ") + f.name;
    div.onclick = () => viewFile(tid, f.path, f.name);
    tree.appendChild(div);
  });
}

async function viewFile(tid, path, name) {
  const res = await fetch(`/api/files/${tid}/${encodeURIComponent(path)}`);
  const text = await res.text();
  const viewer = $("viewer");
  viewer.innerHTML = `<div class="file-head">${name}</div><pre class="file-body">${escapeHtml(text)}</pre>`;
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}
