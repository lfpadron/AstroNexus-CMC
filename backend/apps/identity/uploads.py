"""Bounded uploads stay in memory until encrypted private storage is prepared."""

import io
from typing import Any

from django.core.exceptions import RequestDataTooBig
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.core.files.uploadhandler import FileUploadHandler

from apps.real_estate.excel import MAX_FILE


class BoundedMemoryUploadHandler(FileUploadHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.total = 0
        self.files = 0
        self.current_size = 0
        self.ticket_upload = bool(
            self.request and self.request.path.startswith(("/portal/tickets/", "/api/v1/tickets/"))
        )
        self.document_upload = bool(
            self.request
            and self.request.path.startswith(("/portal/documents/", "/api/v1/documents/"))
        )
        self.buffer = io.BytesIO()

    def new_file(self, *args: Any, **kwargs: Any) -> None:
        super().new_file(*args, **kwargs)
        self.files += 1
        if self.files > (5 if self.ticket_upload or self.document_upload else 1):
            raise RequestDataTooBig("Se excedió la cantidad de archivos permitida por operación.")
        self.current_size = 0
        self.buffer = io.BytesIO()

    def receive_data_chunk(self, raw_data: bytes, start: int) -> None:
        self.total += len(raw_data)
        self.current_size += len(raw_data)
        maximum = (
            25 * 1024 * 1024
            if self.document_upload
            else 10 * 1024 * 1024
            if self.ticket_upload
            else MAX_FILE
        )
        total_maximum = (
            100 * 1024 * 1024
            if self.document_upload
            else maximum * (5 if self.ticket_upload else 1)
        )
        if self.current_size > maximum or self.total > total_maximum:
            raise RequestDataTooBig("El archivo excede el límite.")
        self.buffer.write(raw_data)

    def file_complete(self, file_size: int) -> InMemoryUploadedFile:
        self.buffer.seek(0)
        return InMemoryUploadedFile(
            self.buffer,
            self.field_name,
            self.file_name,
            self.content_type,
            file_size,
            self.charset,
            self.content_type_extra,
        )
