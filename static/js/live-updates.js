/* Live WebSocket updates for TopClosetVault.
 * Automatically reconnects if the connection drops.
 */
(function () {
  if (!window.WebSocket) return;

  const pageType = document.body.dataset.livePage || "generic";
  const productSlug = document.body.dataset.productSlug || "";
  const orderNumber = document.body.dataset.orderNumber || "";
  const consignmentId = document.body.dataset.consignmentId || "";
  const messageRef = document.body.dataset.messageRef || "";
  const noticeEl = document.getElementById("tcv-live-notice");
  const protocol = window.location.protocol === "https:" ? "wss" : "ws";

  let noticeTimer = null;

  function showNotice(text) {
    if (typeof window.tcvToast === "function") {
      window.tcvToast(text, "info");
      return;
    }
    if (!noticeEl) return;
    noticeEl.textContent = text;
    noticeEl.hidden = false;
    window.clearTimeout(noticeTimer);
    noticeTimer = window.setTimeout(() => {
      noticeEl.hidden = true;
    }, 3500);
  }

  async function refreshElement(url, elementId, showSkeleton = false) {
    const target = document.getElementById(elementId);
    if (!target) return false;
    if (showSkeleton && typeof window.tcvRenderSkeleton === "function") {
      window.tcvRenderSkeleton(target, 3);
    }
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
    } catch (_) {}
    return false;
  }

  async function handlePublicUpdate(data) {
    if (!data || data.event !== "content_updated") return;
    const scope = data.scope;
    let updated = false;

    if (scope === "site" || scope === "catalog" || scope === "product") {
      updated = (await refreshElement("/partials/header/", "tcv-header-live")) || updated;
      if (scope === "site" || scope === "catalog") {
        updated = (await refreshElement("/partials/footer/", "tcv-footer-live")) || updated;
      }
    }

    if (pageType === "home" && (scope === "home" || scope === "catalog" || scope === "product" || scope === "site")) {
      updated = (await refreshElement("/partials/home/", "tcv-home-live", true)) || updated;
    }
    if (pageType === "catalog" && (scope === "catalog" || scope === "product")) {
      updated = (await refreshElement(`/catalog/partials/list/${window.location.search || ""}`, "tcv-catalog-live", true)) || updated;
    }
    if (pageType === "product" && productSlug && (scope === "product" || scope === "catalog")) {
      updated = (await refreshElement(`/catalog/partials/detail/${productSlug}/`, "tcv-product-live", true)) || updated;
    }
    if (pageType === "wishlist" && (scope === "product" || scope === "catalog")) {
      updated = (await refreshElement("/accounts/wishlist/partials/items/", "tcv-wishlist-live", true)) || updated;
    }
    if (pageType === "cart" && (scope === "product" || scope === "catalog")) {
      updated = (await refreshElement("/cart/partials/body/", "tcv-cart-live", true)) || updated;
    }

    if (updated) showNotice("Page updated live.");
  }

  async function handleOrderUpdate(data) {
    if (!data || data.event !== "order_updated") return;
    let updated = false;
    if (pageType === "orders") {
      updated = (await refreshElement("/orders/partials/list/", "tcv-orders-live")) || updated;
    }
    if (pageType === "order_detail" && orderNumber && data.order_number === orderNumber) {
      updated = (await refreshElement(`/orders/${orderNumber}/partials/detail/`, "tcv-order-detail-live")) || updated;
    }
    if (updated) showNotice("Order status updated live.");
  }

  function connectSocket(path, onMessage) {
    let retryDelay = 1000;
    function open() {
      const socket = new WebSocket(`${protocol}://${window.location.host}${path}`);
      socket.onopen = () => { retryDelay = 1000; };
      socket.onmessage = (event) => {
        try {
          onMessage(JSON.parse(event.data));
        } catch (_) {}
      };
      socket.onclose = () => {
        window.setTimeout(open, retryDelay);
        retryDelay = Math.min(retryDelay * 2, 15000);
      };
    }
    open();
  }

  async function handleConsignmentUpdate(data) {
    if (!data || data.event !== "consignment_updated") return;
    let updated = false;
    if (pageType === "consignments") {
      updated = (await refreshElement("/consignments/partials/list/", "tcv-consignments-live")) || updated;
    }
    if (pageType === "consignment_detail" && consignmentId && String(data.item_id) === consignmentId) {
      updated = (await refreshElement(`/consignments/${consignmentId}/partials/detail/`, "tcv-consignment-detail-live")) || updated;
    }
    if (updated) showNotice("Item status updated live.");
  }

  async function handleMessageUpdate(data) {
    if (!data || data.event !== "contact_message_updated") return;
    let updated = false;
    if (pageType === "my_messages") {
      updated = (await refreshElement("/my-messages/partials/list/", "tcv-messages-live", true)) || updated;
    }
    if (pageType === "message_detail" && messageRef && data.reference_number === messageRef) {
      updated = (await refreshElement(`/my-messages/${messageRef}/partials/detail/`, "tcv-message-detail-live", true)) || updated;
    }
    if (updated) showNotice(data.has_reply ? "You received a new reply." : "Message status updated.");
  }

  connectSocket("/ws/updates/", handlePublicUpdate);
  if (pageType === "orders" || pageType === "order_detail") {
    connectSocket("/ws/my-orders/", handleOrderUpdate);
  }
  if (pageType === "consignments" || pageType === "consignment_detail") {
    connectSocket("/ws/my-consignments/", handleConsignmentUpdate);
  }
  if (pageType === "my_messages" || pageType === "message_detail") {
    connectSocket("/ws/my-messages/", handleMessageUpdate);
  }
})();
