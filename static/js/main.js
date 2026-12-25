/* TopClosetVault — Subtle interactive enhancements */
document.addEventListener("DOMContentLoaded", () => {
  const header = document.querySelector(".tcv-header");
  if (header) {
    const toggleHeaderShadow = () => {
      header.classList.toggle("is-scrolled", window.scrollY > 12);
    };
    toggleHeaderShadow();
    window.addEventListener("scroll", toggleHeaderShadow, { passive: true });
  }

  // Close mobile navigation when a link is activated.
  const navCollapse = document.getElementById("primaryNav");
  if (navCollapse && typeof window.bootstrap !== "undefined") {
    const navLinks = navCollapse.querySelectorAll("a");
    navLinks.forEach((link) => {
      link.addEventListener("click", () => {
        if (navCollapse.classList.contains("show")) {
          const instance = window.bootstrap.Collapse.getOrCreateInstance(navCollapse);
          instance.hide();
        }
      });
    });
  }
});
