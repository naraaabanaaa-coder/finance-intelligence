"""Endpoint penghapusan akun beserta seluruh datanya (Tahap 17).

- ``DELETE /api/v1/account``
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.api.deps import CurrentUser, SessionDep
from app.models import AuditAction
from app.repositories import account_deletion_repository, audit_log_repository

router = APIRouter(prefix="/account", tags=["akun-pribadi"])


@router.delete(
    "",
    summary="Hapus akun beserta seluruh datanya",
)
def delete_own_account(
    request: Request,
    current_user: CurrentUser,
    session: SessionDep,
) -> dict[str, object]:
    """Hapus akun pengguna saat ini beserta seluruh data terkait."""
    account_deletion_repository.delete_user_and_all_data(session, user_id=current_user.id)

    # Catatan anonim bahwa penghapusan berhasil (tanpa user_id/email).
    audit_log_repository.add_audit_log(
        session,
        user_id=None,
        entity="account",
        entity_id=None,
        action=AuditAction.DELETE,
        changes={"reason": "user_requested_account_deletion"},
        ip_address=request.client.host if request.client else None,
    )
    session.commit()

    return {
        "deleted": True,
        "message": "Akun dan seluruh data terkait telah dihapus.",
    }
