(() => {
  const state = {
    data: null,
    activeRunId: null,
  };

  const $ = (sel) => document.querySelector(sel);

  function showToast(msg) {
    const el = $("#toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => el.classList.add("hidden"), 2000);
  }

  async function api(url, options = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    return data;
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function getActiveRun() {
    if (!state.data) return null;
    return state.data.runs.find((r) => r.id === state.activeRunId) || state.data.runs[0] || null;
  }

  function countRunErrors(run) {
    let total = 0;
    const rows = run.rows || {};
    for (const pid of Object.keys(rows)) {
      const cells = rows[pid]?.cells || {};
      for (const v of Object.values(cells)) {
        if (String(v || "").trim()) total++;
      }
    }
    return total;
  }

  async function loadState() {
    state.data = await api("/api/state");
    if (!state.activeRunId || !state.data.runs.some((r) => r.id === state.activeRunId)) {
      state.activeRunId = state.data.runs[state.data.runs.length - 1]?.id || null;
    }
    renderAll();
  }

  function renderAll() {
    renderRunTabs();
    renderSheet();
    renderNotes();
  }

  function renderRunTabs() {
    const container = $("#run-tabs");
    const runs = state.data.runs || [];
    container.innerHTML = runs
      .map((r) => {
        const active = r.id === state.activeRunId ? "active" : "";
        const errCount = countRunErrors(r);
        return `
          <button type="button" class="run-tab ${active}" data-run-id="${escapeHtml(r.id)}">
            <span>${escapeHtml(r.name)}</span>
            <span class="run-tab-err">${errCount} lỗi</span>
          </button>
        `;
      })
      .join("");

    container.querySelectorAll(".run-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeRunId = btn.dataset.runId;
        renderAll();
      });
    });

    $("#btn-delete-run").classList.toggle("hidden", runs.length <= 1);
  }

  function renderSheet() {
    const run = getActiveRun();
    if (!run) return;
    const cols = state.data.columns || [];
    const personas = state.data.personas || [];
    const rowsData = run.rows || {};

    // Header
    $("#sheet-head").innerHTML = `
      <tr>
        <th class="col-prompt">Persona Set (Case)</th>
        ${cols
          .map(
            (c) => `
          <th class="col-step">
            <div class="th-inner">
              <span>${escapeHtml(c.label)}</span>
              <span class="th-del" data-del-col="${escapeHtml(c.id)}" title="Xóa cột này">&times;</span>
            </div>
          </th>
        `
          )
          .join("")}
        <th class="col-add" id="btn-add-col" title="Thêm cột bước / lỗi mới">+</th>
      </tr>
    `;

    // Body
    $("#sheet-body").innerHTML = personas
      .map((p) => {
        const r = rowsData[p.id] || { checked: false, cells: {} };
        const cells = r.cells || {};
        const diskInfo = p.live.has_artifacts_file
          ? `${p.live.artifact_keys.length} artifacts • ${p.live.generated_py_count} .py`
          : "chưa có output";

        return `
          <tr data-pid="${escapeHtml(p.id)}">
            <td class="prompt-cell">
              <div class="prompt-top">
                <input type="checkbox" class="prompt-tick" ${r.checked ? "checked" : ""} title="Đánh dấu đã kiểm tra" />
                <span class="prompt-name" data-inspect-pid="${escapeHtml(p.id)}" title="Bấm để xem models & artifacts">${escapeHtml(p.id)}</span>
              </div>
              <div class="prompt-sub">${escapeHtml(p.category)} &bull; ${escapeHtml(diskInfo)}</div>
            </td>
            ${cols
              .map((c) => {
                const val = cells[c.id] || "";
                const hasErr = val.trim().length > 0;
                return `
                  <td class="cell-td ${hasErr ? "has-error" : ""}">
                    <textarea class="cell-input" data-pid="${escapeHtml(p.id)}" data-col="${escapeHtml(c.id)}" placeholder="">${escapeHtml(val)}</textarea>
                  </td>
                `;
              })
              .join("")}
            <td style="background:#fafafa;"></td>
          </tr>
        `;
      })
      .join("");

    renderFooter();

    // Wire header actions
    $("#btn-add-col").addEventListener("click", async () => {
      const label = prompt("Nhập tên cột mới (VD: Prompt Parsing, Rate Limit, Citations...):");
      if (!label || !label.trim()) return;
      await api("/api/columns", { method: "POST", body: JSON.stringify({ label: label.trim() }) });
      await loadState();
      showToast(`Đã thêm cột "${label.trim()}"`);
    });

    $("#sheet-head").querySelectorAll(".th-del").forEach((el) => {
      el.addEventListener("click", async () => {
        const colId = el.dataset.delCol;
        if (!confirm(`Xóa cột "${colId}"?`)) return;
        await api(`/api/columns/${encodeURIComponent(colId)}`, { method: "DELETE" });
        await loadState();
        showToast("Đã xóa cột");
      });
    });

    // Wire row ticks
    $("#sheet-body").querySelectorAll(".prompt-tick").forEach((cb) => {
      cb.addEventListener("change", async (e) => {
        const pid = e.target.closest("tr").dataset.pid;
        run.rows = run.rows || {};
        run.rows[pid] = run.rows[pid] || { checked: false, cells: {} };
        run.rows[pid].checked = e.target.checked;
        await api(`/api/runs/${encodeURIComponent(run.id)}/cells/${encodeURIComponent(pid)}`, {
          method: "PUT",
          body: JSON.stringify({ checked: e.target.checked }),
        });
        renderFooter();
      });
    });

    // Wire persona inspect modal
    $("#sheet-body").querySelectorAll(".prompt-name").forEach((el) => {
      el.addEventListener("click", () => openCaseModal(el.dataset.inspectPid));
    });

    // Wire cell editing with auto-save on blur (and live % update on input)
    $("#sheet-body").querySelectorAll(".cell-input").forEach((ta) => {
      ta.addEventListener("input", () => {
        const pid = ta.dataset.pid;
        const col = ta.dataset.col;
        const val = ta.value;
        ta.closest("td").classList.toggle("has-error", val.trim().length > 0);
        run.rows = run.rows || {};
        run.rows[pid] = run.rows[pid] || { checked: false, cells: {} };
        run.rows[pid].cells = run.rows[pid].cells || {};
        if (val.trim()) {
          run.rows[pid].cells[col] = val.trim();
        } else {
          delete run.rows[pid].cells[col];
        }
        renderFooter();
        renderRunTabs();
      });

      ta.addEventListener("blur", async () => {
        const pid = ta.dataset.pid;
        const col = ta.dataset.col;
        await api(`/api/runs/${encodeURIComponent(run.id)}/cells/${encodeURIComponent(pid)}`, {
          method: "PUT",
          body: JSON.stringify({ col_id: col, value: ta.value }),
        });
      });
    });
  }

  function renderFooter() {
    const run = getActiveRun();
    if (!run) return;
    const cols = state.data.columns || [];
    const personas = state.data.personas || [];
    const totalCases = personas.length || 1;
    const rowsData = run.rows || {};
    const checkedCount = personas.filter((p) => rowsData[p.id]?.checked).length;

    $("#sheet-foot").innerHTML = `
      <tr>
        <td class="foot-label">Tỷ lệ lỗi (% trên ${totalCases} cases) &bull; Tick: ${checkedCount}/${totalCases}</td>
        ${cols
          .map((c) => {
            let errCount = 0;
            for (const p of personas) {
              const v = rowsData[p.id]?.cells?.[c.id] || "";
              if (v.trim()) errCount++;
            }
            const pct = Math.round((errCount / totalCases) * 100);
            return `
              <td>
                <div class="pct-value ${errCount === 0 ? "zero" : ""}">${pct}%</div>
                <div class="pct-sub">${errCount}/${totalCases}</div>
              </td>
            `;
          })
          .join("")}
        <td></td>
      </tr>
    `;
  }

  function renderNotes() {
    const run = getActiveRun();
    if (!run) return;
    $("#notes-title").textContent = `Ghi chú & Đã sửa gì — ${run.name}`;
    $("#notes-summary").textContent = `Tổng số ô lỗi trong ${run.name}: ${countRunErrors(run)}`;
    $("#field-fix-notes").value = run.fix_notes || "";
    $("#field-result-summary").value = run.result_summary || "";
    renderTagPool(run);
  }

  function renderTagPool(run) {
    const pool = $("#tag-pool");
    const allTags = state.data.component_tags || [];
    const selected = new Set(run.components_fixed || []);

    pool.innerHTML = allTags
      .map(
        (tag) => `
        <span class="tag-pill ${selected.has(tag) ? "selected" : ""}" data-tag="${escapeHtml(tag)}">
          <span>${escapeHtml(tag)}</span>
          <span class="tag-del" data-del-tag="${escapeHtml(tag)}" title="Xóa tag">&times;</span>
        </span>
      `
      )
      .join("");

    pool.querySelectorAll(".tag-pill").forEach((pill) => {
      pill.addEventListener("click", async (e) => {
        if (e.target.classList.contains("tag-del")) return;
        const tag = pill.dataset.tag;
        const cur = run.components_fixed || [];
        run.components_fixed = cur.includes(tag) ? cur.filter((t) => t !== tag) : [...cur, tag];
        renderTagPool(run);
        await api(`/api/runs/${encodeURIComponent(run.id)}`, {
          method: "PUT",
          body: JSON.stringify({ components_fixed: run.components_fixed }),
        });
      });
    });

    pool.querySelectorAll(".tag-del").forEach((el) => {
      el.addEventListener("click", async (e) => {
        e.stopPropagation();
        const tag = el.dataset.delTag;
        if (!confirm(`Xóa tag "${tag}"?`)) return;
        const res = await api(`/api/tags/${encodeURIComponent(tag)}`, { method: "DELETE" });
        state.data.component_tags = res.component_tags;
        run.components_fixed = (run.components_fixed || []).filter((t) => t !== tag);
        renderTagPool(run);
      });
    });
  }

  function openCaseModal(pid) {
    const p = state.data.personas.find((x) => x.id === pid);
    if (!p) return;
    $("#modal-title").textContent = `${p.id} (${p.category})`;
    const modelsRows = Object.entries(p.models || {})
      .map(([a, m]) => `<tr><td><strong>${escapeHtml(a)}</strong></td><td>${escapeHtml(m)}</td></tr>`)
      .join("");
    const detectedEntries = Object.entries(p.live.detected_cells || {});
    $("#modal-body").innerHTML = `
      <div><strong>Script:</strong> <code>${escapeHtml(p.script_path)}</code></div>
      <div style="margin-top:6px;"><strong>Artifacts trên disk:</strong> ${escapeHtml(p.live.artifact_keys.join(", ") || "chưa có")} | <strong>.py:</strong> ${p.live.generated_py_count}</div>
      ${
        detectedEntries.length
          ? `<div style="margin-top:8px; color:#dc2626;"><strong>Lỗi phát hiện từ disk:</strong> ${detectedEntries
              .map(([k, v]) => `<div>• <b>${escapeHtml(k)}</b>: ${escapeHtml(v)}</div>`)
              .join("")}</div>`
          : ""
      }
      <table class="model-list">
        <thead><tr><th>Agent</th><th>Primary Model</th></tr></thead>
        <tbody>${modelsRows || `<tr><td colspan="2" class="muted">-</td></tr>`}</tbody>
      </table>
    `;
    $("#modal-backdrop").classList.remove("hidden");
    $("#case-modal").classList.remove("hidden");
  }

  function closeCaseModal() {
    $("#modal-backdrop").classList.add("hidden");
    $("#case-modal").classList.add("hidden");
  }

  // Wire Global Actions
  $("#btn-new-run").addEventListener("click", async () => {
    const res = await api("/api/runs", { method: "POST", body: JSON.stringify({}) });
    state.activeRunId = res.run.id;
    await loadState();
    showToast(`Đã tạo ${res.run.name}`);
  });

  $("#btn-delete-run").addEventListener("click", async () => {
    const run = getActiveRun();
    if (!run) return;
    if (!confirm(`Xóa ${run.name}?`)) return;
    await api(`/api/runs/${encodeURIComponent(run.id)}`, { method: "DELETE" });
    state.activeRunId = null;
    await loadState();
    showToast(`Đã xóa ${run.name}`);
  });

  $("#btn-autofill").addEventListener("click", async () => {
    const run = getActiveRun();
    if (!run) return;
    const res = await api(`/api/runs/${encodeURIComponent(run.id)}/autofill`, { method: "POST" });
    await loadState();
    showToast(`Đã tự điền ${res.filled_count} ô lỗi từ generated_agents!`);
  });

  $("#btn-save-notes").addEventListener("click", async () => {
    const run = getActiveRun();
    if (!run) return;
    await api(`/api/runs/${encodeURIComponent(run.id)}`, {
      method: "PUT",
      body: JSON.stringify({
        fix_notes: $("#field-fix-notes").value,
        result_summary: $("#field-result-summary").value,
        components_fixed: run.components_fixed || [],
      }),
    });
    await loadState();
    showToast(`Đã lưu ghi chú cho ${run.name}`);
  });

  $("#btn-add-tag").addEventListener("click", async () => {
    const input = $("#new-tag-input");
    const tag = input.value.trim();
    if (!tag) return;
    const res = await api("/api/tags", { method: "POST", body: JSON.stringify({ tag }) });
    state.data.component_tags = res.component_tags;
    const run = getActiveRun();
    if (run) {
      const cur = run.components_fixed || [];
      if (!cur.includes(tag)) {
        run.components_fixed = [...cur, tag];
        await api(`/api/runs/${encodeURIComponent(run.id)}`, {
          method: "PUT",
          body: JSON.stringify({ components_fixed: run.components_fixed }),
        });
      }
      renderTagPool(run);
    }
    input.value = "";
    showToast(`Đã thêm tag "${tag}"`);
  });

  $("#btn-close-modal").addEventListener("click", closeCaseModal);
  $("#modal-backdrop").addEventListener("click", closeCaseModal);

  loadState().catch((err) => showToast(err.message));
})();
