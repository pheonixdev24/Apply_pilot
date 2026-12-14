from pathlib import Path

ALLOWED_EXTENSIONS = {".pdf": "pdf", ".docx": "docx"}


class UploadRejected(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_upload(filename: str, content: bytes, max_bytes: int) -> str:
    extension = Path(filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise UploadRejected("Only PDF and DOCX files are accepted.", 415)
    if len(content) == 0:
        raise UploadRejected("The uploaded file is empty.")
    if len(content) > max_bytes:
        raise UploadRejected(f"The file is larger than the {max_bytes // (1024 * 1024)} MB limit.", 413)
    file_type = ALLOWED_EXTENSIONS[extension]
    if file_type == "pdf" and not content.startswith(b"%PDF-"):
        raise UploadRejected("The file does not look like a real PDF.", 415)
    if file_type == "docx" and not content.startswith(b"PK\x03\x04"):
        raise UploadRejected("The file does not look like a real DOCX document.", 415)
    return file_type
