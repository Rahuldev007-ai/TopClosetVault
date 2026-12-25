/* Live WebSocket updates for TopClosetVault.
 * Automatically reconnects if the connection drops.
 */
(function () {
  if (!window.WebSocket) return;

  const pageType = document.body.dataset.livePage || "generic";
  const productSlug = document.body.dataset.productSlug || "";
  const noticeEl = document.getElementById("tcv-live-notice");
  const protocol = window.location.protocol === "https:" ? "wss" : "ws";
  const wsUrl = `${protocol}://${window.location.host}/ws/updates/`;

  let retryDelay = 1000;
  let noticeTimer = null;

  function showNotice(text) {
    if (!noticeEl) return;
    noticeEl.textContent = text;
    noticeEl.hidden = false;
    window.clearTimeout(noticeTimer);
    noticeTimer = window.setTimeout(() => {
      noticeEl.hidden = true;
    }, 3500);
  }

  async function refreshElement(url, elementId) {
    const target = document.getElementById(elementId);
    if (!target) return false;
    try {
      const response = await fetch(url, {
        headers: { "X-Requested-With": "XMLHttpRequest" },
        cache: "no-store",
      });
      const html = await response.text();
      if (response.ok || response.status === 404) {
        target.innerHTML = html;
        return true;
      }
    } catch (_) {
      // Ignore temporary fetch failures.
    }
    return false;
  }

  async function handleUpdate(data) {
    if (!data || data.event !== "content_updated") return;

    const scope = data.scope;
    let updated = false;

    if (scope === "site" || scope === "catalog") {
      const h = await refreshElement("/partials/header/", "tcv-header-live");
      const f = await refreshElement("/partials/footer/", "tcv-footer-live");
      updated = updated || h || f;
    }

    if (pageType === "home" && (scope === "home" || scope === "catalog" || scope === "product" || scope === "site")) {
      updated = (await refreshElement("/partials/home/", "tcv-home-live")) || updated;
    }

    if (pageType === "catalog" && (scope === "catalog" || scope === "product")) {
      const query = window.location.search || "";
      updated = (await refreshElement(`/catalog/partials/list/${query}`, "tcv-catalog-live")) || updated;
    }

    if (pageType === "product" && productSlug && (scope === "product" || scope === "catalog")) {
      updated = (await refreshElement(`/catalog/partials/detail/${productSlug}/`, "tcv-product-live")) || updated;
    }

    if (pageType === "wishlist" && (scope === "product" || scope === "catalog")) {
      updated = (await refreshElement("/accounts/wishlist/partials/items/", "tcv-wishlist-live")) || updated;
    }

    if (updated) {
      showNotice("Page updated live.");
    }
  }

  function connect() {
    const socket = new WebSocket(wsUrl);

    socket.onopen = () => {
      retryDelay = 1000;
    };

    socket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        handleUpdate(data);
      } catch (_) {}
    };

    socket.onclose = () => {
      window.setTimeout(connect, retryDelay);
      retryDelay = Math.min(retryDelay * 2, 15000);
    };
  }

  connect();
})();
