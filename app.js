const csrfToken = document.body.dataset.csrf;
const $ = (id) => document.getElementById(id);
const serviceNames = {
  "shop-demo": "فروشگاه آزمایشی",
  "school-demo": "سامانه آموزشی آزمایشی",
  "bank-demo": "بانک شبیه‌سازی‌شده",
  "social-demo": "شبکه اجتماعی آزمایشی"
};

function toPersianDigits(value) {
  return String(value).replace(/[0-9]/g, d => "۰۱۲۳۴۵۶۷۸۹"[Number(d)]);
}
function showMessage(id, message, type) {
  const el = $(id);
  el.textContent = message || "";
  el.className = "message" + (type ? " " + type : "");
}
function toast(message) {
  const el = $("toast");
  el.textContent = message;
  el.classList.add("show");
  window.setTimeout(() => el.classList.remove("show"), 2600);
}
async function api(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.method === "POST") {
    headers["Content-Type"] = "application/json";
    headers["X-CSRF-Token"] = csrfToken;
  }
  const response = await fetch(url, { ...options, headers });
  const data = await response.json();
  if (!response.ok && !data.error) throw new Error("خطای ارتباط با سرور");
  return { response, data };
}
function formatDate(value) {
  try {
    return new Date(value).toLocaleString("fa-IR", { dateStyle: "short", timeStyle: "short" });
  } catch {
    return value;
  }
}
function renderEvents(events) {
  const body = $("eventsBody");
  if (!events.length) {
    body.innerHTML = '<tr><td colspan="6" class="empty">هنوز رویدادی ثبت نشده است.</td></tr>';
    return;
  }
  body.replaceChildren();
  events.forEach(event => {
    const tr = document.createElement("tr");
    const values = [
      formatDate(event.created_at),
      event.test_id,
      serviceNames[event.service_id] || event.service_id,
      event.event_type === "OTP_REQUEST" ? "ساخت کد" : "بررسی کد",
      event.result === "success" ? "موفق" : "ناموفق",
      event.detail
    ];
    values.forEach((value, index) => {
      const td = document.createElement("td");
      td.textContent = value;
      if (index === 4) {
        const tag = document.createElement("span");
        tag.className = "status-tag " + (event.result === "success" ? "success" : "failed");
        tag.textContent = value;
        td.replaceChildren(tag);
      }
      tr.appendChild(td);
    });
    body.appendChild(tr);
  });
}
async function refreshDashboard() {
  try {
    const { data } = await api("/api/stats");
    if (!data.ok) throw new Error("دریافت آمار ناموفق بود.");
    $("totalStat").textContent = toPersianDigits(data.stats.total);
    $("successStat").textContent = toPersianDigits(data.stats.successful);
    $("failedStat").textContent = toPersianDigits(data.stats.failed);
    $("activeStat").textContent = toPersianDigits(data.stats.active_codes);
    renderEvents(data.recent);
  } catch (error) {
    toast(error.message || "خطا در دریافت اطلاعات");
  }
}
function getFormValues() {
  return {
    test_id: $("testId").value.trim().toUpperCase(),
    service_id: $("serviceId").value
  };
}
$("requestBtn").addEventListener("click", async () => {
  const button = $("requestBtn");
  button.disabled = true;
  showMessage("requestMessage", "در حال ساخت کد آزمایشی…", "");
  $("demoCodeBox").classList.add("hidden");
  try {
    const { data } = await api("/api/otp/request", {
      method: "POST",
      body: JSON.stringify(getFormValues())
    });
    if (!data.ok) throw new Error(data.error);
    $("demoCode").textContent = data.demo_code;
    $("verifyCode").value = data.demo_code;
    $("expiryText").textContent = "اعتبار: " + toPersianDigits(data.expires_in) + " ثانیه";
    $("demoCodeBox").classList.remove("hidden");
    showMessage("requestMessage", data.message, "success");
    await refreshDashboard();
  } catch (error) {
    showMessage("requestMessage", error.message || "ساخت کد ناموفق بود.", "error");
    await refreshDashboard();
  } finally {
    button.disabled = false;
  }
});
$("verifyBtn").addEventListener("click", async () => {
  const button = $("verifyBtn");
  button.disabled = true;
  showMessage("verifyMessage", "در حال بررسی کد…", "");
  try {
    const payload = { ...getFormValues(), code: $("verifyCode").value.trim() };
    const { data } = await api("/api/otp/verify", {
      method: "POST",
      body: JSON.stringify(payload)
    });
    if (!data.ok) throw new Error(data.error);
    showMessage("verifyMessage", data.message, "success");
    toast("کد با موفقیت تأیید شد.");
    await refreshDashboard();
  } catch (error) {
    showMessage("verifyMessage", error.message || "بررسی کد ناموفق بود.", "error");
    await refreshDashboard();
  } finally {
    button.disabled = false;
  }
});
$("refreshBtn").addEventListener("click", refreshDashboard);
$("clearBtn").addEventListener("click", async () => {
  if (!window.confirm("تمام گزارش‌ها و کدهای آزمایشی پاک شوند؟")) return;
  try {
    const { data } = await api("/api/events/clear", { method: "POST", body: "{}" });
    if (!data.ok) throw new Error(data.error);
    showMessage("requestMessage", "", "");
    showMessage("verifyMessage", "", "");
    $("demoCodeBox").classList.add("hidden");
    await refreshDashboard();
    toast(data.message);
  } catch (error) {
    toast(error.message || "پاک‌سازی ناموفق بود.");
  }
});
$("testId").addEventListener("input", (event) => {
  event.target.value = event.target.value.toUpperCase().replace(/[^A-Z0-9-]/g, "").slice(0, 9);
});
$("verifyCode").addEventListener("input", (event) => {
  event.target.value = event.target.value.replace(/\D/g, "").slice(0, 6);
});
document.querySelectorAll(".nav-link").forEach(link => {
  link.addEventListener("click", () => {
    document.querySelectorAll(".nav-link").forEach(item => item.classList.remove("active"));
    link.classList.add("active");
  });
});
refreshDashboard();
