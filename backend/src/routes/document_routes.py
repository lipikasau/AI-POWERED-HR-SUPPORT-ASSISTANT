from flask import Blueprint
from src.auth.decorators import admin_required, token_required
from src.controllers.document_controller import (
    delete_document,
    get_document,
    list_documents,
    upload_document,
)

documents_bp = Blueprint("documents", __name__, url_prefix="/api/documents")

documents_bp.post("/upload")(admin_required(upload_document))
documents_bp.get("")(token_required(list_documents))
documents_bp.get("/<int:doc_id>")(token_required(get_document))
documents_bp.delete("/<int:doc_id>")(admin_required(delete_document))
