(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const pageNames = {
    dashboard: "داشبورد", modules: "مدیریت ماژول‌ها", otp: "آزمایشگاه OTP",
    debug: "مرکز دیباگ", logs: "گزارش فعالیت‌ها", settings: "تنظیمات"
  };
  let browserErrors = [];

  function toast(message) {
    const node = $("toast");
    node.textContent = message;
    node.classList.add("show");
    window.setTimeout(() => node.classList.remove("show"), 2800);
  }
  function showPage(name) {
    document.querySelectorAll(".page").forEach(p => p.classList.toggle("active", p.id === `page-${name}`));
    document.querySelectorAll(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.page === name));
    $("pageHeading").textContent = pageNames[name] || "داشبورد";
    $("sidebar").classList.remove("open");
    window.scrollTo({top: 0, behavior: "smooth"});
    if (name === "logs") loadEvents();
    if (name === "debug") runDiagnostics();
  }
  document.querySelectorAll("[data-page]").forEach(b => b.addEventListener("click", () => showPage(b.dataset.page)));
  document.querySelectorAll("[data-go]").forEach(b => b.addEventListener("click", () => showPage(b.dataset.go)));
  $("menuToggle").addEventListener("click", () => $("sidebar").classList.toggle("open"));

  async function api(url, options = {}) {
    const response = await fetch(url, {
      ...options,
      headers: {"Content-Type": "application/json", ...(options.headers || {})}
    });
    let body;
    try { body = await response.json(); }
    catch { throw new Error(`پاسخ سرور قابل خواندن نیست (${response.status})`); }
    if (!response.ok || body.ok === false) throw new Error(body.error || `خطای سرور ${response.status}`);
    return body;
  }
  function setResult(node, message, good = false) {
    node.textContent = message;
    node.className = `result-box ${good ? "ok" : ""}`;
  }
  function safeText(value) { return String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }

  async function refreshStatus() {
    try {
      const data = await api("/api/status");
      $("connectionLabel").textContent = "Backend متصل";
      $("backendStatus").textContent = "فعال";
      $("backendStatus").className = "ok";
      $("healthList").innerHTML = `<div class="health-row"><span>Flask Backend</span><b class="ok">● متصل</b></div><div class="health-row"><span>محیط Python</span><b class="ok">● فعال</b></div><div class="health-row"><span>شبیه‌ساز OTP</span><b class="ok">● آماده</b></div><div class="health-row"><span>ارسال پیامک واقعی</span><b class="warn">● غیرفعال</b></div>`;
      return data;
    } catch (error) {
      $("connectionLabel").textContent = "Backend در دسترس نیست";
      $("backendStatus").textContent = "قطع";
      $("backendStatus").className = "bad";
      $("healthList").innerHTML = `<div class="health-row"><span>اتصال Backend</span><b class="bad">● ناموفق</b></div>`;
      logBrowserError(error.message);
    }
  }
  async function loadEvents() {
    try {
      const data = await api("/api/events");
      const html = data.events.length ? data.events.map(e =>
        `<div class="event-row"><span>${safeText(e.time)} · ${safeText(e.message)}</span><b class="${e.level === "error" ? "bad" : e.level === "warning" ? "warn" : "ok"}">${safeText(e.level)}</b></div>`
      ).join("") : '<p class="muted">هنوز رویدادی ثبت نشده است.</p>';
      $("allEvents").innerHTML = html;
      $("recentEvents").innerHTML = html.split("</div>").slice(0, 3).join("</div>");
      $("errorCount").textContent = data.events.filter(e => e.level === "error").length;
    } catch (error) { logBrowserError(error.message); }
  }
  async function runDiagnostics() {
    $("backendChecks").innerHTML = '<p class="muted">در حال بررسی...</p>';
    try {
      const data = await api("/api/debug");
      $("backendChecks").innerHTML = data.checks.map(c =>
        `<div class="health-row"><span>${safeText(c.name)}</span><b class="${c.status === "OK" ? "ok" : "warn"}">${safeText(c.status)}</b></div>`
      ).join("");
    } catch (error) {
      $("backendChecks").innerHTML = `<div class="health-row"><span>Backend</span><b class="bad">${safeText(error.message)}</b></div>`;
    }
    $("frontendChecks").innerHTML = `<div class="health-row"><span>JavaScript</span><b class="ok">فعال</b></div><div class="health-row"><span>DOM</span><b class="ok">بارگذاری شد</b></div><div class="health-row"><span>Fetch API</span><b class="ok">${typeof fetch === "function" ? "موجود" : "ناموجود"}</b></div><div class="health-row"><span>خطاهای ثبت‌شده</span><b class="${browserErrors.length ? "warn" : "ok"}">${browserErrors.length}</b></div>`;
  }
  function logBrowserError(message) {
    const clean = String(message).slice(0, 300);
    browserErrors.unshift(`${new Date().toLocaleTimeString("fa-IR")} | ${clean}`);
    browserErrors = browserErrors.slice(0, 30);
    if ($("browserConsole")) $("browserConsole").textContent = browserErrors.join("\n") || "بدون خطا";
  }
  window.addEventListener("error", event => logBrowserError(`${event.message} (${event.filename}:${event.lineno})`));
  window.addEventListener("unhandledrejection", event => logBrowserError(`Promise: ${event.reason?.message || event.reason}`));

  $("createOtp").addEventListener("click", async () => {
    const test_id = $("testId").value.trim();
    const service = $("service").value;
    setResult($("otpResult"), "در حال تولید کد...");
    try {
      const data = await api("/api/otp/create", {method:"POST", headers:{"X-CSRF-Token":csrf}, body:JSON.stringify({test_id, service})});
      $("otpResult").innerHTML = `<span class="code-value">${safeText(data.demo_code)}</span><p>${safeText(data.notice)}<br>اعتبار: ${data.expires_in} ثانیه</p>`;
      toast("کد آزمایشی ساخته شد.");
      loadEvents();
    } catch (error) { setResult($("otpResult"), error.message); logBrowserError(error.message); }
  });
  $("verifyOtp").addEventListener("click", async () => {
    const payload = {test_id:$("testId").value.trim(), service:$("service").value, code:$("verifyCode").value.trim()};
    setResult($("verifyResult"), "در حال بررسی...");
    try {
      const data = await api("/api/otp/verify", {method:"POST", headers:{"X-CSRF-Token":csrf}, body:JSON.stringify(payload)});
      setResult($("verifyResult"), data.message, true);
      toast("اعتبارسنجی موفق بود.");
      loadEvents();
    } catch (error) { setResult($("verifyResult"), error.message); logBrowserError(error.message); }
  });
  $("runBackendCheck").addEventListener("click", runDiagnostics);
  $("refreshEvents").addEventListener("click", loadEvents);
  $("clearConsole").addEventListener("click", () => { browserErrors = []; $("browserConsole").textContent = "نمایش کنسول پاک شد."; runDiagnostics(); });

  refreshStatus();
  loadEvents();
  window.setInterval(loadEvents, 12000);
})();
