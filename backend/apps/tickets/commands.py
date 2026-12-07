"""Shared explicit action dispatch for web and API; no generic object mutation."""

from collections.abc import Callable
from typing import Any

from django.core.exceptions import PermissionDenied
from django.utils import timezone

from apps.identity.authorization import AccessContext

from . import attachments, services
from .authorization import is_requester, require_ticket, ticket_transaction
from .models import ServiceTicket


def action_allowed(context: AccessContext, ticket: ServiceTicket, action: str) -> bool:
    own = is_requester(context, ticket)
    permissions = {
        "claim": "ticket.claim",
        "assign": "ticket.assign",
        "transfer": "ticket.transfer",
        "priority": "ticket.reclassify",
        "progress": "ticket.add_information" if own else "ticket.add_progress",
        "internal-note": "ticket.add_internal_note",
        "request-information": "ticket.request_information",
        "respond-information": "ticket.respond_information",
        "finish-information": "ticket.request_information",
        "resolve": "ticket.resolve",
        "rebound": "ticket.rebound_own",
        "accept": "ticket.close_own",
        "cancel": "ticket.cancel_own"
        if own and ticket.state == "OPEN"
        else "ticket.cancel_authorized",
        "relate": "ticket.link_related",
        "upload": "ticket.attachment_upload",
        "restrict": "ticket.restrict_attachment",
    }
    if action not in permissions:
        return False
    if ticket.state in {"CLOSED", "CANCELLED"} and action not in {"restrict"}:
        return False
    if action in {
        "claim",
        "assign",
        "transfer",
        "progress",
        "internal-note",
        "upload",
    } and ticket.state not in {"OPEN", "IN_PROGRESS"}:
        return False
    if (
        action in {"request-information", "respond-information", "finish-information", "resolve"}
        and ticket.state != "IN_PROGRESS"
    ):
        return False
    if action in {"accept", "rebound"} and (
        ticket.state != "RESOLVED"
        or ticket.close_deadline is None
        or timezone.now() >= ticket.close_deadline
    ):
        return False
    if action == "claim":
        from .queries import active_primary

        if active_primary().filter(ticket=ticket).exists():
            return False
    own_action = (
        action in {"respond-information", "accept", "rebound"}
        or action == "progress"
        and own
        or action == "cancel"
        and own
        and ticket.state == "OPEN"
    )
    power = (
        {
            "progress": "TICKET_RESPOND",
            "respond-information": "TICKET_RESPOND",
            "accept": "TICKET_ACCEPT",
            "rebound": "TICKET_REBOUND",
            "cancel": "TICKET_CANCEL",
        }.get(action)
        if own_action
        else None
    )
    try:
        require_ticket(
            context, ticket, permissions[action], own=own_action, power=power, recent=False
        )
    except PermissionDenied:
        return False
    return True


def execute(
    context: AccessContext, ticket: ServiceTicket, action: str, values: dict[str, Any]
) -> Any:
    data = {
        key: value for key, value in values.items() if key not in {"confirm", "expected_version"}
    }
    with ticket_transaction(
        context, ticket.id, expected_version=values["expected_version"]
    ) as current:
        if not action_allowed(context, current, action):
            raise PermissionDenied("La operación no está disponible en su ámbito o estado actual.")
        target = (context, ticket.id)
        functions: dict[str, Callable[..., Any]] = {
            "claim": services.assign_ticket,
            "assign": services.assign_ticket,
            "transfer": services.transfer,
            "priority": services.reclassify,
            "request-information": services.request_information,
            "respond-information": services.respond_information,
            "finish-information": services.finish_information,
            "resolve": services.resolve,
            "rebound": services.rebound,
            "accept": services.accept,
            "cancel": services.cancel,
            "relate": services.relate,
        }
        if action in functions:
            return functions[action](*target, **data)
        if action in {"progress", "internal-note"}:
            return services.add_entry(*target, internal=action == "internal-note", **data)
        if action == "upload":
            files = [(item.name, item.read(), item.content_type or "") for item in data["files"]]
            uploads = attachments.stage_files(*target, files, visibility=data["visibility"])
            return attachments.publish_files(
                *target, [item.id for item in uploads], caption=data["caption"]
            )
        if action == "restrict":
            return attachments.restrict(*target, **data)
        raise PermissionDenied("Operación no definida.")
