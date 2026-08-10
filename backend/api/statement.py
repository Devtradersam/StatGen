from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from schemas.statement import StatementExportRequest, StatementRequest
from services.ledger_exporter import LedgerExporter
from services.ledger_generator import LedgerGenerator

router = APIRouter(prefix="/statement", tags=["Statement"])


@router.post("/generate")
def generate_statement(request: StatementRequest, db: Session = Depends(get_db)):
    if request.end_date < request.start_date:
        raise HTTPException(status_code=422, detail="End date must be on or after the start date.")

    try:
        result = LedgerGenerator(request, db).generate()
        filename = f"{request.customer_name.strip().replace(' ', '_')}_statement.xlsx"

        return StreamingResponse(
            LedgerExporter().export(request, result["transactions"]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/preview")
def preview_statement(request: StatementRequest, db: Session = Depends(get_db)):
    """Return generated rows for review before they are exported."""
    try:
        return LedgerGenerator(request, db).generate()
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/export")
def export_preview(request: StatementExportRequest):
    """Export precisely the statement the customer reviewed."""
    filename = f"{request.request.customer_name.strip().replace(' ', '_')}_statement.xlsx"
    return StreamingResponse(
        LedgerExporter().export(request.request, request.transactions),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
