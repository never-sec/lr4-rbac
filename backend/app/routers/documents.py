"""Роутер ресурсов (документов). Каждое действие защищено правом роли."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..logging_conf import log_event
from ..models import Document, User
from ..rbac import DOCUMENTS_CREATE, DOCUMENTS_DELETE, DOCUMENTS_READ, DOCUMENTS_UPDATE, require_permission
from ..schemas import DocumentCreate, DocumentOut, DocumentUpdate

router = APIRouter(prefix="/api/documents", tags=["documents"])


def document_to_out(document: Document) -> DocumentOut:
    return DocumentOut(
        id=document.id,
        title=document.title,
        body=document.body,
        owner_id=document.owner_id,
        owner_login=document.owner.login if document.owner else "",
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


@router.get("", response_model=list[DocumentOut])
def list_documents(
    current_user: User = Depends(require_permission(DOCUMENTS_READ)),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    documents = db.scalars(
        select(Document).options(joinedload(Document.owner)).order_by(Document.id)
    ).all()
    log_event(logging.INFO, "documents_listed", login=current_user.login, count=len(documents))
    return [document_to_out(document) for document in documents]


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def create_document(
    payload: DocumentCreate,
    current_user: User = Depends(require_permission(DOCUMENTS_CREATE)),
    db: Session = Depends(get_db),
) -> DocumentOut:
    document = Document(title=payload.title, body=payload.body, owner_id=current_user.id)
    db.add(document)
    db.commit()
    db.refresh(document)
    log_event(
        logging.INFO,
        "document_created",
        login=current_user.login,
        document_id=document.id,
    )
    return document_to_out(document)


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(
    document_id: int,
    payload: DocumentUpdate,
    current_user: User = Depends(require_permission(DOCUMENTS_UPDATE)),
    db: Session = Depends(get_db),
) -> DocumentOut:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Документ не найден")

    if payload.title is not None:
        document.title = payload.title
    if payload.body is not None:
        document.body = payload.body
    db.commit()
    db.refresh(document)
    log_event(
        logging.INFO,
        "document_updated",
        login=current_user.login,
        document_id=document.id,
        roles=",".join(current_user.role_names),
    )
    return document_to_out(document)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int,
    current_user: User = Depends(require_permission(DOCUMENTS_DELETE)),
    db: Session = Depends(get_db),
) -> None:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Документ не найден")

    db.delete(document)
    db.commit()
    log_event(
        logging.INFO,
        "document_deleted",
        login=current_user.login,
        document_id=document_id,
        roles=",".join(current_user.role_names),
    )
