function withRoot(url) {
  const root = window.SJ_SYNC_ROOT || "";
  if (!root || typeof url !== "string" || !url.startsWith("/")) return url;
  if (url === root || url.startsWith(root + "/")) return url;
  return root + url;
}

async function api(url, options = {}) {
  const token = sessionStorage.getItem("linsy_v2_access_token") || "";
  const response = await fetch(withRoot(url), {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = data.detail || "请求没有完成";
    throw new Error(typeof message === "string" ? message : "请求没有完成");
  }
  return data;
}

function toast(message) {
  let el = document.getElementById("toast");
  if (!el) {
    el = document.createElement("div");
    el.id = "toast";
    el.className = "fixed bottom-6 left-1/2 z-50 -translate-x-1/2";
    el.innerHTML = '<div class="toast-card"></div>';
    document.body.appendChild(el);
  }
  el.querySelector(".toast-card").textContent = message;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.remove(), 2400);
}

function openModal(id) {
  const el = document.getElementById(id);
  el.classList.remove("hidden");
  el.classList.add("flex");
}

function closeModal(id) {
  const el = document.getElementById(id);
  el.classList.add("hidden");
  el.classList.remove("flex");
}

document.addEventListener("click", (event) => {
  const opener = event.target.closest("[data-open-modal]");
  if (opener) openModal(opener.dataset.openModal);
  const closer = event.target.closest("[data-close-modal]");
  if (closer) closeModal(closer.dataset.closeModal);
  if (event.target.classList.contains("modal-bg")) {
    event.target.classList.add("hidden");
    event.target.classList.remove("flex");
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    document.querySelectorAll(".modal-bg.flex").forEach((el) => {
      el.classList.add("hidden");
      el.classList.remove("flex");
    });
  }
});

function bootJson(id) {
  const node = document.getElementById(id);
  return node ? JSON.parse(node.textContent) : null;
}
