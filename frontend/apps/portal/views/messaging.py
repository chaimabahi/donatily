from datetime import datetime

from django.contrib import messages
from django.shortcuts import redirect, render

from apps.portal.api_client import APIClient, format_api_errors


def _format_iso_ts(iso_str, short=False):
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(str(iso_str).replace("Z", "+00:00"))
        return dt.strftime("%d/%m %H:%M") if short else dt.strftime("%d/%m/%Y à %H:%M")
    except ValueError:
        return str(iso_str)[:16].replace("T", " ")


def _enrich_conversation(conv, role):
    partner_name = conv.get("merchant_name") if role == "association" else conv.get("association_name")
    partner_phone = conv.get("merchant_phone") if role == "association" else conv.get("association_phone")
    partner_city = conv.get("merchant_city") if role == "association" else conv.get("association_city")

    items = conv.get("items") or []
    items_summary = ", ".join(f"{it.get('product_name', '')} (x{it.get('quantity', 1)})" for it in items)

    msgs = conv.get("messages") or []
    formatted_msgs = []
    for m in msgs:
        formatted_msgs.append({
            **m,
            "display_time": _format_iso_ts(m.get("created_at"), short=False),
        })

    last_msg = formatted_msgs[-1] if formatted_msgs else None
    if last_msg:
        prefix = "Vous : " if last_msg.get("sender_role") == role else ""
        last_preview = f"{prefix}{last_msg.get('content', '')}"
        last_time = _format_iso_ts(last_msg.get("created_at"), short=True)
        sort_key = last_msg.get("created_at") or conv.get("updated_at") or ""
    else:
        last_preview = "Aucun message — démarrer l'échange"
        last_time = _format_iso_ts(conv.get("updated_at") or conv.get("created_at"), short=True)
        sort_key = conv.get("updated_at") or conv.get("created_at") or ""

    return {
        **conv,
        "partner_name": partner_name or "Partenaire",
        "partner_phone": partner_phone or "",
        "partner_city": partner_city or "",
        "items_summary": items_summary,
        "messages": formatted_msgs,
        "last_preview": last_preview,
        "last_time": last_time,
        "_sort_key": sort_key,
    }


def render_messagerie(request, role):
    """Shared inbox & direct chat view for association and merchant roles."""
    client = APIClient(request)
    route_name = "association-messages" if role == "association" else "merchant-messages"

    if request.method == "POST":
        res_id = request.POST.get("reservation_id")
        content = request.POST.get("content", "").strip()
        if not res_id:
            messages.error(request, "Sélectionnez une conversation valide.")
            return redirect(route_name)
        if not content:
            messages.error(request, "Le message ne peut pas être vide.")
            return redirect(f"{request.path}?res={res_id}")

        code, resp = client.post(
            f"/api/reservations/{res_id}/messages/",
            json={"content": content},
        )
        if code == 201:
            messages.success(request, "Message envoyé.")
        else:
            messages.error(request, format_api_errors(resp))
        return redirect(f"{request.path}?res={res_id}")

    _, data = client.get("/api/reservations/", params={"page_size": 50})
    all_reservations = data.get("results", []) if isinstance(data, dict) else []

    conversations = [
        _enrich_conversation(res, role)
        for res in all_reservations
        if res.get("status") in ("accepted", "collected")
    ]
    conversations.sort(key=lambda c: c["_sort_key"], reverse=True)

    accepted_count = sum(1 for c in conversations if c.get("status") == "accepted")
    collected_count = sum(1 for c in conversations if c.get("status") == "collected")
    pending_count = sum(1 for res in all_reservations if res.get("status") == "pending")

    selected_id = request.GET.get("res")
    active_conv = None
    if selected_id:
        for conv in conversations:
            if str(conv.get("id")) == str(selected_id):
                active_conv = conv
                break
    if active_conv is None and conversations:
        active_conv = conversations[0]

    context = {
        "role": role,
        "conversations": conversations,
        "active_conv": active_conv,
        "accepted_count": accepted_count,
        "collected_count": collected_count,
        "pending_count": pending_count,
    }
    return render(request, "components/messagerie.html", context)
