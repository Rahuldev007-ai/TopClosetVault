/* TopClosetVault — Interactive helpers, toast notifications & form validation */
window.tcvToast = function (message, type = "info") {
  const container = document.getElementById("tcv-toast-container");
  if (!container || !message) return;

  const toast = document.createElement("div");
  toast.className = `tcv-toast tcv-toast-${type}`;
  toast.setAttribute("role", "status");

  const text = document.createElement("div");
  text.className = "tcv-toast-text";
  text.textContent = message;

  const closeBtn = document.createElement("button");
  closeBtn.type = "button";
  closeBtn.className = "tcv-toast-close";
  closeBtn.setAttribute("aria-label", "Close message");
  closeBtn.innerHTML = "&times;";
  closeBtn.addEventListener("click", () => toast.remove());

  toast.appendChild(text);
  toast.appendChild(closeBtn);
  container.appendChild(toast);

  window.setTimeout(() => {
    if (toast.parentNode) toast.remove();
  }, 5000);
};

window.tcvRenderSkeleton = function (element, count = 4) {
  if (!element) return;
  const cards = [];
  for (let i = 0; i < count; i += 1) {
    cards.push(
      '<div class="tcv-skeleton-card">' +
        '<div class="tcv-skeleton-box"></div>' +
        '<div class="tcv-skeleton-line is-short"></div>' +
        '<div class="tcv-skeleton-line is-mid"></div>' +
        '<div class="tcv-skeleton-line is-short"></div>' +
      "</div>"
    );
  }
  element.innerHTML = `<div class="tcv-skeleton-wrap" aria-label="Loading">${cards.join("")}</div>`;
};

document.addEventListener("DOMContentLoaded", () => {
  // Sticky header subtle shadow.
  const header = document.querySelector(".tcv-header");
  if (header) {
    const toggleHeaderShadow = () => header.classList.toggle("is-scrolled", window.scrollY > 12);
    toggleHeaderShadow();
    window.addEventListener("scroll", toggleHeaderShadow, { passive: true });
  }

  // Close mobile menu when a link is clicked.
  const navCollapse = document.getElementById("primaryNav");
  if (navCollapse && typeof window.bootstrap !== "undefined") {
    navCollapse.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => {
        if (navCollapse.classList.contains("show")) {
          window.bootstrap.Collapse.getOrCreateInstance(navCollapse).hide();
        }
      });
    });
  }

  // Wire server-rendered toast close buttons and auto-dismiss.
  document.querySelectorAll(".tcv-toast").forEach((toast) => {
    const closeBtn = toast.querySelector(".tcv-toast-close");
    if (closeBtn) closeBtn.addEventListener("click", () => toast.remove());
    const delay = parseInt(toast.dataset.autoDismiss || "5000", 10);
    window.setTimeout(() => {
      if (toast.parentNode) toast.remove();
    }, delay);
  });

  // Show / hide password button on password fields.
  document.querySelectorAll('input[type="password"]').forEach((input) => {
    if (input.closest(".tcv-password-wrap")) return;
    const wrapper = document.createElement("div");
    wrapper.className = "tcv-password-wrap input-group";
    input.parentNode.insertBefore(wrapper, input);
    wrapper.appendChild(input);

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-outline-secondary tcv-password-toggle";
    btn.textContent = "Show";
    btn.setAttribute("aria-label", "Show password");
    btn.addEventListener("click", () => {
      const showing = input.type === "text";
      input.type = showing ? "password" : "text";
      btn.textContent = showing ? "Show" : "Hide";
      btn.setAttribute("aria-label", showing ? "Show password" : "Hide password");
    });
    wrapper.appendChild(btn);
  });

  // Clear friendly client-side validation messages + double-submit guard.
  document.querySelectorAll("form[data-guard-submit]").forEach((form) => {
    let submitting = false;

    const getErrorEl = (input) => {
      const id = `client-err-${input.name || input.id}`;
      let el = form.querySelector(`[data-err-for="${id}"]`);
      if (!el) {
        el = document.createElement("div");
        el.className = "invalid-feedback d-block";
        el.dataset.errFor = id;
        const container = input.closest(".mb-3") || input.parentNode;
        container.appendChild(el);
      }
      return el;
    };

    const clearFieldError = (input) => {
      const id = `client-err-${input.name || input.id}`;
      const el = form.querySelector(`[data-err-for="${id}"]`);
      if (el) el.remove();
      input.classList.remove("is-invalid");
    };

    form.querySelectorAll("input, textarea, select").forEach((input) => {
      input.addEventListener("input", () => clearFieldError(input));
    });

    form.addEventListener("submit", (event) => {
      if (submitting) {
        event.preventDefault();
        return;
      }

      let hasError = false;
      form.querySelectorAll("input, textarea, select").forEach((input) => {
        if (input.type === "hidden" || input.type === "submit") return;
        clearFieldError(input);
        const val = (input.value || "").trim();
        let msg = "";

        if (input.hasAttribute("required") && !val) {
          msg = "This field is required.";
        } else if (input.type === "email" && val && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val)) {
          msg = "Enter a valid email address, like name@example.com.";
        } else if (input.name === "phone" && val && !/^(\+91[\s-]?)?[6-9]\d{9}$/.test(val)) {
          msg = "Enter a valid 10-digit Indian mobile number.";
        } else if (input.hasAttribute("minlength") && val.length < parseInt(input.getAttribute("minlength"), 10)) {
          msg = `Please enter at least ${input.getAttribute("minlength")} characters.`;
        }

        if (msg) {
          hasError = true;
          input.classList.add("is-invalid");
          getErrorEl(input).textContent = msg;
        }
      });

      // Confirm password match check (Sign Up / Reset Password / Change Password).
      const pw1 = form.querySelector('input[name="password1"], input[name="new_password1"]');
      const pw2 = form.querySelector('input[name="password2"], input[name="new_password2"]');
      if (pw1 && pw2 && pw1.value && pw2.value && pw1.value !== pw2.value) {
        hasError = true;
        pw2.classList.add("is-invalid");
        getErrorEl(pw2).textContent = "Passwords do not match. Please type the same password.";
      }

      if (hasError) {
        event.preventDefault();
        event.stopPropagation();
        window.tcvToast("Please fix the marked fields and try again.", "error");
        return;
      }

      submitting = true;
      const btn = form.querySelector('button[type="submit"]');
      if (btn) {
        btn.disabled = true;
        btn.textContent = btn.dataset.loadingText || "Saving...";
      }
    });
  });
});
