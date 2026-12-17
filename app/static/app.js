/* Workbench client: autosave scoring cards, question switching, events, admin selects */

// Live updates need a fingerprint of each refreshable part exactly as the server
// sent it, taken before any script below changes classes on it.
window.__liveHash = (s) => { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return (h >>> 0).toString(36); };
document.querySelectorAll("[data-live-key]").forEach((el) => { el.dataset.liveHash = window.__liveHash(el.outerHTML); });
// What a page consists of (which children, which groups). When this differs from the
// server's current answer, swapping parts is not enough and the page reloads itself.
window.__liveStruct = (root) =>
  [...root.querySelectorAll("[data-live-key]")].map((e) => e.dataset.liveKey).sort().join(",") + "#" +
  [...root.querySelectorAll("[data-struct]")].map((e) => e.dataset.struct).join("|");
window.__liveStruct0 = window.__liveStruct(document);

(function () {
  "use strict";

  async function api(path, body) {
    const r = await fetch("/api" + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    let j = {};
    try { j = await r.json(); } catch (e) { /* ignore */ }
    return { status: r.status, j };
  }

  const teacherId = parseInt(document.body.dataset.teacher || "0", 10) || null;
  const I18N = window.I18N || {};
  const tr = (k, fb) => I18N[k] || fb;

  /* ---------- card state ---------- */

  // a count question's score from the number right (undefined when the card is not a count question)
  function countScore(tv) {
    if (!tv || !tv.dataset.hi) return undefined;
    if (tv.dataset.val === "") return null;
    const v = parseInt(tv.dataset.val, 10);
    return v >= parseInt(tv.dataset.hi, 10) ? 2 : v >= parseInt(tv.dataset.mid, 10) ? 1 : 0;
  }
  function paintCount(card) {
    const tv = card.querySelector(".trial-val"), out = card.querySelector(".count-score");
    if (!out) return;
    const sc = countScore(tv);
    out.dataset.score = sc == null ? "" : sc;
    out.textContent = sc == null ? "" : out.dataset.label + " " + sc;
  }

  function cardState(card) {
    const pick = (kind) => {
      const b = card.querySelector('.sbtn[data-kind="' + kind + '"].on');
      return b ? parseInt(b.dataset.val, 10) : null;
    };
    let academic = pick("a");
    const expression = pick("e");
    const hasIndep = !!card.querySelector('.sbtn[data-kind="i"]'), indep = pick("i");  // counting tasks: done independently or not
    const tv = card.querySelector(".trial-val");
    let trial = tv && tv.dataset.val !== "" ? parseInt(tv.dataset.val, 10) : null;
    const auto = countScore(tv);  // count questions: the score follows from the number right
    if (auto !== undefined) academic = auto;
    let status = null;
    const ta0 = card.querySelector(".note-ta");
    // "how many right" starts from 0: once anything else on the card is recorded, an untouched count is 0 right
    // (not for an older record that has a score but no count)
    if (tv && trial === null && !tv.dataset.legacy && !card.querySelector(".pill.on") &&
        (academic !== null || expression !== null || indep !== null || (ta0 && ta0.value.trim() !== ""))) {
      trial = 0;
      if (auto !== undefined) academic = 0;
    }
    if (card.querySelector('.pill[data-status="not_observed"].on')) status = "not_observed";
    else if (card.querySelector('.pill[data-status="not_completed"].on')) status = "not_completed";
    else if (academic !== null || expression !== null || trial !== null || indep !== null) status = "scored";
    const ta = card.querySelector(".note-ta");
    const note = ta ? ta.value : "";
    if (status === null && note.trim() !== "") status = "scored";
    const zb = card.querySelector(".zh-btn");
    const out = { academic, expression, trial, status, note };
    if (hasIndep) out.indep = indep;
    if (zb) out.in_chinese = zb.classList.contains("on");  // the child answered in Chinese
    return out;
  }

  function applyRecord(card, rec) {
    card.dataset.rev = rec.rev;
    card.querySelectorAll(".sbtn").forEach((b) => b.classList.remove("on"));
    if (rec.status !== "not_observed" && rec.status !== "not_completed") {
      if (rec.academic !== null && rec.academic !== undefined) {
        const b = card.querySelector('.sbtn[data-kind="a"][data-val="' + rec.academic + '"]');
        if (b) b.classList.add("on");
      }
      if (rec.expression !== null && rec.expression !== undefined) {
        const b = card.querySelector('.sbtn[data-kind="e"][data-val="' + rec.expression + '"]');
        if (b) b.classList.add("on");
      }
      if (rec.indep !== null && rec.indep !== undefined) {
        const b = card.querySelector('.sbtn[data-kind="i"][data-val="' + rec.indep + '"]');
        if (b) b.classList.add("on");
      }
    }
    card.querySelectorAll(".pill").forEach((p) => {
      p.classList.toggle("on", p.dataset.status === rec.status);
    });
    const tv = card.querySelector(".trial-val");
    if (tv) {
      tv.dataset.val = rec.trial === null || rec.trial === undefined ? "" : String(rec.trial);
      if (tv.dataset.val === "" && tv.dataset.hi && rec.status === "scored" && rec.academic !== null && rec.academic !== undefined) tv.dataset.legacy = "1";
      else delete tv.dataset.legacy;
      tv.textContent = tv.dataset.val === "" ? (tv.dataset.legacy ? "–" : "0") : tv.dataset.val;
    }
    paintCount(card);
    const ta = card.querySelector(".note-ta");
    if (ta) ta.value = rec.note || "";
    const zb = card.querySelector(".zh-btn");
    if (zb && rec.in_chinese !== undefined) { zb.classList.toggle("on", !!rec.in_chinese); zb.setAttribute("aria-pressed", rec.in_chinese ? "true" : "false"); }
    card.dataset.status = rec.status || "";
    updateChips();
  }

  /* ---------- drag-on-tablet tasks (static/drag.js) ---------- */
  function paintDrag(row) {
    let rec = null;
    try { rec = JSON.parse(row.querySelector(".drag-rec").textContent || "null"); } catch (e) { /* none */ }
    const out = row.querySelector(".drag-result"), view = row.querySelector(".drag-view");
    out.textContent = rec ? tr("dragResult", "Auto-scored {score}: {right} of {total} right").replace("{score}", rec.score).replace("{right}", rec.right).replace("{total}", rec.total) : "";
    out.dataset.score = rec ? rec.score : "";
    view.hidden = !rec;
    if (rec) row.querySelector(".drag-start-txt").textContent = tr("dragAgain", "Do it again");
    row.querySelector(".drag-start").classList.toggle("btn-ghost", !!rec);
  }
  const paintAllDrag = () => document.querySelectorAll(".drag-row").forEach(paintDrag);
  paintAllDrag();
  document.addEventListener("live:updated", paintAllDrag);
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest(".drag-start, .drag-view");
    if (!b || !window.MIDrag) return;
    const row = b.closest(".drag-row"), card0 = b.closest(".qcard");
    const sid = card0.dataset.student, code = card0.dataset.code;
    const cfg = JSON.parse(row.querySelector(".drag-cfg").textContent);
    if (b.classList.contains("drag-view")) {
      const rec = JSON.parse(row.querySelector(".drag-rec").textContent || "null");
      if (rec) window.MIDrag.play(cfg, { title: row.dataset.title, review: true, placement: rec.placement });
      return;
    }
    window.MIDrag.play(cfg, { title: row.dataset.title, async onCheck(placement, close) {
      const { j } = await api("/drag/check", { student_id: parseInt(sid, 10), code, placement });
      if (!j.ok) { alert(tr("saveFailed", "Save failed")); return; }
      close();  // the child does not see right or wrong; the teacher reads it on the card
      const card = document.querySelector('.qcard[data-student="' + sid + '"][data-code="' + code + '"]') || card0;  // a live update may have redrawn it
      applyRecord(card, j.current);
      card.dataset.status = "scored";
      const r = card.querySelector(".drag-row");
      r.querySelector(".drag-rec").textContent = j.current.drag || "null";
      paintDrag(r);
      const ind = card.querySelector(".save-ind");
      if (ind) { ind.textContent = tr("saved", "Saved"); ind.classList.add("show"); ind.classList.remove("err"); setTimeout(() => ind.classList.remove("show"), 1400); }
    } });
  });

  let saveTimers = new Map();

  function queueSave(card, delay) {
    const key = card.dataset.student + ":" + card.dataset.code;
    clearTimeout(saveTimers.get(key));
    saveTimers.set(key, setTimeout(() => { saveTimers.delete(key); runSave(card); }, delay === undefined ? 350 : delay));
  }

  // saves on their way to the server, so a page can wait for them before it navigates
  const inflight = new Set();
  function runSave(card) {
    const p = saveCard(card).catch(() => {}).finally(() => inflight.delete(p));
    inflight.add(p);
    return p;
  }
  async function flushSaves() {
    const ae = document.activeElement;
    if (ae && ae.classList && ae.classList.contains("note-ta")) ae.blur();  // a comment is saved when its box loses focus
    Array.from(saveTimers.keys()).forEach((key) => {
      clearTimeout(saveTimers.get(key)); saveTimers.delete(key);
      const [sid, code] = key.split(":");
      const card = document.querySelector('.qcard[data-student="' + sid + '"][data-code="' + code + '"]');
      if (card) runSave(card);
    });
    await Promise.all(Array.from(inflight));
  }

  async function saveCard(card) {
    const state = cardState(card);
    const payload = Object.assign(state, {
      student_id: parseInt(card.dataset.student, 10),
      code: card.dataset.code,
      rev: parseInt(card.dataset.rev || "0", 10),
      teacher_id: teacherId,
    });
    card.classList.add("saving");
    const { status, j } = await api("/record/upsert", payload);
    card.classList.remove("saving");
    const ind = card.querySelector(".save-ind");
    if (status === 409 && j.conflict) {
      showConflict(card, j.current);
      return;
    }
    if (j.ok) {
      const nta = card.querySelector(".note-ta");
      if (nta && nta.value === state.note) nta.defaultValue = nta.value;
      card.dataset.rev = j.rev;
      card.dataset.status = state.status || "";
      const stv = card.querySelector(".trial-val");
      if (stv && state.trial === 0 && stv.dataset.val === "") { stv.dataset.val = "0"; stv.textContent = "0"; paintCount(card); }  // saved as 0 right
      card.classList.toggle("st-not_observed", state.status === "not_observed");
      card.classList.toggle("st-not_completed", state.status === "not_completed");
      if (ind) {
        ind.textContent = tr("saved", "Saved");
        ind.classList.add("show");
        ind.classList.remove("err");
        setTimeout(() => ind.classList.remove("show"), 1400);
      }
      updateChips();
    } else if (ind) {
      ind.textContent = tr("saveFailed", "Save failed");
      ind.classList.add("show", "err");
    }
  }

  function showConflict(card, current) {
    const bar = card.querySelector(".conflict-bar");
    if (!bar) return;
    bar.innerHTML = "";
    const span = document.createElement("span");
    span.textContent = tr("updatedBy", "Updated by") + " " + (current.by || tr("another", "another teacher"));
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = tr("loadLatest", "Load latest");
    btn.addEventListener("click", () => {
      applyRecord(card, current);
      bar.classList.remove("show");
    });
    bar.appendChild(span);
    bar.appendChild(btn);
    bar.classList.add("show");
  }

  /* ---------- question switching (group page) ---------- */

  function showSection(code) {
    document.querySelectorAll(".code-section").forEach((s) => {
      s.classList.toggle("hidden", s.dataset.code !== code);
    });
    document.querySelectorAll(".qchip").forEach((c) => {
      c.classList.toggle("on", c.dataset.code === code);
    });
    window.scrollTo({ top: 0, behavior: "instant" in window ? "instant" : "auto" });
  }

  function updateChips() {
    document.querySelectorAll(".code-section").forEach((sec) => {
      const cards = sec.querySelectorAll(".qcard");
      if (!cards.length) return;
      let done = 0;
      cards.forEach((c) => { if (c.dataset.status) done += 1; });
      const chip = document.querySelector('.qchip[data-code="' + sec.dataset.code + '"]');
      if (chip) {
        const prog = chip.querySelector(".qchip-prog");
        if (prog) prog.textContent = cards.length === 1 ? (done ? "✓" : "") : done + "/" + cards.length;
        chip.classList.toggle("done", done === cards.length);
      }
    });
  }

  function currentSectionIndex() {
    const secs = Array.from(document.querySelectorAll(".code-section"));
    return secs.findIndex((s) => !s.classList.contains("hidden"));
  }

  /* ---------- clicks ---------- */

  document.addEventListener("click", (ev) => {
    const chip = ev.target.closest(".qchip");
    if (chip) {
      if (document.body.dataset.page === "student") {
        const sec = document.querySelector('.code-section[data-code="' + chip.dataset.code + '"]');
        if (sec) sec.scrollIntoView({ behavior: "smooth", block: "start" });
      } else {
        showSection(chip.dataset.code);
      }
      return;
    }

    const nav = ev.target.closest(".qprev, .qnext");
    if (nav) {
      const secs = Array.from(document.querySelectorAll(".code-section"));
      let i = currentSectionIndex();
      i += nav.classList.contains("qnext") ? 1 : -1;
      if (i >= 0 && i < secs.length) showSection(secs[i].dataset.code);
      return;
    }

    const card = ev.target.closest(".qcard");
    if (!card) return;

    const sbtn = ev.target.closest(".sbtn");
    if (sbtn) {
      const kind = sbtn.dataset.kind;
      const was = sbtn.classList.contains("on");
      card.querySelectorAll('.sbtn[data-kind="' + kind + '"]').forEach((b) => b.classList.remove("on"));
      if (!was) sbtn.classList.add("on");
      card.querySelectorAll(".pill").forEach((p) => p.classList.remove("on"));
      queueSave(card, 150);
      return;
    }

    const zb = ev.target.closest(".zh-btn");
    if (zb) {  // the child answered this task in Chinese
      const on = zb.classList.toggle("on");
      zb.setAttribute("aria-pressed", on ? "true" : "false");
      queueSave(card, 150);
      return;
    }

    const pill = ev.target.closest(".pill");
    if (pill) {
      const was = pill.classList.contains("on");
      card.querySelectorAll(".pill").forEach((p) => p.classList.remove("on"));
      card.querySelectorAll(".sbtn").forEach((b) => b.classList.remove("on"));
      const tv = card.querySelector(".trial-val");
      if (tv) { tv.dataset.val = ""; delete tv.dataset.legacy; tv.textContent = "0"; }
      if (!was) pill.classList.add("on");
      queueSave(card, 150);
      return;
    }

    const step = ev.target.closest(".tminus, .tplus");
    if (step) {
      const tv = card.querySelector(".trial-val");
      const max = parseInt(tv.dataset.max, 10);
      let v = tv.dataset.val === "" ? null : parseInt(tv.dataset.val, 10);
      if (step.classList.contains("tplus")) v = v === null ? 1 : Math.min(max, v + 1);
      else v = v === null ? 0 : v === 0 ? null : v - 1;  // from blank, minus records 0; minus again clears it
      tv.dataset.val = v === null ? "" : String(v);
      delete tv.dataset.legacy;
      tv.textContent = v === null ? "0" : String(v);
      paintCount(card);
      card.querySelectorAll(".pill").forEach((p) => p.classList.remove("on"));
      queueSave(card, 400);
      return;
    }

    const noteBtn = ev.target.closest(".note-btn");
    if (noteBtn) {
      const wrap = card.querySelector(".note-wrap");
      wrap.classList.toggle("open");
      if (wrap.classList.contains("open")) wrap.querySelector(".note-ta").focus();
      return;
    }
  });

  document.addEventListener(
    "blur",
    (ev) => {
      if (ev.target && ev.target.classList && ev.target.classList.contains("note-ta")) {
        const card = ev.target.closest(".qcard");
        if (!card) return;
        const btn = card.querySelector(".note-btn");
        if (btn) btn.classList.toggle("has-note", ev.target.value.trim() !== "");
        queueSave(card, 0);
      }
    },
    true
  );

  updateChips();
  document.addEventListener("live:updated", updateChips);

  /* ---------- events (student page) ---------- */

  // Child page: the roster and the distraction bar sit on one line just below the sticky header
  // (its height changes when the task chips wrap) and both end 14px above the bottom of the screen.
  const dzBar = document.querySelector(".dz-bar"), stickyHead = document.querySelector(".student-sticky");
  if (dzBar && stickyHead) {
    const split = dzBar.closest(".split") || dzBar;
    let stuckTop = 0, queued = false;
    const fit = () => {
      queued = false;
      // before the header sticks the columns start a little lower: use where the bar really is
      const top = Math.max(stuckTop, dzBar.getBoundingClientRect().top);
      split.style.setProperty("--side-h", Math.max(240, Math.round(window.innerHeight - top - 14)) + "px");
    };
    const place = () => {
      stuckTop = Math.round((parseFloat(getComputedStyle(stickyHead).top) || 0) + stickyHead.getBoundingClientRect().height + 8);
      split.style.setProperty("--dz-top", stuckTop + "px");
      fit();
    };
    place();
    if (window.ResizeObserver) new ResizeObserver(place).observe(stickyHead);
    window.addEventListener("resize", place);
    window.addEventListener("scroll", () => { if (!queued) { queued = true; requestAnimationFrame(fit); } }, { passive: true });
  }

  // the line above the list: everything recorded so far for this child (the form below only adds a new record)
  function paintDzTotal() {
    const out = document.getElementById("dz-total"), list = document.getElementById("event-list");
    if (!out || !list) return;
    let n = 0, p = 0;
    list.querySelectorAll("li").forEach((li) => { n += parseInt(li.dataset.count || "0", 10) || 0; p += parseInt(li.dataset.points || "0", 10) || 0; });
    out.textContent = list.children.length ? out.dataset.tpl.replace("{n}", n).replace("{p}", p) : out.dataset.none;
  }
  paintDzTotal();
  document.addEventListener("live:updated", paintDzTotal);
  const evForm = document.getElementById("event-form");
  if (evForm) {
    // Distraction counter: for the chosen session part, the form shows what is already recorded
    // (times, followed or not, note). Change it and save to correct it; 0 removes the record.
    // Area and points are worked out by the server.
    const out = { yes: evForm.querySelector('[data-count="yes"]'), no: evForm.querySelector('[data-count="no"]') };
    const note = evForm.querySelector('input[name="reason"]');
    const stageSel = evForm.querySelector('select[name="stage"]');
    const part = document.getElementById("dz-part"), state = document.getElementById("dz-state");
    const listEl = () => document.getElementById("event-list");  // a live update may redraw it
    // cur: the child's totals over the whole session (what the two counters show, shared with the team pages);
    // here: what is recorded under the part chosen in the list (its sub-total and its note)
    let cur = { yes: 0, no: 0 }, here = { yes: 0, no: 0, reason: "" }, busy = false;
    const dirty = () => busy || note.value.trim() !== here.reason;
    function paint() {
      out.yes.textContent = cur.yes; out.no.textContent = cur.no;
      evForm.querySelectorAll(".dz-undo").forEach((b) => { b.disabled = cur[b.dataset.for] === 0; });
      part.textContent = part.dataset.tpl.replace("{n}", here.yes + here.no).replace("{p}", here.yes + 2 * here.no);
    }
    function totals() {
      const lis = [...listEl().querySelectorAll("li")].filter((li) => li.dataset.followed);
      const sum = (k) => lis.filter((li) => li.dataset.followed === k).reduce((t, li) => t + (parseInt(li.dataset.count || "0", 10) || 0), 0);
      return { yes: sum("yes"), no: sum("no") };
    }
    const stageText = (v) => { const o = [...stageSel.options].find((x) => x.value === v); return o ? o.text : v; };
    function addLi(list, it) {
      const li = document.createElement("li");
      li.dataset.id = it.id; li.dataset.count = it.count; li.dataset.points = it.points;
      li.dataset.stage = it.stage; li.dataset.followed = it.followed; li.dataset.reason = it.reason || "";
      li.innerHTML =
        '<span class="ev-stage"></span><span class="ev-dz"></span>' +
        '<span class="ev-follow ev-follow-' + (it.followed === "yes" ? "yes" : "no") + '"></span>' +
        '<span class="ev-points">−' + parseInt(it.points, 10) + "</span>" +
        '<span class="ev-reason"></span><span class="by"></span>' +
        '<button type="button" class="ev-del"></button>';
      li.querySelector(".ev-stage").textContent = stageText(it.stage);
      li.querySelector(".ev-dz").textContent = (list.dataset.dz || "Distracted ×{n}").replace("{n}", it.count);
      li.querySelector(".ev-follow").textContent = it.followed === "yes" ? list.dataset.yes : list.dataset.no;
      li.querySelector(".ev-reason").textContent = it.reason;
      li.querySelector(".by").textContent = (it.by || "") + " · " + it.time;
      li.querySelector(".ev-del").textContent = list.dataset.del || "Delete";
      return li;
    }
    function done(ok) {
      if (!ok) { state.textContent = state.dataset.failed; state.classList.add("err"); return false; }
      state.classList.remove("err");
      state.textContent = state.dataset.saved;
      setTimeout(() => { if (state.textContent === state.dataset.saved) state.textContent = ""; }, 1600);
      return true;
    }
    // one tap = one distraction, recorded under the chosen part; the answer lists every record of the child
    async function bump(k, d) {
      if (busy) return;
      busy = true;
      evForm.classList.add("dz-busy");
      const { j } = await api("/event/bump", { student_id: parseInt(document.body.dataset.student, 10), stage: stageSel.value, followed: k, d });
      busy = false;
      evForm.classList.remove("dz-busy");
      if (!done(!!j.ok)) return;
      const list = listEl();
      [...list.querySelectorAll("li")].filter((li) => li.dataset.followed).forEach((li) => li.remove());
      const first = list.firstChild;
      (j.items || []).forEach((it) => list.insertBefore(addLi(list, it), first));
      paintDzTotal();
      const typed = note.value;
      load();
      if (typed.trim() !== here.reason && here.yes + here.no > 0) { note.value = typed; save({ yes: here.yes, no: here.no }); }  // a note typed before the tap
    }
    function recorded(stage) {  // newest first in the list
      const lis = [...listEl().querySelectorAll("li")].filter((li) => li.dataset.followed && li.dataset.stage === stage);
      const sum = (k) => lis.filter((li) => li.dataset.followed === k).reduce((t, li) => t + (parseInt(li.dataset.count || "0", 10) || 0), 0);
      return { yes: sum("yes"), no: sum("no"), reason: (lis.find((li) => li.dataset.reason) || { dataset: {} }).dataset.reason || "" };
    }
    function load() {
      here = recorded(stageSel.value);
      cur = totals();
      note.value = here.reason; note.defaultValue = note.value;
      paint();
    }
    load();
    stageSel.addEventListener("change", load);
    document.addEventListener("live:updated", () => { if (!dirty()) load(); });
    // the note of the chosen part, saved with that part's two counts
    async function save(next) {
      if (busy) return;
      busy = true;
      evForm.classList.add("dz-busy");
      const stage = stageSel.value;
      const { j } = await api("/event/set", { student_id: parseInt(document.body.dataset.student, 10), stage, yes: next.yes, no: next.no, reason: note.value });
      busy = false;
      evForm.classList.remove("dz-busy");
      if (!done(!!j.ok)) return;
      const list = listEl();
      [...list.querySelectorAll("li")].filter((li) => li.dataset.followed && li.dataset.stage === stage).forEach((li) => li.remove());
      (j.items || []).slice().reverse().forEach((it) => list.prepend(addLi(list, it)));
      paintDzTotal();
      load();
    }
    evForm.addEventListener("click", (ev) => {
      const b = ev.target.closest(".dz-add, .dz-undo");
      if (!b || busy) return;
      const k = b.dataset.for, d = b.classList.contains("dz-add") ? 1 : -1;
      if (d === 1 || cur[k] > 0) bump(k, d);
    });
    // the note belongs to the chosen part: saved with that part's own record
    note.addEventListener("change", () => { if (here.yes + here.no > 0 && note.value.trim() !== here.reason) save({ yes: here.yes, no: here.no }); });
    evForm.addEventListener("submit", (ev) => ev.preventDefault());
    // delete a record (two taps); works for any record in the list, also after a live redraw
    document.addEventListener("click", async (ev) => {
      const del = ev.target.closest("#event-list .ev-del");
      if (!del) return;
      const li = del.closest("li");
      if (!del.dataset.arm) {
        del.dataset.arm = "1";
        del.dataset.label = del.textContent;
        del.classList.add("ev-del-armed");
        del.textContent = I18N.tapAgainDel || "Tap again to delete";
        setTimeout(() => {
          if (del.dataset.arm) { del.dataset.arm = ""; del.classList.remove("ev-del-armed"); del.textContent = del.dataset.label; }
        }, 3000);
        return;
      }
      const { j } = await api("/event/delete", { id: parseInt(li.dataset.id, 10) });
      if (j.ok) { li.remove(); paintDzTotal(); if (!dirty()) load(); }
    });
  }

  /* ---------- stage observation page ---------- */

  if (document.body.dataset.page === "stage") {
    const stageName = document.body.dataset.stage;
    const stageKind = document.body.dataset.stageKind || "";

    // Story Time: the response buttons show (highlighted) what this child got on
    // the prompt currently selected; the record list sits at the bottom of the card.
    function currentPrompt() {
      const c = document.querySelector(".prompt-chip.on");
      return c ? c.dataset.idx : "";
    }
    function syncResp(card) {
      const item = card.querySelector(`.obs-item[data-prompt="${currentPrompt()}"]`);
      card.querySelectorAll(".resp-btn").forEach((b) => {
        b.classList.toggle("on", !!item && item.dataset.resp === b.dataset.resp);
      });
    }
    function syncAll() { document.querySelectorAll(".obs-card").forEach(syncResp); }
    function sortLog(card) {
      const log = card.querySelector(".obs-log");
      if (!log) return;
      [...log.children]
        .sort((a, b) => (parseInt(a.dataset.prompt, 10) || 0) - (parseInt(b.dataset.prompt, 10) || 0))
        .forEach((it) => log.appendChild(it));
    }

    document.querySelectorAll(".prompt-chip").forEach((c) => {
      c.addEventListener("click", () => {
        document.querySelectorAll(".prompt-chip").forEach((x) => x.classList.remove("on"));
        c.classList.add("on");
        document.querySelectorAll(".prompt-text").forEach((pt) => {
          pt.classList.toggle("show", pt.dataset.idx === c.dataset.idx);
        });
        syncAll();
      });
    });
    if (stageKind === "prompts") syncAll();
    document.addEventListener("live:updated", () => { if (stageKind === "prompts") syncAll(); });

    function flashInd(card, ok) {
      const ind = card.querySelector(".save-ind");
      if (!ind) return;
      ind.textContent = ok ? tr("saved", "Saved") : tr("saveFailed", "Save failed");
      ind.classList.add("show");
      ind.classList.toggle("err", !ok);
      setTimeout(() => ind.classList.remove("show"), 1400);
    }

    document.addEventListener("click", async (ev) => {
      const rb = ev.target.closest(".resp-btn");
      if (rb) {
        const card = rb.closest(".obs-card");
        const noteInput = card.querySelector(".obs-note");
        const promptChip = document.querySelector(".prompt-chip.on");
        // tapping the highlighted answer again clears it for this prompt
        if (stageKind === "prompts" && rb.classList.contains("on")) {
          const cur = card.querySelector(`.obs-item[data-prompt="${currentPrompt()}"]`);
          if (cur) {
            const { j } = await api("/stage/delete", { id: parseInt(cur.dataset.id, 10) });
            if (j.ok) cur.remove();
            syncResp(card);
            flashInd(card, !!j.ok);
          }
          return;
        }
        const payload = {
          student_id: parseInt(card.dataset.student, 10),
          stage: stageName,
          prompt_index: stageKind === "prompts" && promptChip ? parseInt(promptChip.dataset.idx, 10) : null,
          response: rb.dataset.resp,
          note: noteInput ? noteInput.value.trim() : "",
          teacher_id: teacherId,
        };
        const { j } = await api("/stage/add", payload);
        if (j.ok) {
          const pkey = j.prompt_index ? String(j.prompt_index) : "";
          card.querySelectorAll(".obs-item").forEach((it) => {
            if ((it.dataset.prompt || "") === pkey) it.remove();
          });
          const item = document.createElement("div");
          item.className = "obs-item";
          item.dataset.id = j.id;
          item.dataset.prompt = pkey;
          item.dataset.resp = j.response;
          let html = "";
          if (j.prompt_index) html += '<span class="obs-p">P' + j.prompt_index + "</span>";
          html += '<span class="obs-resp r-' + j.response + '"></span>';
          if (j.note) html += '<span class="obs-note-txt"></span>';
          html += '<span class="by">' + (j.by || "") + " · " + j.time + "</span>";
          html += '<button type="button" class="obs-del" title="Delete">×</button>';
          item.innerHTML = html;
          item.querySelector(".obs-resp").textContent = rb.dataset.label;
          if (j.note) item.querySelector(".obs-note-txt").textContent = j.note;
          card.querySelector(".obs-log").prepend(item);
          sortLog(card);
          syncResp(card);
          if (noteInput) noteInput.value = "";
          flashInd(card, true);
        } else {
          flashInd(card, false);
        }
        return;
      }

      const od = ev.target.closest(".obs-del");
      if (od) {
        const item = od.closest(".obs-item");
        const card = item.closest(".obs-card");
        const { j } = await api("/stage/delete", { id: parseInt(item.dataset.id, 10) });
        if (j.ok) item.remove();
        if (card) syncResp(card);
        return;
      }

      const dopt = ev.target.closest(".dim-opt");
      if (dopt) {
        const card = dopt.closest(".obs-card");
        const row = dopt.closest(".dim-row");
        const was = dopt.classList.contains("on");
        row.querySelectorAll(".dim-opt").forEach((b) => b.classList.remove("on"));
        if (!was) dopt.classList.add("on");
        const { j } = await api("/stage/dim", {
          student_id: parseInt(card.dataset.student, 10),
          stage: card.dataset.stage,
          dim: dopt.dataset.dim,
          value: was ? "" : dopt.dataset.val,
        });
        flashInd(card, !!j.ok);
        return;
      }

      // distraction during a team part: one tap adds or takes back one, saved at once (Classroom Skills)
      const dzb = ev.target.closest(".dzl-btn");
      if (dzb) {
        const line = dzb.closest(".dzl"), card = dzb.closest(".obs-card");
        if (line.dataset.busy) return;
        const cnt = (k) => line.querySelector('[data-count="' + k + '"]');
        const show = (v) => {
          ["yes", "no"].forEach((k) => {
            cnt(k).textContent = v[k];
            line.querySelector('.dz-undo[data-for="' + k + '"]').disabled = v[k] === 0;
          });
        };
        const before = { yes: parseInt(cnt("yes").textContent, 10) || 0, no: parseInt(cnt("no").textContent, 10) || 0 };
        const next = Object.assign({}, before);
        next[dzb.dataset.for] = Math.max(0, next[dzb.dataset.for] + parseInt(dzb.dataset.d, 10));
        line.dataset.busy = "1";
        show(next);
        // the counters are the child's total for the whole session; the tap is recorded under this part
        const { j } = await api("/event/bump", { student_id: parseInt(line.dataset.student, 10), stage: line.dataset.stage, followed: dzb.dataset.for, d: parseInt(dzb.dataset.d, 10) });
        delete line.dataset.busy;
        show(j.ok && j.totals ? j.totals : before);
        flashInd(card, !!j.ok);
        return;
      }

      const sp = ev.target.closest(".sep-pill");
      if (sp) {
        const card = sp.closest(".single-card");
        const was = sp.classList.contains("on");
        card.querySelectorAll(".sep-pill").forEach((p) => p.classList.remove("on"));
        if (!was) sp.classList.add("on");
        const { j } = await api("/stage/single", {
          student_id: parseInt(card.dataset.student, 10),
          stage: card.dataset.stage,
          response: was ? "" : sp.dataset.resp,
          teacher_id: teacherId,
        });
        flashInd(card, !!j.ok);
        return;
      }
    });

    document.addEventListener(
      "blur",
      async (ev) => {
        if (ev.target && ev.target.classList && ev.target.classList.contains("sep-note")) {
          const card = ev.target.closest(".obs-card");  // separation cards and the rating cards of every other part
          if (!card) return;
          const { j } = await api("/stage/single", {
            student_id: parseInt(card.dataset.student, 10),
            stage: card.dataset.stage,
            note: ev.target.value,
            teacher_id: teacherId,
          });
          if (j.ok) ev.target.defaultValue = ev.target.value;
          flashInd(card, !!j.ok);
        }
      },
      true
    );
  }

  /* ---------- review page ---------- */

  if (document.body.dataset.page === "review") {
    document.addEventListener("click", async (ev) => {
      const btn = ev.target.closest(".review-btn");
      if (!btn) return;
      const row = btn.closest(".mx-row");
      const confirmed = btn.classList.contains("btn-ghost");
      if (confirmed) {
        // two-tap confirmation instead of a native dialog (blocked on some iPads)
        if (!btn.dataset.arm) {
          btn.dataset.arm = "1";
          btn.classList.add("btn-armed");
          btn.textContent = I18N.tapAgain || "Tap again to undo";
          setTimeout(() => {
            if (btn.dataset.arm) {
              btn.dataset.arm = "";
              btn.classList.remove("btn-armed");
              btn.textContent = I18N.unconfirm || "Undo";
            }
          }, 3000);
          return;
        }
        btn.dataset.arm = "";
        btn.classList.remove("btn-armed");
      }
      const { j } = await api("/review/toggle", {
        student_id: parseInt(row.dataset.student, 10),
        teacher_id: teacherId,
      });
      if (!j.ok) return;
      const meta = row.querySelector(".review-meta");
      const chip = row.querySelector(".status-chip");
      if (j.confirmed) {
        btn.classList.add("btn-ghost");
        btn.textContent = I18N.unconfirm || "Undo";
        meta.textContent = (j.by || "") + " · " + j.time;
        if (chip) {
          chip.className = "status-chip stc-reviewed";
          chip.textContent = I18N.stReviewed || "Reviewed";
        }
      } else {
        btn.classList.remove("btn-ghost");
        btn.textContent = I18N.confirmReview || "Confirm";
        meta.textContent = "";
        if (chip) {
          chip.className = "status-chip stc-in_progress";
          chip.textContent = I18N.stInProgress || "In progress";
        }
      }
    });
  }

  /* ---------- review page: admin batch archive ---------- */

  const batchBtn = document.getElementById("batch-archive");
  if (batchBtn) {
    // The archive runs on the server by itself; this page only starts it and then follows its progress,
    // so a long session cannot time out and leaving or reloading the page does not stop it.
    const url = "/report/batch/" + batchBtn.dataset.session;
    const getJson = async (u, opt) => {
      try { const r = await fetch(u, opt); let j = {}; try { j = await r.json(); } catch (e) { /* ignore */ } return { r, j }; }
      catch (e) { return { r: { status: "network" }, j: {} }; }
    };
    const busy = (j) => {
      batchBtn.disabled = true;
      batchBtn.textContent = batchBtn.dataset.busy + (j && j.total ? " " + (j.done || 0) + " / " + j.total : "");
    };
    const idle = () => { batchBtn.disabled = false; batchBtn.textContent = batchBtn.dataset.label; };
    let misses = 0;
    const follow = async (announce) => {
      const { j } = await getJson(url + "/status");
      if (!j.ok) {  // a hiccup on the way: the archive itself keeps going, so keep asking
        if (++misses > 40) { idle(); return; }
        setTimeout(() => follow(announce), 4000);
        return;
      }
      misses = 0;
      if (j.state === "running") { busy(j); setTimeout(() => follow(true), 3000); return; }
      idle();
      if (!announce) return;
      if (j.state === "done") {
        alert("PDF x" + j.pdf_count + (j.skipped ? " (skipped " + j.skipped + ")" : "") + " + " + j.csv_name);
        location.reload();
      } else if (j.state === "failed") {
        alert("Archive failed: " + (j.error || ""));
      }
    };
    batchBtn.addEventListener("click", async () => {
      busy();
      const { r, j } = await getJson(url, { method: "POST" });
      if (j.ok) follow(true);
      else { idle(); alert("Archive failed: " + (j.error || r.status)); }
    });
    follow(false);  // an archive that is already running shows its progress when the page opens
  }

  /* ---------- report page: comparison cohort selector ---------- */

  const cmpSel = document.getElementById("cmp-select");
  if (cmpSel) {
    const from = document.getElementById("cmp-from");
    const to = document.getElementById("cmp-to");
    const go = () => {
      const v = cmpSel.value;
      const rlang = new URLSearchParams(location.search).get("rlang");
      let url = location.pathname + "?cmp=" + v;
      if (v === "range") {
        if (!from.value || !to.value) return;
        url += "&from=" + from.value + "&to=" + to.value;
      }
      if (rlang) url += "&rlang=" + rlang;
      location.href = url;
    };
    cmpSel.addEventListener("change", () => {
      const r = cmpSel.value === "range";
      from.style.display = to.style.display = r ? "inline-block" : "none";
      if (!r) go();
    });
    [from, to].forEach((el) => {
      if (el) el.addEventListener("change", () => { if (from.value && to.value) go(); });
    });
  }

  /* ---------- student page: deep link to a question ---------- */

  if (document.body.dataset.page === "student" && location.hash) {
    const sec = document.querySelector('.code-section[data-code="' + location.hash.slice(1) + '"]');
    if (sec) setTimeout(() => sec.scrollIntoView({ block: "start" }), 60);
  }

  /* ---------- student page: finish this child before leaving ----------
     Once something is recorded for the child, every task needs a score and every task below full marks
     needs a comment. Leaving earlier needs the admin code (the server keeps the same rule, app/leave.py). */

  const leaveModal = document.getElementById("leave-modal");
  if (document.body.dataset.page === "student" && document.body.dataset.leaveLock && leaveModal) {
    const list = document.getElementById("leave-list"), form = document.getElementById("leave-code-form");
    const err = document.getElementById("leave-err");
    let pending = null, freed = false;
    const owed = () => {
      const out = []; let started = false;
      document.querySelectorAll(".record-main .qcard").forEach((card) => {
        const s = cardState(card), note = (s.note || "").trim();
        const status = s.status || card.dataset.status || "";
        let acad = s.academic;
        const cs = card.querySelector(".count-score");
        if ((acad === null || acad === undefined) && cs && cs.dataset.score !== "" && cs.dataset.score !== undefined) acad = parseInt(cs.dataset.score, 10);
        if (status || note) started = true;
        if (!status && !note) out.push([card.dataset.code, "score"]);
        else if (!note && !(status === "scored" && acad === 2)) out.push([card.dataset.code, "note"]);
      });
      return started ? out : [];
    };
    const open = (items, href) => {
      pending = href || null;
      list.innerHTML = "";
      items.forEach(([code, kind]) => {
        const li = document.createElement("li"), b = document.createElement("button");
        b.type = "button"; b.className = "leave-item"; b.dataset.code = code;
        b.innerHTML = "<b></b> <span></span>";
        b.firstChild.textContent = code; b.lastChild.textContent = leaveModal.dataset[kind];
        b.classList.add("leave-" + kind);
        li.appendChild(b); list.appendChild(li);
      });
      err.textContent = ""; form.code.value = "";
      leaveModal.hidden = false;
    };
    const close = () => { leaveModal.hidden = true; pending = null; };
    document.addEventListener("click", (ev) => {
      if (freed) return;
      const a = ev.target.closest("a[href]");
      if (!a || a.target === "_blank") return;
      const href = a.getAttribute("href") || "";
      if (href.startsWith("#") || href.startsWith("/lang/") || href.startsWith("/impersonate/") || href.startsWith("javascript:")) return;  // an admin can always switch back
      ev.preventDefault(); ev.stopPropagation();
      const go = a.href;
      // what was just typed or tapped reaches the server first: the server checks the same rule on the next page
      flushSaves().then(() => {
        const items = owed();
        if (items.length) open(items, go); else { freed = true; location.href = go; }
      });
    }, true);
    leaveModal.addEventListener("click", (ev) => {
      const it = ev.target.closest(".leave-item");
      if (it || ev.target.closest(".leave-back") || ev.target === leaveModal) {
        close();
        if (it) {
          const sec = document.querySelector('.code-section[data-code="' + it.dataset.code + '"]');
          if (sec) sec.scrollIntoView({ behavior: "smooth", block: "start" });
          const ta = sec && it.classList.contains("leave-note") ? sec.querySelector(".note-ta") : null;
          if (ta) setTimeout(() => ta.focus({ preventScroll: true }), 350);
        }
      }
    });
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      err.textContent = "";
      const { status, j } = await api("/leave/unlock", { student_id: parseInt(document.body.dataset.student, 10), code: form.code.value });
      if (j && j.ok) {
        freed = true;
        const go = pending;
        leaveModal.hidden = true;
        if (go) location.href = go;
        return;
      }
      err.textContent = status === 403 && j && j.error === "bad_code" ? (j.unset ? leaveModal.dataset.unset : leaveModal.dataset.bad) : leaveModal.dataset.failed;
      form.code.select();
    });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !leaveModal.hidden) close(); });
    if (new URLSearchParams(location.search).get("stay")) {  // sent back here by the server
      history.replaceState(null, "", location.pathname + location.hash);
      const items = owed();
      if (items.length) open(items, null);
    }
  }

  /* ---------- roster drawer (student page, narrow screens) ---------- */

  const rosterToggle = document.querySelector(".roster-toggle");
  if (rosterToggle) {
    rosterToggle.addEventListener("click", () => document.body.classList.toggle("roster-open"));
    const backdrop = document.querySelector(".roster-backdrop");
    if (backdrop) backdrop.addEventListener("click", () => document.body.classList.remove("roster-open"));
  }

  /* ---------- report page ---------- */

  const printBtn = document.getElementById("print-btn");
  if (printBtn) printBtn.addEventListener("click", () => window.print());

  // Teacher's View: English box -> EN report/PDF, Chinese box -> 中文 report/PDF
  const sumEn = document.getElementById("summary-text");
  const sumZh = document.getElementById("summary-text-zh");
  const sumMeta = document.getElementById("summary-meta");
  const sumSaved = { en: sumEn ? sumEn.value : "", zh: sumZh ? sumZh.value : "" };
  const sumDirty = () =>
    !!sumEn && (sumEn.value !== sumSaved.en || (!!sumZh && sumZh.value !== sumSaved.zh));
  const studentId = () => parseInt(document.body.dataset.student, 10);

  function aiAlert(btn, err) {
    if (err === "not_configured") alert(btn.dataset.notconf);
    else if (err === "billing_error") alert(btn.dataset.billing);
    else alert(btn.dataset.failed + (err || ""));
  }

  async function saveSummary() {
    const body = { student_id: studentId(), text: sumEn.value };
    if (sumZh) body.text_zh = sumZh.value;
    const { j } = await api("/summary/save", body);
    if (!j.ok) return false;
    sumSaved.en = sumEn.value;
    if (sumZh) sumSaved.zh = sumZh.value;
    if (sumMeta) sumMeta.textContent = (j.by || "") + " · " + j.time;
    // keep the print block (what Print / PDF shows) in step with the saved text
    const print = document.querySelector(".rp-summary-print");
    if (print) {
      const v = print.dataset.rlang === "zh" && sumZh ? sumZh.value : sumEn.value;
      print.textContent = v.trim() ? v : print.dataset.auto || "";
    }
    return true;
  }

  /* ---------- report: parent wording of the teachers' notes (AI) ---------- */
  const ainBar = document.getElementById("ain-bar");
  if (ainBar) {
    const msg = document.getElementById("ain-msg"), gen = document.getElementById("ain-gen");
    const write = async (keys, btn) => {
      if (btn) btn.disabled = true;
      msg.textContent = ainBar.dataset.working; msg.classList.remove("err");
      const body = { student_id: studentId() };
      if (keys) body.keys = keys;
      const { j } = await api("/ainotes/generate", body);
      if (j && j.ok) { location.reload(); return; }
      msg.textContent = ainBar.dataset.failed + (j && j.error ? " (" + j.error + ")" : ""); msg.classList.add("err");
      if (btn) btn.disabled = false;
    };
    if (gen) gen.addEventListener("click", () => write(null, gen));
    document.addEventListener("click", (ev) => {
      const redo = ev.target.closest(".ain-redo");
      if (redo) { write([redo.closest(".ain").dataset.key], redo); return; }
      const ed = ev.target.closest(".ain-edit");
      if (!ed) return;
      const box = ed.closest(".ain"), span = box.querySelector(".ain-text");
      if (box.querySelector("textarea")) return;
      const ta = document.createElement("textarea"), ok = document.createElement("button"), no = document.createElement("button");
      ta.className = "ain-ta"; ta.rows = 2;
      ta.value = box.classList.contains("ain-ok") && !span.classList.contains("muted") ? span.textContent : "";
      ok.type = no.type = "button"; ok.className = "btn btn-sm"; no.className = "btn btn-ghost btn-sm";
      ok.textContent = I18N.ainSave || "Save"; no.textContent = I18N.ainCancel || "Cancel";
      span.hidden = true; box.append(ta, ok, no); ta.focus();
      no.addEventListener("click", () => { ta.remove(); ok.remove(); no.remove(); span.hidden = false; });
      ok.addEventListener("click", async () => {
        ok.disabled = true;
        const { j } = await api("/ainotes/save", { student_id: studentId(), key: box.dataset.key, lang: ainBar.dataset.rlang, text: ta.value });
        if (j && j.ok) location.reload(); else { ok.disabled = false; msg.textContent = ainBar.dataset.failed; msg.classList.add("err"); }
      });
    });
  }

  const aiBtn = document.getElementById("summary-ai");
  if (aiBtn && sumEn) {
    aiBtn.addEventListener("click", async () => {
      aiBtn.disabled = true;
      aiBtn.textContent = aiBtn.dataset.busy;
      const { j } = await api("/summary/ai", { student_id: studentId(), draft: sumEn.value });
      aiBtn.disabled = false;
      aiBtn.textContent = aiBtn.dataset.label;
      if (!j.ok) return aiAlert(aiBtn, j.error);
      sumEn.value = j.text;
      if (sumZh && j.text_zh) sumZh.value = j.text_zh;
      if (sumMeta) sumMeta.textContent = aiBtn.dataset.done;
      if (j.zh_error) alert(aiBtn.dataset.zhfailed + j.zh_error);
    });
  }

  const trBtn = document.getElementById("summary-translate");
  if (trBtn && sumEn && sumZh) {
    trBtn.addEventListener("click", async () => {
      if (!sumEn.value.trim()) return alert(trBtn.dataset.need);
      trBtn.disabled = true;
      trBtn.textContent = trBtn.dataset.busy;
      const { j } = await api("/summary/translate", { student_id: studentId(), text: sumEn.value });
      trBtn.disabled = false;
      trBtn.textContent = trBtn.dataset.label;
      if (!j.ok) return aiAlert(trBtn, j.error);
      sumZh.value = j.text_zh;
      if (sumMeta) sumMeta.textContent = trBtn.dataset.done;
    });
  }

  document.querySelectorAll(".pdf-btn").forEach((pdfBtn) => {
    pdfBtn.addEventListener("click", async () => {
      pdfBtn.disabled = true;
      pdfBtn.textContent = pdfBtn.dataset.busy;
      // The PDF is rendered from the saved comment, so save pending edits first.
      if (sumDirty() && !(await saveSummary())) {
        pdfBtn.disabled = false;
        pdfBtn.textContent = pdfBtn.dataset.label;
        const list = document.getElementById("pdf-list");
        alert((list ? list.dataset.failed : "PDF failed: ") + "summary_not_saved");
        return;
      }
      const sid = document.body.dataset.student;
      const r = await fetch(
        "/report/" + sid + "/pdf?rlang=" + (pdfBtn.dataset.rlang || "en"),
        { method: "POST" }
      );
      let j = {};
      try { j = await r.json(); } catch (e) { /* ignore */ }
      pdfBtn.disabled = false;
      pdfBtn.textContent = pdfBtn.dataset.label;
      const list = document.getElementById("pdf-list");
      if (j.ok && list) {
        const none = document.getElementById("pdf-none");
        if (none) none.remove();
        const li = document.createElement("li");
        const a = document.createElement("a");
        a.href = "/report/pdf/" + j.id;
        a.target = "_blank";
        a.textContent = j.filename;
        const span = document.createElement("span");
        span.className = "by";
        span.textContent = j.size_kb + " KB · " + (j.by || "") + " · " + j.time;
        li.appendChild(a);
        li.appendChild(document.createTextNode(" "));
        li.appendChild(span);
        list.prepend(li);
      }
      if (j.ok) {
        // save the new PDF straight to this device
        const dl = document.createElement("a");
        dl.href = "/report/pdf/" + j.id + "?dl=1";
        dl.download = j.filename;
        dl.style.display = "none";
        document.body.appendChild(dl);
        dl.click();
        dl.remove();
      } else if (!j.ok) {
        alert((list ? list.dataset.failed : "PDF failed: ") + (j.error || r.status));
      }
    });
  });

  const sumSave = document.getElementById("summary-save");
  if (sumSave && sumEn) sumSave.addEventListener("click", saveSummary);

  /* ---------- header account switcher (admins) ---------- */

  const chipBtn = document.getElementById("user-chip");
  if (chipBtn) {
    const panel = document.getElementById("user-menu-panel");
    let loaded = false;
    chipBtn.addEventListener("click", async () => {
      panel.classList.toggle("open");
      if (loaded || !panel.classList.contains("open")) return;
      const r = await fetch("/api/teachers/switchable");
      let j = {};
      try { j = await r.json(); } catch (e) { /* ignore */ }
      if (!j.ok) return;
      panel.innerHTML = "";
      const head = document.createElement("div");
      head.className = "user-menu-head";
      head.textContent = panel.dataset.head || "Switch account";
      panel.appendChild(head);
      j.teachers.forEach((te) => {
        const f = document.createElement("form");
        f.method = "post";
        f.action = "/switch/" + te.id;
        const b = document.createElement("button");
        b.type = "submit";
        b.className = "user-menu-item";
        b.textContent = te.name;
        if (te.role === "admin") {
          const r2 = document.createElement("span");
          r2.className = "user-menu-role";
          r2.textContent = "admin";
          b.appendChild(r2);
        }
        f.appendChild(b);
        panel.appendChild(f);
      });
      loaded = true;
    });
    document.addEventListener("click", (e) => {
      if (!e.target.closest(".user-menu")) panel.classList.remove("open");
    });
  }

  /* ---------- grouping board ---------- */

  const gbBoard = document.querySelector(".gb-board");
  if (gbBoard) {
    let sel = null;
    let drag = null;

    function setSelected(chip) {
      document.querySelectorAll(".gb-chip.sel").forEach((c) => c.classList.remove("sel"));
      sel = chip || null;
      document.body.classList.toggle("gb-selecting", !!sel);
      if (chip) chip.classList.add("sel");
    }

    function updateCounts() {
      document.querySelectorAll(".gb-col[data-group]").forEach((c) => {
        const cnt = c.querySelector(".gb-count");
        if (cnt) cnt.textContent = c.querySelectorAll(".gb-chip").length;
        // which grades the group holds (a group may hold several: each child gets the task cards of their own grade)
        const tag = c.querySelector(".gb-grade");
        if (tag) {
          const grades = [...new Set([...c.querySelectorAll(".gb-chip .lv-badge")].map((b) => b.textContent.trim()))];
          tag.className = "gb-grade";
          tag.textContent = "";
          grades.sort().forEach((g) => {
            const b = document.createElement("span");
            b.className = "lv-badge lv-" + g;
            b.textContent = g;
            tag.appendChild(b);
          });
        }
      });
    }
    updateCounts();

    function refreshBanner() {
      const pool = document.querySelector('.gb-col[data-group=""]');
      const remaining = pool ? pool.querySelectorAll(".gb-chip").length : 0;
      const hasGroups = document.querySelectorAll('.gb-col[data-group]:not([data-group=""])').length > 0;
      const total = document.querySelectorAll(".gb-chip").length;
      const banner = document.getElementById("gb-banner");
      if (!banner) return;
      const ok = total > 0 && hasGroups && remaining === 0;
      banner.classList.toggle("ok", ok);
      const txt = banner.querySelector(".gb-banner-text");
      if (txt) {
        if (ok) txt.textContent = I18N.gbDone || "Grouping complete.";
        else if (!hasGroups) txt.textContent = I18N.gbNeedGroup || "Create a group first.";
        else txt.textContent = remaining + " " + (I18N.gbNotDone || "students not grouped yet.");
      }
      const start = banner.querySelector(".gb-start");
      if (start) start.classList.toggle("disabled", !ok);
    }

    let moving = 0;  // moves on their way to the server: the board is not redrawn under them
    async function moveChip(chip, col) {
      const fromList = chip.closest(".gb-list");
      const toList = col.querySelector(".gb-list");
      if (!toList || fromList === toList) return;
      toList.appendChild(chip);
      updateCounts();
      refreshBanner();
      const gid = col.dataset.group;
      moving++;
      const { j } = await api("/student/group", {
        student_id: parseInt(chip.dataset.student, 10),
        group_id: gid ? parseInt(gid, 10) : null,
      }).finally(() => { moving--; });
      if (!j.ok) {
        fromList.appendChild(chip);
        updateCounts();
        refreshBanner();
        if (j.message) alert(j.message);
      }
    }

    gbBoard.addEventListener("click", (ev) => {
      if (ev.target.closest(".gb-handle") || ev.target.closest("select") ||
          ev.target.closest("button") || ev.target.closest("input")) return;
      const chip = ev.target.closest(".gb-chip");
      if (chip) {
        setSelected(chip === sel ? null : chip);
        return;
      }
      const col = ev.target.closest(".gb-col[data-group]");
      if (col && sel) {
        const c = sel;
        setSelected(null);
        moveChip(c, col);
      }
    });

    gbBoard.addEventListener("pointerdown", (ev) => {
      const handle = ev.target.closest(".gb-handle");
      if (!handle) return;
      const chip = handle.closest(".gb-chip");
      drag = { chip, moved: false, ghost: null };
      handle.setPointerCapture(ev.pointerId);
      ev.preventDefault();
    });

    gbBoard.addEventListener("pointermove", (ev) => {
      if (!drag) return;
      if (!drag.moved) {
        drag.moved = true;
        const g = drag.chip.cloneNode(true);
        g.classList.add("gb-ghost");
        g.style.width = drag.chip.offsetWidth + "px";
        document.body.appendChild(g);
        drag.ghost = g;
        drag.chip.classList.add("gb-dragging");
        setSelected(null);
      }
      drag.ghost.style.left = ev.clientX - 60 + "px";
      drag.ghost.style.top = ev.clientY - 20 + "px";
      document.querySelectorAll(".gb-col").forEach((c) => c.classList.remove("gb-over"));
      const el = document.elementFromPoint(ev.clientX, ev.clientY);
      const col = el && el.closest ? el.closest(".gb-col[data-group]") : null;
      if (col) col.classList.add("gb-over");
    });

    gbBoard.addEventListener("pointerup", (ev) => {
      if (!drag) return;
      const d = drag;
      drag = null;
      if (d.ghost) d.ghost.remove();
      d.chip.classList.remove("gb-dragging");
      document.querySelectorAll(".gb-col.gb-over").forEach((c) => c.classList.remove("gb-over"));
      if (d.moved) {
        const el = document.elementFromPoint(ev.clientX, ev.clientY);
        const col = el && el.closest ? el.closest(".gb-col[data-group]") : null;
        if (col) moveChip(d.chip, col);
      }
    });

    // Another admin's changes (or a child's grade changed elsewhere) show up by themselves.
    const boardSig = (b) => [...b.querySelectorAll(".gb-col[data-group]")].map((c) => {
      const tsel = c.querySelector(".gb-teacher");
      const name = c.querySelector(".gb-col-name");
      const kids = [...c.querySelectorAll(".gb-chip")].map((k) => k.dataset.student + (k.querySelector(".lv-badge") || {}).textContent).sort();
      const gn = c.querySelector(".grp-name");
      return c.dataset.group + ":" + (tsel ? tsel.value : "") + ":" + (gn ? gn.dataset.name : name ? name.firstChild.textContent.trim() : "") + ":" + kids.join(",");
    }).join("|");
    document.addEventListener("live:doc", (e) => {
      const nb = e.detail.doc.querySelector(".gb-board");
      if (!nb || boardSig(nb) === boardSig(gbBoard)) return;
      const a = document.activeElement;
      if (drag || sel || moving > 0 || (a && a.matches("select, .grp-edit") && gbBoard.contains(a))) {
        if (window.__liveRefresh) window.__liveRefresh(1500);
        return;
      }
      const left = gbBoard.scrollLeft;
      const pool = gbBoard.querySelector(".gb-pool .gb-list");
      const poolTop = pool ? pool.scrollTop : 0;
      gbBoard.querySelectorAll(".gb-col[data-group]").forEach((c) => c.remove());
      const add = gbBoard.querySelector(".gb-add");
      nb.querySelectorAll(".gb-col[data-group]").forEach((c) => gbBoard.insertBefore(document.importNode(c, true), add));
      gbBoard.scrollLeft = left;
      const pool2 = gbBoard.querySelector(".gb-pool .gb-list");
      if (pool2) pool2.scrollTop = poolTop;
      updateCounts();
      refreshBanner();
      paintPresence();
    });

    // Who has a scoring page open, and whether it already shows these groups.
    let presence = null;
    function paintPresence() {
      if (!presence) return;
      const line = document.getElementById("gb-presence");
      if (line) {
        line.hidden = false;
        line.dataset.state = !presence.n ? "none" : presence.ok === presence.n ? "ok" : "wait";
        line.querySelector(".gb-presence-text").textContent = presence.summary;
      }
      gbBoard.querySelectorAll('.gb-col[data-group]:not([data-group=""])').forEach((c) => {
        const box = c.querySelector(".gb-pres");
        const tsel = c.querySelector(".gb-teacher");
        if (!box || !tsel) return;
        const d = tsel.value ? presence.teachers[tsel.value] : null;
        box.dataset.state = !tsel.value ? "" : d ? (d.ok ? "on" : "wait") : "off";
        box.textContent = !tsel.value ? "" : d ? d.text : presence.offline;
      });
    }
    async function loadPresence() {
      if (document.hidden) return;
      try {
        const r = await fetch("/admin/sessions/" + document.body.dataset.session + "/presence", { credentials: "same-origin" });
        if (r.ok) { presence = await r.json(); paintPresence(); }
      } catch (e) { /* next round */ }
    }
    loadPresence();
    setInterval(loadPresence, 8000);
    document.addEventListener("live:updated", () => setTimeout(loadPresence, 1200));
    gbBoard.addEventListener("change", (e) => { if (e.target.closest(".gb-teacher")) paintPresence(); });

    const rndBtn = document.getElementById("gb-random");
    if (rndBtn) {
      rndBtn.addEventListener("click", async () => {
        const hasGroups = document.querySelectorAll('.gb-col[data-group]:not([data-group=""])').length > 0;
        if (!hasGroups) { alert(I18N.gbNeedGroup || "Create a group first."); return; }
        if (!confirm(I18N.gbConfirmRandom || "Randomly re-assign all students?")) return;
        const sid = parseInt(document.body.dataset.session, 10);
        const { j } = await api("/groups/randomize", { session_id: sid });
        if (j.ok) location.href = "/admin/sessions/" + sid + "/grouping" + (j.message ? "?msg=" + encodeURIComponent(j.message) : "");
        else if (j.message) alert(j.message);
      });
    }
  }

  /* ---------- admin selects ---------- */

  document.querySelectorAll(".student-group").forEach((sel) => {
    sel.dataset.prev = sel.value;
    sel.addEventListener("change", async () => {
      const { j } = await api("/student/group", {
        student_id: parseInt(sel.dataset.student, 10),
        group_id: sel.value || null,
      });
      if (j.ok) sel.dataset.prev = sel.value;
      else { sel.value = sel.dataset.prev; if (j.message) alert(j.message); }
      sel.style.outline = j.ok ? "2px solid #2e7d32" : "2px solid #b3261e";
      setTimeout(() => (sel.style.outline = ""), 900);
    });
  });

  document.querySelectorAll(".student-email").forEach((inp) => {
    inp.addEventListener("change", async () => {
      const { j } = await api("/student/email", {
        student_id: parseInt(inp.dataset.student, 10),
        email: inp.value,
      });
      if (j.ok) {
        inp.value = j.email;
        inp.classList.toggle("em-missing", !j.email);
        inp.title = "";
      } else {
        inp.title = j.error || "";
        if (j.error) alert(j.error);
      }
      inp.style.outline = j.ok ? "2px solid #2e7d32" : "2px solid #b3261e";
      setTimeout(() => (inp.style.outline = ""), 900);
    });
  });

  document.querySelectorAll(".student-level").forEach((sel) => {
    sel.addEventListener("change", async () => {
      if (!sel.value) return;
      const { j } = await api("/student/level", {
        student_id: parseInt(sel.dataset.student, 10),
        level: sel.value,
      });
      if (j.ok) sel.classList.remove("lv-missing");
      if (j.ok && j.ungrouped) {  // the child's old group belongs to another grade
        const gsel = sel.closest("tr") && sel.closest("tr").querySelector(".student-group");
        if (gsel) { gsel.value = ""; gsel.dataset.prev = ""; }
      }
      sel.style.outline = j.ok ? "2px solid #2e7d32" : "2px solid #b3261e";
      setTimeout(() => (sel.style.outline = ""), 900);
    });
  });

  document.addEventListener("change", async (ev) => {
    const sel = ev.target.closest && ev.target.closest(".group-teacher");
    if (!sel) return;
    const { j } = await api("/group/teacher", {
      group_id: parseInt(sel.dataset.group, 10),
      teacher_id: sel.value || null,
    });
    sel.style.outline = j.ok ? "2px solid #2e7d32" : "2px solid #b3261e";
    setTimeout(() => (sel.style.outline = ""), 900);
    if (j.ok && j.name) showGroupName(sel.dataset.group, j.name);
  });

  // A group's name everywhere on the page: its heading and the group pickers in the student table.
  function showGroupName(gid, name) {
    document.querySelectorAll('.grp-name[data-group="' + gid + '"]').forEach((el) => {
      el.dataset.name = name;
      if (!el.querySelector("input")) el.textContent = name;
    });
    document.querySelectorAll('select.student-group option[value="' + gid + '"]').forEach((o) => (o.textContent = name));
  }

  // Tap a group's name to change it: Enter or tapping elsewhere saves, Esc puts the old name back.
  function editGroupName(el) {
    if (el.querySelector("input")) return;
    const old = el.dataset.name;
    const inp = document.createElement("input");
    inp.type = "text";
    inp.className = "grp-edit";
    inp.maxLength = 80;
    inp.value = old;
    el.textContent = "";
    el.appendChild(inp);
    inp.focus();
    inp.select();
    let done = false;
    const finish = async (save) => {
      if (done) return;
      done = true;
      const name = inp.value.replace(/\s+/g, " ").trim();
      el.textContent = old;
      if (!save || !name || name === old) return;
      const { j } = await api("/group/rename", { group_id: parseInt(el.dataset.group, 10), name });
      if (j.ok) showGroupName(el.dataset.group, j.name);
      else if (j.error === "taken") alert(I18N.grpTaken || "Name already used");
      el.style.outline = j.ok ? "2px solid #2e7d32" : "2px solid #b3261e";
      setTimeout(() => (el.style.outline = ""), 900);
    };
    inp.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); finish(true); }
      else if (e.key === "Escape") { e.preventDefault(); finish(false); }
    });
    inp.addEventListener("blur", () => finish(true));
    ["click", "pointerdown", "mousedown", "touchstart"].forEach((t) => inp.addEventListener(t, (e) => e.stopPropagation()));
  }
  document.addEventListener("click", (e) => {
    const el = e.target.closest && e.target.closest(".grp-name");
    if (el && e.target === el) editGroupName(el);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.classList && e.target.classList.contains("grp-name")) { e.preventDefault(); editGroupName(e.target); }
  });
})();


