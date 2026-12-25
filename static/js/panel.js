/* TopClosetVault Staff Panel — AJAX forms, spinners, toasts, live validation, and photo previews */
window.panelToast = function (message, type = "info") {
  let container = document.getElementById("panelToastContainer");
  if (!container) {
    container = document.createElement("div");
    container.id = "panelToastContainer";
    container.style.cssText = "position:fixed;top:16px;right:16px;z-index:2000;display:flex;flex-direction:column;gap:8px;max-width:360px;";
    document.body.appendChild(container);
  }
  const el = document.createElement("div");
  const borderColor = type === "success" ? "#3f9c5d" : type === "error" ? "#c94c4c" : type === "warning" ? "#d9a036" : "#a6894e";
  el.style.cssText = `background:#1f1e1c;color:#faf8f3;border-left:4px solid ${borderColor};padding:12px 14px;border-radius:3px;box-shadow:0 10px 26px rgba(0,0,0,0.25);font-size:13px;`;
  el.setAttribute("role", "status");
  el.textContent = message;
  container.appendChild(el);
  window.setTimeout(() => el.remove(), 5000);
};

document.addEventListener("DOMContentLoaded", () => {
  // Photo preview for file inputs inside /panel/.
  document.querySelectorAll('input[type="file"]').forEach((input) => {
    input.addEventListener("change", () => {
      const existing = input.parentNode.querySelector(".panel-img-preview");
      if (existing) existing.remove();
      const file = input.files && input.files[0];
      if (!file || !file.type.startsWith("image/")) return;
      const reader = new FileReader();
      reader.onload = (e) => {
        const img = document.createElement("img");
        img.src = e.target.result;
        img.className = "panel-img-preview mt-2";
        img.style.cssText = "width:96px;height:96px;object-fit:cover;border:1px solid #dfd7c8;border-radius:3px;display:block;";
        input.parentNode.appendChild(img);
      };
      reader.readAsDataURL(file);
    });
  });

  // AJAX form handling with spinner, double-submit guard, and field-level error rendering.
  document.querySelectorAll("form[data-panel-ajax]").forEach((form) => {
    let busy = false;
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (busy) return;

      const confirmMsg = form.dataset.confirm;
      if (confirmMsg && !window.confirm(confirmMsg)) return;

      const btn = form.querySelector('button[type="submit"]');
      const oldText = btn ? btn.innerHTML : "";
      busy = true;
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1" role="status" aria-hidden="true"></span>Saving...';
      }
      form.querySelectorAll(".panel-field-err").forEach((e) => e.remove());
      form.querySelectorAll(".is-invalid").forEach((e) => e.classList.remove("is-invalid"));

      try {
        const resp = await fetch(form.action || window.location.href, {
          method: "POST",
          body: new FormData(form),
          headers: { "X-Requested-With": "XMLHttpRequest" },
        });
        const data = await resp.json();

        if (resp.status === 401 && data.redirect) {
          window.panelToast("Your session ended. Please log in again.", "warning");
          window.setTimeout(() => { window.location.href = data.redirect; }, 900);
          return;
        }
        if (resp.status === 409) {
          window.panelToast(data.message || "Someone else updated this record. Reload first.", "warning");
          return;
        }
        if (!data.ok) {
          window.panelToast(data.message || "Could not save changes.", "error");
          if (data.errors) {
            Object.entries(data.errors).forEach(([fieldName, msgs]) => {
              const input = form.querySelector(`[name="${fieldName}"]`);
              if (input) {
                input.classList.add("is-invalid");
                const err = document.createElement("div");
                err.className = "invalid-feedback d-block panel-field-err";
                err.textContent = Array.isArray(msgs) ? msgs.join(" ") : String(msgs);
                input.parentNode.appendChild(err);
              }
            });
          }
          return;
        }

        window.panelToast(data.message || "Saved.", "success");
        if (data.redirect) {
          window.setTimeout(() => { window.location.href = data.redirect; }, 450);
        } else if (form.dataset.reloadRow !== "false") {
          window.setTimeout(() => window.location.reload(), 550);
        }
      } catch (_) {
        window.panelToast("Connection lost. Please try again.", "error");
      } finally {
        busy = false;
        if (btn) {
          btn.disabled = false;
          btn.innerHTML = oldText;
        }
      }
    });
  });
});
