"""Explicit document grants; account administration does not grant document access."""

VIEW = {"document.view", "document.acknowledge"}
READ_PERMISSIONS = VIEW | {
    "document.history",
    "document.manage_drafts",
    "document.preview_audience",
    "document.metrics",
    "document.export_aggregate",
    "document.export_nominal",
}
DOCUMENT_PERMISSIONS = READ_PERMISSIONS | {
    "document.manage_categories",
    "document.edit",
    "document.approve",
    "document.publish",
    "document.revoke",
    "document.restrict",
    "document.view_restricted",
}
ROLE_DOCUMENT_GRANTS = {
    "OWNER": VIEW,
    "DOCTOR": VIEW,
    "SERVICE_STAFF": VIEW,
    "AREA_MANAGER": VIEW,
    "PUBLISHER": VIEW
    | {"document.manage_drafts", "document.edit", "document.preview_audience", "document.publish"},
    "COMMITTEE_MEMBER": VIEW
    | {"document.history", "document.metrics", "document.export_aggregate"},
    "TICKET_COORDINATOR": VIEW,
    "TICKET_SUPERVISOR": VIEW,
    "DOCUMENT_EDITOR": VIEW
    | {"document.manage_drafts", "document.edit", "document.preview_audience"},
    "DOCUMENT_APPROVER": VIEW
    | {"document.manage_drafts", "document.preview_audience", "document.approve"},
    "DOCUMENT_SUPERVISOR": VIEW
    | {
        "document.history",
        "document.metrics",
        "document.export_aggregate",
        "document.export_nominal",
    },
    "DOCUMENT_CUSTODIAN": VIEW
    | {
        "document.manage_categories",
        "document.manage_drafts",
        "document.preview_audience",
        "document.history",
        "document.revoke",
        "document.restrict",
        "document.view_restricted",
    },
}
ROLE_LABELS = {
    "DOCUMENT_EDITOR": "Preparación documental",
    "DOCUMENT_APPROVER": "Aprobación documental",
    "DOCUMENT_SUPERVISOR": "Supervisión documental",
    "DOCUMENT_CUSTODIAN": "Custodia documental",
}