// Question pictures: tap to view full screen (e.g. to show the child on the iPad).
(function () {
  let box = null;
  function close() { if (box) { box.remove(); box = null; } }
  document.addEventListener("click", (e) => {
    const b = e.target.closest(".qmedia-img");
    if (!b) return;
    e.preventDefault();
    close();
    box = document.createElement("div");
    box.className = "lightbox";
    const img = document.createElement("img");
    img.src = b.dataset.full;
    img.alt = b.querySelector("img")?.alt || "";
    const x = document.createElement("button");
    x.type = "button";
    x.className = "lightbox-x";
    x.setAttribute("aria-label", "Close");
    x.textContent = "×";
    box.append(img, x);
    if (b.dataset.caption) {
      const cap = document.createElement("div");
      cap.className = "lightbox-cap";
      cap.textContent = b.dataset.caption;
      box.appendChild(cap);
    }
    box.addEventListener("click", close);
    document.body.appendChild(box);
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
})();


// Live updates: other teachers' saves appear without reloading.
// The server streams "session X changed" (SSE); the page then re-reads itself and
// swaps only the parts that changed. A part you are working in (focused, typed
// into, or touched in the last few seconds) is left alone and retried later.
// If the stream is unavailable, it falls back to checking every 10 seconds.
// When the groups change (a child joins or leaves this page, a group gets another
// teacher), swapping parts is not enough: the page reloads itself once the user is
// not typing, and says what changed. Each page also checks in every 20 s so the
// grouping board can show who is online.
(function () {
  const sid = document.body.dataset.liveSession;
  if (!sid || !window.fetch || !window.DOMParser) return;
  const I18N = window.I18N || {};
  const tr = (k, fb) => I18N[k] || fb;
  const BUSY_MS = 4000;

  const hash = window.__liveHash;
  const sel = (key) => `[data-live-key="${window.CSS && CSS.escape ? CSS.escape(key) : key}"]`;

  // remember where the user is working
  let lastAct = 0;
  ["pointerdown", "input", "keydown"].forEach((t) =>
    document.addEventListener(t, (e) => {
      lastAct = Date.now();
      const u = e.target && e.target.closest && e.target.closest("[data-live-key]");
      if (u) u.dataset.liveTouched = String(Date.now());
    }, true));
  function busy(el) {
    const a = document.activeElement;
    if (a && a !== document.body && el.contains(a) && a.matches("input, textarea, select")) return true;
    if (Date.now() - (parseInt(el.dataset.liveTouched || "0", 10)) < BUSY_MS) return true;
    for (const f of el.querySelectorAll("input:not([type=hidden]):not([type=checkbox]):not([type=radio]), textarea")) {
      if (f.value !== f.defaultValue) return true;
    }
    return false;
  }

  // status badge
  const badge = document.createElement("div");
  badge.className = "live-badge";
  badge.innerHTML = '<span class="live-dot"></span><span class="live-txt"></span>';
  document.body.appendChild(badge);
  let lastSync = Date.now(), mode = "connecting";
  function paint() {
    badge.dataset.mode = mode;
    const s = Math.round((Date.now() - lastSync) / 1000);
    const ago = s < 5 ? tr("liveJustNow", "just now") : tr("liveAgo", "{n}s ago").replace("{n}", s < 60 ? s : Math.round(s / 60) + "m");
    const label = mode === "live" ? tr("liveOn", "Live") : mode === "poll" ? tr("livePoll", "Auto-check (10 s)") : tr("liveOff", "Offline");
    badge.querySelector(".live-txt").textContent = mode === "connecting" ? tr("liveConnecting", "Connecting…") : `${label} · ${ago}`;
  }
  setInterval(paint, 5000);

  // ---- a notice bar: "groups were updated" (before the reload) and what changed (after it) ----
  let bar = null;
  function showBar(title, lines, btnText, onBtn) {
    if (!bar) { bar = document.createElement("div"); bar.className = "live-bar"; document.body.appendChild(bar); }
    bar.textContent = "";
    const txt = document.createElement("div");
    txt.className = "live-bar-txt";
    const b = document.createElement("b");
    b.textContent = title;
    txt.appendChild(b);
    (lines || []).forEach((l) => { const d = document.createElement("div"); d.textContent = l; txt.appendChild(d); });
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-sm";
    btn.textContent = btnText;
    btn.addEventListener("click", onBtn);
    bar.append(txt, btn);
  }
  function hideBar() { if (bar) { bar.remove(); bar = null; } }
  const store = { get(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } },
                  set(k, v) { try { sessionStorage.setItem(k, v); } catch (e) { /* private mode */ } },
                  del(k) { try { sessionStorage.removeItem(k); } catch (e) { /* ignore */ } } };
  try {
    const n = JSON.parse(store.get("mi_notice") || "null");
    store.del("mi_notice");
    if (n && Date.now() - n.at < 60000) setTimeout(() => notice(n.lines), 0);
  } catch (e) { /* ignore */ }

  // ---- the page's structure changed: reload when the user is not in the middle of something ----
  const structOf = window.__liveStruct, struct0 = window.__liveStruct0;
  const people = (root) => { const m = new Map(); root.querySelectorAll("[data-pid]").forEach((e) => m.set(e.dataset.pid, e.dataset.pname || "")); return m; };
  let pending = null, lastMsg = 0, going = false;
  function unsaved() {
    if (document.querySelector(".saving")) return true;
    for (const f of document.querySelectorAll("input[type=text], input:not([type]), textarea")) {
      if (f.value !== f.defaultValue) return true;
    }
    return false;
  }
  function tooManyReloads() {  // never loop: at most 3 automatic reloads in 30 s
    let log = [];
    try { log = JSON.parse(store.get("mi_reloads") || "[]"); } catch (e) { /* ignore */ }
    log = log.filter((t) => Date.now() - t < 30000);
    return log.length >= 3 ? true : (log.push(Date.now()), store.set("mi_reloads", JSON.stringify(log)), false);
  }
  // who joined / left: [lines] for the notice
  async function changes(before, after) {
    const lines = [];
    try {
      const joined = [...after].filter(([id]) => !before.has(id)).map(([, name]) => name);
      const left = [...before].filter(([id]) => !after.has(id)).map(([id]) => id);
      if (joined.length && before.size) lines.push(tr("liveJoined", "Joined your list: {names}.").replace("{names}", joined.join(", ")));
      if (left.length && left.length <= 40) {
        const r = await fetch(`/wb/live/${sid}/where?ids=${left.join(",")}`, { credentials: "same-origin" });
        if (r.ok) {
          (await r.json()).items.forEach((it) => {
            const k = !it.group ? "liveUngrouped" : it.teacher ? "liveMovedT" : "liveMoved";
            lines.push(tr(k, "{name} moved to {group}.").replace("{name}", it.name).replace("{group}", it.group).replace("{teacher}", it.teacher));
          });
        }
      }
    } catch (e) { /* the notice is a nicety */ }
    return lines.slice(0, 8);
  }
  function notice(lines) {
    showBar(tr("liveGroupsChanged", "Groups were updated"), lines, tr("liveDismiss", "Close"), hideBar);
    bar.dataset.kind = "";
    const mine = bar;
    setTimeout(() => { if (bar === mine && bar.dataset.kind !== "pending") hideBar(); }, 25000);
  }
  async function go() {
    if (going || !pending) return;
    going = true;
    const p = pending;
    const lines = await changes(people(document), people(p.doc));
    store.set("mi_notice", JSON.stringify({ at: Date.now(), lines }));
    if (p.url) location.href = p.url; else location.reload();
  }
  setInterval(() => {
    if (!pending || going || document.hidden || document.body.classList.contains("dg-open")) return;  // never under a child doing a drag task
    const quiet = Date.now() - lastMsg > 2500 && Date.now() - lastAct > 3000;  // let a run of changes finish first
    const waitTyping = unsaved();
    if (quiet && !waitTyping && !tooManyReloads()) { go(); return; }
    showBar(tr("liveGroupsChanged", "Groups were updated"),
            [waitTyping ? tr("liveReloadWait", "This page reloads when you finish typing.") : tr("liveReloading", "This page reloads by itself in a moment.")],
            tr("liveReloadNow", "Reload now"), go);
    bar.dataset.kind = "pending";
  }, 500);

  let timer = null, again = null, running = false, lastV = null, seenRv = null, shownRv = null;
  function schedule(delay) { clearTimeout(timer); timer = setTimeout(refresh, delay == null ? 300 : delay); }
  window.__liveRefresh = schedule;
  async function refresh() {
    if (document.hidden) { pendingHidden = true; return; }
    if (running) { schedule(600); return; }
    running = true;
    try {
      const rvBefore = seenRv;
      const r = await fetch(location.pathname + location.search, { headers: { "X-Live": "1" }, credentials: "same-origin" });
      if (!r.ok) return;
      // "grouping is not finished" (a child is between groups for a moment): stay here, the next change retries
      if (r.redirected && /[?&]msg=gate\b/.test(r.url)) return;
      const doc = new DOMParser().parseFromString(await r.text(), "text/html");
      const before = people(document);
      if (r.redirected || structOf(doc) !== struct0) {
        // e.g. this child now belongs to another teacher, or a child joined this group
        pending = { doc, url: r.redirected ? r.url : null };
        lastSync = Date.now(); paint();
        return;
      }
      if (pending) { pending = null; if (bar && bar.dataset.kind === "pending") hideBar(); }  // changed back meanwhile
      let skipped = 0;
      doc.querySelectorAll("[data-live-key]").forEach((nu) => {
        const cur = document.querySelector(sel(nu.dataset.liveKey));
        if (!cur) return;
        const h = hash(nu.outerHTML);
        if (cur.dataset.liveHash === h) return;
        if (busy(cur)) { skipped++; return; }
        const mine = Date.now() - parseInt(cur.dataset.liveTouched || "0", 10) < 15000;
        const fresh = document.importNode(nu, true);
        fresh.dataset.liveHash = h;
        const top = cur.scrollTop, open = [...cur.querySelectorAll("details")].map((d) => d.open);
        cur.replaceWith(fresh);
        if (top) fresh.scrollTop = top;
        fresh.querySelectorAll("details").forEach((d, i) => { if (open[i]) d.open = true; });
        if (!mine) { fresh.classList.add("live-flash"); setTimeout(() => fresh.classList.remove("live-flash"), 1800); }
      });
      lastSync = Date.now(); paint();
      if (rvBefore !== null && rvBefore !== shownRv) { shownRv = rvBefore; beat(); }
      // the list on the left of a child page is swapped in place: still say who joined or left
      const after = people(document);
      if (!skipped && (after.size !== before.size || [...after.keys()].some((id) => !before.has(id)))) {
        changes(before, after).then((lines) => { if (lines.length) notice(lines); });
      }
      document.dispatchEvent(new CustomEvent("live:doc", { detail: { doc } }));
      document.dispatchEvent(new CustomEvent("live:updated"));
      clearTimeout(again);
      if (skipped) again = setTimeout(() => schedule(0), BUSY_MS + 300);
    } catch (e) { /* network hiccup: the next event or poll retries */ }
    finally { running = false; }
  }

  // ---- "still here": who is on which page, and which groups version the page shows ----
  let cid = store.get("mi_cid");
  if (!cid) { cid = Math.random().toString(36).slice(2, 12) + Date.now().toString(36); store.set("mi_cid", cid); }
  const body = document.body.dataset;
  function beat() {
    if (document.hidden || shownRv === null) return;
    fetch(`/wb/live/${sid}/beat`, {
      method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cid, page: body.page || "", stage: body.stage || "", group_id: body.group || null,
                             student_id: body.student || null, rv: shownRv }),
    }).catch(() => { /* next beat */ });
  }
  setInterval(beat, 20000);

  // stream first, polling as the fallback. Some links (e.g. Cloudflare's free
  // quick tunnel) accept the stream but never deliver it: no hello within 8 s
  // means this route cannot stream, so stay on polling for this page.
  let es = null, pollTimer = null, failures = 0, pendingHidden = false, stalled = false, helloTimer = null;
  async function poll() {
    try {
      const j = await (await fetch(`/wb/live/${sid}/version`, { credentials: "same-origin" })).json();
      if (j.rv != null) seenRv = j.rv;
      if (lastV === null || j.v !== lastV) schedule(0);  // the first answer too: catches what was saved while the page loaded
      lastV = j.v;
      lastSync = Date.now();
      if (mode !== "live") { mode = "poll"; }
      paint();
    } catch (e) { mode = "off"; paint(); }
  }
  function startPolling() {
    if (pollTimer) return;
    mode = "poll"; paint(); poll();
    pollTimer = setInterval(() => { if (!document.hidden) poll(); }, 10000);
    if (!stalled) setTimeout(connect, 60000);  // the stream dropped: try it again later
  }
  function stopPolling() { clearInterval(pollTimer); pollTimer = null; }
  function connect() {
    if (!window.EventSource || (es && es.readyState !== 2)) { if (!window.EventSource) startPolling(); return; }
    es = new EventSource(`/wb/live/${sid}`);
    clearTimeout(helloTimer);
    helloTimer = setTimeout(() => {
      if (mode !== "live" && es) { stalled = true; es.close(); es = null; startPolling(); }
    }, 8000);
    es.addEventListener("hello", () => { clearTimeout(helloTimer); failures = 0; mode = "live"; lastSync = Date.now(); stopPolling(); paint(); poll(); });
    es.onmessage = (ev) => {
      try { const m = JSON.parse(ev.data); if (m.v != null) lastV = m.v; if (m.rv != null) seenRv = m.rv; } catch (e) { /* ignore */ }
      lastMsg = Date.now();
      schedule();
    };
    es.onerror = () => {
      failures++;
      if (failures >= 3 || es.readyState === 2) { es.close(); es = null; startPolling(); }
      else { mode = "connecting"; paint(); }
    };
  }
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) { if (pendingHidden) { pendingHidden = false; schedule(0); } else poll(); beat(); }
  });
  paint();
  connect();
})();


