// Donatily Frontend Interactive Utilities

document.addEventListener("DOMContentLoaded", function () {
    // Auto-dismiss alerts after 5 seconds
    const alerts = document.querySelectorAll(".alert-dismissible");
    alerts.forEach((alert) => {
        setTimeout(() => {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
            if (bsAlert) bsAlert.close();
        }, 5000);
    });

    // Confirmation dialogues for critical actions
    const confirmButtons = document.querySelectorAll("[data-confirm]");
    confirmButtons.forEach((btn) => {
        btn.addEventListener("click", function (e) {
            if (document.body.dataset.partnerPending === "true") {
                return;
            }
            const message = this.getAttribute("data-confirm") || "Êtes-vous sûr de vouloir continuer ?";
            if (!confirm(message)) {
                e.preventDefault();
            }
        });
    });

    // Lock all write/create/edit/delete action controls and show clear alert modal if clicked while pending approval
    if (document.body.dataset.partnerPending === "true") {
        const modalEl = document.getElementById("pendingApprovalModal");
        const showPendingAlert = (e) => {
            e.preventDefault();
            e.stopImmediatePropagation();
            if (modalEl && window.bootstrap) {
                bootstrap.Modal.getOrCreateInstance(modalEl).show();
            } else {
                alert("Action bloquée : vous ne pouvez rien faire tant que l'administrateur n'a pas approuvé votre compte.");
            }
        };

        const lockEl = (el) => {
            if (el.dataset.pendingLocked === "1") return;
            el.dataset.pendingLocked = "1";
            el.classList.add("pending-action-locked");
            el.setAttribute("aria-disabled", "true");
            el.setAttribute("title", "Action bloquée : compte en attente d'approbation par l'administrateur");
            el.addEventListener("click", showPendingAlert, true);
        };

        document.querySelectorAll('.dashboard-body form[method="post"], .dashboard-body form[method="POST"]').forEach((form) => {
            form.addEventListener("submit", showPendingAlert, true);
            form.querySelectorAll('button[type="submit"], button:not([type]), input[type="submit"]').forEach(lockEl);
        });

        document.querySelectorAll('.dashboard-body a[href*="/new/"], .dashboard-body a[href*="/edit/"], .dashboard-body a[href*="/delete/"], .dashboard-body a[href*="/create"], .dashboard-body button[data-bs-toggle="modal"], .dashboard-body button[data-bs-toggle="collapse"]').forEach(lockEl);
    }

    // Live polling for unread notifications badge
    const notifBadge = document.getElementById("nav-notif-badge");
    if (notifBadge) {
        const pollUnread = async () => {
            try {
                const res = await fetch("/notifications/unread-count/", { credentials: "same-origin" });
                if (!res.ok) return;
                const data = await res.json();
                const count = Number(data.unread || 0);
                if (count > 0) {
                    notifBadge.textContent = count;
                    notifBadge.classList.remove("d-none");
                } else {
                    notifBadge.textContent = "0";
                    notifBadge.classList.add("d-none");
                }
            } catch (e) {
                // ignore transient network errors
            }
        };
        setInterval(pollUnread, 15000);
    }

    // Auto-scroll chat containers to bottom
    document.querySelectorAll(".chat-stream-box, .messagerie-messages").forEach((box) => {
        box.scrollTop = box.scrollHeight;
    });
});
