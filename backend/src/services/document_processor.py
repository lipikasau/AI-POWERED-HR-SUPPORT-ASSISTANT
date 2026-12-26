import os
import re
import uuid
from pypdf import PdfReader
from werkzeug.utils import secure_filename
from src.utils.errors import APIError
from src.utils.validators import get_file_extension, is_allowed_file


def extract_text_from_txt(file_path: str) -> str:
    encodings = ["utf-8", "utf-8-sig", "latin-1"]
    for enc in encodings:
        try:
            with open(file_path, "r", encoding=enc) as fh:
                return fh.read().strip()
        except UnicodeDecodeError:
            continue
    raise APIError("Unable to decode text file. Please upload UTF-8 encoded text.", 400)


def extract_text_from_pdf(file_path: str) -> str:
    try:
        reader = PdfReader(file_path)
        pages = []
        for page in reader.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                pages.append(page_text.strip())
        return "\n\n".join(pages).strip()
    except Exception as exc:
        raise APIError(f"Failed to extract text from PDF file: {exc}", 400) from exc


def extract_text_from_file(file_path: str, file_type: str) -> str:
    if file_type == "txt":
        return extract_text_from_txt(file_path)
    if file_type == "pdf":
        return extract_text_from_pdf(file_path)
    raise APIError(f"Unsupported file type: .{file_type}. Only PDF and TXT are allowed.", 400)


def split_text_into_chunks(
    text: str, chunk_size: int = 750, overlap: int = 120
) -> list[str]:
    """Split extracted document text into overlapping chunks preserving section boundaries."""
    normalized = re.sub(r"\r\n?", "\n", (text or "")).strip()
    if not normalized:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", normalized) if p.strip()]
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(para) > chunk_size:
            if current:
                chunks.append(current.strip())
                current = ""
            # Split oversized paragraph by sentence/word window
            start = 0
            while start < len(para):
                end = min(len(para), start + chunk_size)
                piece = para[start:end].strip()
                if piece:
                    chunks.append(piece)
                if end >= len(para):
                    break
                start = max(start + 1, end - overlap)
            continue

        candidate = f"{current}\n\n{para}".strip() if current else para
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current.strip())
            tail = current[-overlap:].strip() if overlap > 0 and len(current) > overlap else ""
            current = f"{tail}\n\n{para}".strip() if tail and len(tail) + len(para) < chunk_size else para

    if current.strip():
        chunks.append(current.strip())

    return chunks


def save_uploaded_file(file_storage, upload_folder: str) -> tuple[str, str, str, int]:
    """Validate and save an uploaded PDF/TXT file safely."""
    if not file_storage or not file_storage.filename:
        raise APIError("No file provided.", 400)

    original_name = secure_filename(file_storage.filename)
    if not original_name or not is_allowed_file(original_name):
        raise APIError("Invalid file type. Only PDF (.pdf) and Text (.txt) files are allowed.", 400)

    file_type = get_file_extension(original_name)
    os.makedirs(upload_folder, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}_{original_name}"
    saved_path = os.path.join(upload_folder, stored_name)
    file_storage.save(saved_path)
    file_size = os.path.getsize(saved_path)

    if file_size == 0:
        os.remove(saved_path)
        raise APIError("Uploaded file is empty.", 400)

    return original_name, stored_name, saved_path, file_size