// Change history: the clock on a card shows who changed it, and what it was before.
(function () {
  let pop = null;
  function close() { if (pop) { pop.remove(); pop = null; } }
  document.addEventListener("click", async (e) => {
    const b = e.target.closest(".hist-btn");
    if (!b) {
      if (pop && !e.target.closest(".hist-pop")) close();
      return;
    }
    e.preventDefault();
    const wasOpenHere = pop && pop.dataset.for === b.dataset.student + (b.dataset.ref || b.dataset.refPrefix);
    close();
    if (wasOpenHere) return;
    const card = b.closest(".qcard, .obs-card") || b.parentElement;
    pop = document.createElement("div");
    pop.className = "hist-pop";
    pop.dataset.for = b.dataset.student + (b.dataset.ref || b.dataset.refPrefix);
    pop.innerHTML = '<div class="muted small">…</div>';
    card.appendChild(pop);
    const qs = new URLSearchParams({ student_id: b.dataset.student, kind: b.dataset.kind || "" });
    if (b.dataset.ref) qs.set("ref", b.dataset.ref);
    if (b.dataset.refPrefix) qs.set("ref_prefix", b.dataset.refPrefix);
    try {
      const r = await fetch("/wb/history?" + qs.toString(), { credentials: "same-origin" });
      if (pop) pop.innerHTML = r.ok ? await r.text() : '<div class="muted small">—</div>';
    } catch (err) { if (pop) pop.innerHTML = '<div class="muted small">—</div>'; }
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
})();
