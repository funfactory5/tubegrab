(() => {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const LS_KEY = "tubegrab-api";

  // ---------------------------------------------------------- server address
  function defaultApi() {
    if (window.TUBEGRAB_API) return window.TUBEGRAB_API;
    const h = location.hostname;
    const isStaticHost = h.endsWith("github.io") || location.protocol === "file:";
    return isStaticHost || !h ? "http://localhost:8000" : location.origin;
  }
  let API = (localStorage.getItem(LS_KEY) || defaultApi()).replace(/\/+$/, "");

  async function api(path, opts = {}) {
    let res;
    try {
      res = await fetch(API + path, opts);
    } catch {
      throw new Error("Kan de server niet bereiken (" + API + "). Klik rechtsboven op ⚙️.");
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail ? (typeof data.detail === "string" ? data.detail : "Ongeldige invoer.") : "Serverfout " + res.status);
    return data;
  }

  const isLocal = (u) => /^https?:\/\/(localhost|127\.0\.0\.1)(:|\/|$)/.test(u);
  let ready = null; // promise that resolves true/false once the server answered

  function checkServer() {
    const dot = $("#dot"), label = $("#serverLabel");
    dot.className = "dot";
    label.textContent = "Verbinden…";
    ready = (async () => {
      // A free hosted server sleeps when unused and needs up to ~1 minute to wake up.
      const deadline = Date.now() + (isLocal(API) ? 3000 : 90000);
      for (let n = 0; ; n++) {
        try {
          const res = await fetch(API + "/api/health", { signal: AbortSignal.timeout(isLocal(API) ? 3000 : 60000) });
          if (!res.ok) throw new Error();
          const h = await res.json();
          dot.className = "dot ok";
          label.textContent = h.ffmpeg ? "Server online" : "Server (geen ffmpeg!)";
          $("#setup").hidden = true;
          if ($("#msg").textContent.includes("wakker")) setMsg("");
          return true;
        } catch {
          if (Date.now() > deadline) break;
          dot.className = "dot wait";
          label.textContent = "Server wordt wakker…";
          if (n === 0) setMsg("😴 De server wordt wakker, dit kan tot een minuut duren…");
          await new Promise((r) => setTimeout(r, 3000));
        }
      }
      dot.className = "dot bad";
      label.textContent = "Server offline";
      if (isLocal(API)) {
        $("#setup").hidden = false;
        setMsg("");
      } else {
        setMsg("❌ De server (" + API + ") reageert niet. Klik rechtsboven op ⚙️.", true);
      }
      return false;
    })();
    return ready;
  }

  // ---------------------------------------------------------- helpers
  const fmtSize = (b) => {
    if (!b) return "";
    const u = ["B", "KB", "MB", "GB"];
    let i = 0;
    while (b >= 1024 && i < u.length - 1) { b /= 1024; i++; }
    return "~" + b.toFixed(b < 10 && i > 1 ? 1 : 0) + " " + u[i];
  };
  const fmtTime = (s) => {
    s = Math.round(s || 0);
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
    return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(x).padStart(2, "0");
  };
  const label = (h) => ({ 4320: "8K", 2160: "4K", 1440: "2K", 1080: "Full HD", 720: "HD" }[h] || "");
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function setMsg(text, err = false) {
    const m = $("#msg");
    m.textContent = text;
    m.classList.toggle("err", err);
  }

  // ---------------------------------------------------------- search
  let current = null;

  async function search(url) {
    url = url.trim();
    if (!url) return;
    $("#goBtn").disabled = true;
    $("#result").hidden = true;
    try {
      if (!(await ready)) {
        if (!(await checkServer())) return;
      }
      setMsg("⏳ Video-info ophalen…");
      current = await api("/api/info?url=" + encodeURIComponent(url));
      render(current);
      setMsg("");
      const u = new URL(location.href);
      u.searchParams.set("url", url);
      history.replaceState(null, "", u);
    } catch (e) {
      setMsg("❌ " + e.message, true);
    } finally {
      $("#goBtn").disabled = false;
    }
  }

  function row({ q, tags = [], info = "", job }) {
    const li = document.createElement("li");
    li.className = "item";
    li.innerHTML =
      `<div class="bar"></div><span class="q">${esc(q)}</span>` +
      `<span class="info">${tags.map((t) => `<span class="tag ${t[1] || ""}">${esc(t[0])}</span>`).join("")}<span class="txt">${esc(info)}</span></span>` +
      `<button type="button">⬇ Download</button>`;
    li.querySelector("button").addEventListener("click", () => startJob(li, job));
    return li;
  }

  function render(d) {
    $("#thumb").src = d.thumbnail || "";
    $("#title").textContent = d.title || "Onbekende titel";
    $("#channel").textContent = d.channel || "";
    $("#duration").textContent = "⏱ " + fmtTime(d.duration);

    const mp3 = $("#mp3List");
    mp3.replaceChildren(...d.audio.mp3.map((a) => row({
      q: a.kbps + " kbps",
      tags: a.kbps === 320 ? [["BESTE", "hot"]] : a.kbps === 128 ? [["STANDAARD"]] : [],
      info: fmtSize(a.size),
      job: { kind: "audio", format: "mp3", quality: a.kbps },
    })));

    const src = d.audio.source_kbps ? `origineel ~${d.audio.source_kbps} kbps` : "origineel";
    const other = [
      { f: "m4a", q: "M4A", tags: [["AAC"]], info: src + " · " + fmtSize(d.audio.source_size) },
      { f: "opus", q: "OPUS", tags: [["ORIGINEEL", "hot"]], info: "beste kwaliteit van YouTube, geen hercodering" },
      { f: "flac", q: "FLAC", tags: [["LOSSLESS"]], info: "verliesvrij (groot bestand)" },
      { f: "wav", q: "WAV", tags: [["LOSSLESS"]], info: "onbewerkt, zeer groot bestand" },
    ];
    $("#audioList").replaceChildren(...other.map((o) => row({ q: o.q, tags: o.tags, info: o.info, job: { kind: "audio", format: o.f, quality: 0 } })));

    const vids = d.video.length ? d.video : [{ height: 0, fps: 0, size: null }];
    $("#videoList").replaceChildren(...vids.map((v, i) => {
      const tags = [];
      if (i === 0) tags.push(["BESTE", "hot"]);
      if (label(v.height)) tags.push([label(v.height), "hd"]);
      if (v.fps > 30) tags.push([v.fps + " fps"]);
      return row({
        q: v.height ? v.height + "p" : "Beste",
        tags,
        info: fmtSize(v.size),
        job: { kind: "video", format: "mp4", quality: v.height },
      });
    }));

    if (d.too_long) setMsg("⚠️ Deze video is langer dan de server toestaat.", true);
    $("#result").hidden = false;
  }

  // ---------------------------------------------------------- downloads
  async function startJob(li, job) {
    const btn = li.querySelector("button"), bar = li.querySelector(".bar"), txt = li.querySelector(".txt");
    if (li.dataset.file) return download(li.dataset.file);
    const original = txt.textContent;
    btn.disabled = true;
    li.classList.remove("fail", "done");
    btn.textContent = "⏳ Wachten…";
    try {
      const body = { url: current.url, ...job, compat: job.kind === "video" && $("#compat").checked };
      const { id } = await api("/api/jobs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      for (;;) {
        await new Promise((r) => setTimeout(r, 900));
        const s = await api("/api/jobs/" + id);
        if (s.status === "downloading") {
          bar.style.width = s.progress + "%";
          const part = job.kind === "video" && s.stream > 1 ? " (audio)" : "";
          btn.textContent = `⬇ ${Math.round(s.progress)}%${part}`;
          txt.textContent = (s.speed ? fmtSize(s.speed).slice(1) + "/s" : "") + (s.eta ? " · nog " + fmtTime(s.eta) : "");
        } else if (s.status === "converting") {
          bar.style.width = "100%";
          btn.textContent = "⚙️ Omzetten…";
          txt.textContent = "bijna klaar";
        } else if (s.status === "done") {
          li.classList.add("done");
          li.dataset.file = API + "/api/jobs/" + id + "/file";
          btn.textContent = "✅ Opslaan";
          txt.textContent = fmtSize(s.size).slice(1) + " · " + s.filename;
          download(li.dataset.file);
          break;
        } else if (s.status === "error") {
          throw new Error(s.error || "Mislukt");
        }
      }
    } catch (e) {
      li.classList.add("fail");
      btn.textContent = "🔁 Opnieuw";
      txt.textContent = original;
      setMsg("❌ " + e.message, true);
    } finally {
      btn.disabled = false;
    }
  }

  function download(href) {
    const a = document.createElement("a");
    a.href = href;
    a.download = "";
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  // ---------------------------------------------------------- events
  $("#form").addEventListener("submit", (e) => { e.preventDefault(); search($("#url").value); });
  $("#url").addEventListener("paste", () => setTimeout(() => search($("#url").value), 30));
  $("#pasteBtn").addEventListener("click", async () => {
    try {
      $("#url").value = await navigator.clipboard.readText();
      search($("#url").value);
    } catch { $("#url").focus(); setMsg("Plak de link met Ctrl+V / ⌘+V"); }
  });

  document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("active", x === t));
    $("#tab-audio").hidden = t.dataset.tab !== "audio";
    $("#tab-video").hidden = t.dataset.tab !== "video";
  }));

  const dlg = $("#settings");
  $("#serverBtn").addEventListener("click", () => { $("#apiInput").value = API; dlg.showModal(); });
  $("#resetApi").addEventListener("click", () => { $("#apiInput").value = defaultApi(); });
  $("#saveApi").addEventListener("click", () => {
    const v = $("#apiInput").value.trim().replace(/\/+$/, "") || defaultApi();
    API = v;
    if (v === defaultApi()) localStorage.removeItem(LS_KEY); else localStorage.setItem(LS_KEY, v);
    checkServer();
  });

  $("#setupForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    let v = $("#setupInput").value.trim().replace(/\/+$/, "");
    if (!/^https?:\/\//.test(v)) v = "https://" + v;
    API = v;
    localStorage.setItem(LS_KEY, v);
    if (await checkServer()) {
      setMsg("✅ Verbonden! Plak een YouTube-link en druk op Zoeken.");
      if ($("#url").value) search($("#url").value);
    }
  });

  // ---------------------------------------------------------- start
  checkServer();
  const q = new URLSearchParams(location.search).get("url") || new URLSearchParams(location.search).get("text");
  if (q) { $("#url").value = q; search(q); }
})();
