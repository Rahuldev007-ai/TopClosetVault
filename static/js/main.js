/* TopClosetVault — Global toasts, skeleton loaders & strict real-time input validation */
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

const LETTERS_ONLY_FIELDS = new Set(["name", "first_name", "last_name", "full_name", "city", "state"]);
const DIGITS_ONLY_FIELDS = new Set(["phone", "pincode"]);
const NUMBER_ONLY_FIELDS = new Set(["min_price", "max_price", "expected_price", "price"]);

function getFieldRule(input) {
  const name = (input.name || "").toLowerCase();
  if (input.dataset.rule) return input.dataset.rule;
  if (LETTERS_ONLY_FIELDS.has(name)) return "letters";
  if (DIGITS_ONLY_FIELDS.has(name)) return "digits";
  if (NUMBER_ONLY_FIELDS.has(name) || input.type === "number") return "number";
  if (input.type === "email" || name === "email") return "email";
  return "";
}

function getOrCreateErrorEl(input) {
  const scope = input.closest("form") || document;
  const key = `client-err-${input.name || input.id || Math.random().toString(36).slice(2)}`;
  let el = scope.querySelector(`[data-err-for="${key}"]`);
  if (!el) {
    el = document.createElement("div");
    el.className = "invalid-feedback d-block";
    el.dataset.errFor = key;
    const container = input.closest(".mb-3, .col-12, .col-md-6, .col-6") || input.parentNode;
    container.appendChild(el);
  }
  return el;
}

function clearFieldError(input) {
  const scope = input.closest("form") || document;
  const key = `client-err-${input.name || input.id}`;
  const el = scope.querySelector(`[data-err-for="${key}"]`);
  if (el) el.remove();
  input.classList.remove("is-invalid");
}

function setFieldError(input, message) {
  input.classList.add("is-invalid");
  getOrCreateErrorEl(input).textContent = message;
}

function validateInputValue(input) {
  if (input.type === "hidden" || input.type === "submit" || input.type === "checkbox" || input.type === "radio" || input.type === "file") {
    return true;
  }
  const rule = getFieldRule(input);
  const val = (input.value || "").trim();
  clearFieldError(input);

  if (input.hasAttribute("required") && !val) {
    setFieldError(input, "This field is required.");
    return false;
  }
  if (rule === "letters" && val && /[^A-Za-z\s'.-]/.test(val)) {
    setFieldError(input, "Only letters are allowed — numbers cannot be typed here.");
    return false;
  }
  if (rule === "email" && val && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val)) {
    setFieldError(input, "Enter a valid email address, like name@example.com.");
    return false;
  }
  if (input.name === "phone" && val && !/^(\+91[\s-]?)?[6-9]\d{9}$/.test(val)) {
    setFieldError(input, "Enter a valid 10-digit Indian mobile number.");
    return false;
  }
  if (input.name === "pincode" && val && !/^[1-9]\d{5}$/.test(val)) {
    setFieldError(input, "Enter a valid 6-digit Indian PIN code.");
    return false;
  }
  if (rule === "number" && val && Number(val) < 0) {
    setFieldError(input, "Enter a valid positive number.");
    return false;
  }
  if (input.hasAttribute("minlength") && val.length < parseInt(input.getAttribute("minlength"), 10)) {
    setFieldError(input, `Please enter at least ${input.getAttribute("minlength")} characters.`);
    return false;
  }
  return true;
}

