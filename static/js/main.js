/* TopClosetVault — Interactive helpers */
document.addEventListener("DOMContentLoaded", () => {
  const header = document.querySelector(".tcv-header");
  if (header) {
    const toggleHeaderShadow = () => {
      header.classList.toggle("is-scrolled", window.scrollY > 12);
    };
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

  // Prevent double form submission on forms marked with data-guard-submit.
  document.querySelectorAll("form[data-guard-submit]").forEach((form) => {
    let submitting = false;
    form.addEventListener("submit", (event) => {
      if (submitting) {
        event.preventDefault();
        return;
      }
      if (!form.checkValidity()) {
        event.preventDefault();
        event.stopPropagation();
        form.classList.add("was-validated");
        return;
      }
      submitting = true;
      const btn = form.querySelector('button[type="submit"]');
      if (btn) {
        btn.disabled = true;
        const loadingLabel = btn.dataset.loadingText || "Saving...";
        btn.textContent = loadingLabel;
      }
    });
  });
});
