import os
from flask import current_app, g, jsonify, request
from sqlalchemy import or_
from src.database import db
from src.models.document import Document, DocumentChunk
from src.schema_migration import compute_content_hash
from src.services.document_processor import (
    extract_text_from_file,
    save_uploaded_file,
    split_text_into_chunks,
)
from src.services.embedding_service import embedding_service
from src.utils.errors import APIError
from src.utils.validators import get_file_extension, sanitize_text


def upload_document():
    if "file" not in request.files:
        raise APIError("Missing file field in multipart form upload.", 400)

    file_obj = request.files["file"]
    category = sanitize_text(request.form.get("category") or "General", 80) or "General"

    original_name, stored_name, saved_path, file_size = save_uploaded_file(
        file_obj, current_app.config["UPLOAD_FOLDER"]
    )
    file_type = get_file_extension(original_name)

    try:
        extracted_text = extract_text_from_file(saved_path, file_type)
    except Exception:
        if os.path.exists(saved_path):
            os.remove(saved_path)
        raise

    if not extracted_text or len(extracted_text.strip()) < 10:
        if os.path.exists(saved_path):
            os.remove(saved_path)
        raise APIError(
            "No readable text could be extracted from the uploaded file.", 400
        )

    # Duplicate detection via SHA-256 hash of normalized extracted text
    content_hash = compute_content_hash(extracted_text)
    existing_dup = Document.query.filter_by(content_hash=content_hash).first()
    if existing_dup:
        if os.path.exists(saved_path):
            os.remove(saved_path)
        raise APIError(
            f"Duplicate document detected. Identical content already exists as '{existing_dup.filename}'.",
            409,
            details={"duplicate_document_id": existing_dup.id, "duplicate_filename": existing_dup.filename},
        )

    chunks = split_text_into_chunks(extracted_text)

    document = Document(
        filename=original_name,
        stored_filename=stored_name,
        category=category,
        file_type=file_type,
        file_size=file_size,
        content_hash=content_hash,
        is_demo=False,
        uploaded_by=g.current_user.id,
        extracted_text=extracted_text,
    )
    db.session.add(document)
    db.session.flush()

    for idx, chunk_content in enumerate(chunks):
        db.session.add(
            DocumentChunk(
                document_id=document.id,
                chunk_index=idx,
                content=chunk_content,
            )
        )

    db.session.commit()
    # Compute & persist dense semantic vectors for search
    embedding_service.index_document_chunks(document.id)
    return (
        jsonify(
            {
                "message": "Document uploaded, chunked, and indexed with semantic embeddings.",
                "document": document.to_dict(include_text=True),
                "embedding_status": embedding_service.get_status(),
            }
        ),
        201,
    )


def list_documents():
    search = sanitize_text(request.args.get("search") or "", 120)
    category = sanitize_text(request.args.get("category") or "", 80)

    query = Document.query
    if category and category.lower() != "all":
        query = query.filter(Document.category == category)
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            or_(
                Document.filename.ilike(like_term),
                Document.category.ilike(like_term),
                Document.extracted_text.ilike(like_term),
            )
        )

    docs = query.order_by(Document.upload_date.desc(), Document.id.desc()).all()
    categories = sorted({row[0] for row in db.session.query(Document.category).distinct().all()})

    return (
        jsonify(
            {
                "documents": [d.to_dict(include_text=False) for d in docs],
                "categories": categories,
                "total": len(docs),
                "embedding_status": embedding_service.get_status(),
            }
        ),
        200,
    )


def get_document(doc_id: int):
    document = db.session.get(Document, doc_id)
    if not document:
        raise APIError("Document not found.", 404)
    return jsonify({"document": document.to_dict(include_text=True)}), 200


def delete_document(doc_id: int):
    document = db.session.get(Document, doc_id)
    if not document:
        raise APIError("Document not found.", 404)

    stored_name = document.stored_filename
    db.session.delete(document)
    db.session.commit()
    # Refresh local semantic vector space after document deletion
    embedding_service.rebuild_local_vectors(force=True)

    if stored_name:
        file_path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored_name)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass

    return jsonify({"message": "Document deleted successfully."}), 200