document.addEventListener("DOMContentLoaded", () => {
  // Sticky header shadow.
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

  // Server-rendered toast auto-dismiss & close.
  document.querySelectorAll(".tcv-toast").forEach((toast) => {
    const closeBtn = toast.querySelector(".tcv-toast-close");
    if (closeBtn) closeBtn.addEventListener("click", () => toast.remove());
    window.setTimeout(() => {
      if (toast.parentNode) toast.remove();
    }, parseInt(toast.dataset.autoDismiss || "5000", 10));
  });

  // Show / hide password toggle on all password fields.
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

  // Attach strict real-time key blocking & validation to ALL inputs on the site.
  document.querySelectorAll("form input, form textarea, form select").forEach((input) => {
    if (input.type === "hidden" || input.type === "submit" || input.type === "checkbox" || input.type === "radio" || input.type === "file") {
      return;
    }
    const rule = getFieldRule(input);

    input.addEventListener("keydown", (event) => {
      if (event.ctrlKey || event.metaKey || event.altKey || event.key.length > 1) return;
      if (rule === "letters" && /[0-9]/.test(event.key)) {
        event.preventDefault();
        setFieldError(input, "Only letters are allowed — numbers cannot be typed here.");
      } else if (rule === "digits" && !/[0-9+\s-]/.test(event.key)) {
        event.preventDefault();
        setFieldError(input, "Only numbers are allowed here.");
      } else if (rule === "digits" && input.name === "pincode" && !/[0-9]/.test(event.key)) {
        event.preventDefault();
        setFieldError(input, "Only 6 digits are allowed for PIN code.");
      }
    });

    input.addEventListener("input", () => {
      if (rule === "letters" && /[0-9]/.test(input.value)) {
        input.value = input.value.replace(/[0-9]+/g, "");
        setFieldError(input, "Only letters are allowed — numbers were removed.");
        return;
      }
      if (rule === "digits" && input.name === "pincode" && /[^0-9]/.test(input.value)) {
        input.value = input.value.replace(/[^0-9]+/g, "");
        setFieldError(input, "Only numbers are allowed for PIN code.");
        return;
      }
      if (rule === "digits" && input.name === "phone" && /[^0-9+\s-]/.test(input.value)) {
        input.value = input.value.replace(/[^0-9+\s-]+/g, "");
        setFieldError(input, "Only numbers are allowed for mobile number.");
        return;
      }
      validateInputValue(input);
    });

    input.addEventListener("blur", () => validateInputValue(input));
  });

  // Guard forms against invalid data and double submission.
  document.querySelectorAll("form[data-guard-submit]").forEach((form) => {
    let submitting = false;
    form.addEventListener("submit", (event) => {
      if (submitting) {
        event.preventDefault();
        return;
      }
      let ok = true;
      form.querySelectorAll("input, textarea, select").forEach((input) => {
        if (!validateInputValue(input)) ok = false;
      });
      const pw1 = form.querySelector('input[name="password1"], input[name="new_password1"]');
      const pw2 = form.querySelector('input[name="password2"], input[name="new_password2"]');
      if (pw1 && pw2 && pw1.value && pw2.value && pw1.value !== pw2.value) {
        ok = false;
        setFieldError(pw2, "Passwords do not match. Please type the same password.");
      }
      if (!ok) {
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

  // Show skeleton loader briefly on main content when navigating internal catalog/page links.
  document.querySelectorAll('a[href^="/"]').forEach((link) => {
    if (link.target === "_blank" || link.getAttribute("href").includes("/bill/")) return;
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.defaultPrevented) return;
      const target = document.getElementById("tcv-catalog-live") || document.getElementById("tcv-home-live");
      if (target && link.getAttribute("href").startsWith("/catalog")) {
        window.tcvRenderSkeleton(target, 3);
      }
    });
  });
});

// AJAX add/remove cart without page refresh.
document.addEventListener("submit", async (event) => {
  const form = event.target;
  if (!(form instanceof HTMLFormElement)) return;
  const action = form.getAttribute("action") || "";
  if (!action.includes("/cart/add/") && !action.includes("/cart/remove/")) return;

  event.preventDefault();
  try {
    const resp = await fetch(action, {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "XMLHttpRequest" },
    });
    const data = await resp.json();
    if (data.message && typeof window.tcvToast === "function") {
      window.tcvToast(data.message, data.ok ? "success" : "error");
    }
    if (data.ok) {
      document.querySelectorAll('a[href="/cart/"]').forEach((link) => {
        link.textContent = `Cart (${data.cart_count})`;
      });
      const cartBody = document.getElementById("tcv-cart-live");
      if (cartBody) {
        window.tcvRenderSkeleton(cartBody, 2);
        const htmlResp = await fetch("/cart/partials/body/", { cache: "no-store" });
        if (htmlResp.ok) cartBody.innerHTML = await htmlResp.text();
      }
    }
  } catch (_) {
    form.submit();
  }
});
