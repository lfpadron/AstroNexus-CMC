"""Ticket capabilities are explicit and independent from technical administration."""

OWN_PERMISSIONS = {
    "ticket.create",
    "ticket.create_on_behalf",
    "ticket.view_own",
    "ticket.add_information",
    "ticket.respond_information",
    "ticket.rebound_own",
    "ticket.close_own",
    "ticket.cancel_own",
    "ticket.attachment_upload",
    "ticket.attachment_download",
}
STAFF_PERMISSIONS = {
    "ticket.view_area",
    "ticket.claim",
    "ticket.add_progress",
    "ticket.add_internal_note",
    "ticket.view_internal_notes",
    "ticket.request_information",
}
MANAGER_PERMISSIONS = {
    "ticket.assign",
    "ticket.reclassify",
    "ticket.resolve",
    "ticket.supervise",
    "ticket.export",
}
COORDINATOR_PERMISSIONS = {
    "ticket.view_all",
    "ticket.assign",
    "ticket.transfer",
    "ticket.reclassify",
    "ticket.cancel_authorized",
    "ticket.link_related",
    "ticket.manage_service_areas",
    "ticket.manage_mandates",
    "ticket.restrict_attachment",
}
SUPERVISOR_PERMISSIONS = {"ticket.view_all", "ticket.supervise", "ticket.export"}
TICKET_PERMISSIONS = (
    OWN_PERMISSIONS
    | STAFF_PERMISSIONS
    | MANAGER_PERMISSIONS
    | COORDINATOR_PERMISSIONS
    | SUPERVISOR_PERMISSIONS
    | {"ticket.export_internal"}
)
TICKET_POWERS = {
    "TICKET_CREATE": "Crear tickets en representación",
    "TICKET_RESPOND": "Aportar información en representación",
    "TICKET_REBOUND": "Rechazar soluciones en representación",
    "TICKET_ACCEPT": "Aceptar soluciones en representación",
    "TICKET_CANCEL": "Cancelar solicitudes en representación",
}
ROLE_TICKET_GRANTS = {
    "DOCTOR": OWN_PERMISSIONS,
    "OWNER": OWN_PERMISSIONS,
    "SERVICE_STAFF": OWN_PERMISSIONS | STAFF_PERMISSIONS,
    "AREA_MANAGER": OWN_PERMISSIONS | STAFF_PERMISSIONS | MANAGER_PERMISSIONS,
    "COMMITTEE_MEMBER": OWN_PERMISSIONS | SUPERVISOR_PERMISSIONS,
    "TICKET_COORDINATOR": OWN_PERMISSIONS | COORDINATOR_PERMISSIONS,
    "TICKET_SUPERVISOR": OWN_PERMISSIONS | SUPERVISOR_PERMISSIONS,
}
READ_PERMISSIONS = {
    "ticket.view_own",
    "ticket.view_area",
    "ticket.view_all",
    "ticket.view_internal_notes",
    "ticket.attachment_download",
    "ticket.supervise",
}
