"""FastAPI service for single-record fills (e.g. called from a web enrollment form)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from .automap import suggest_mapping
from .fields import discover_fields
from .filler import fill_pdf
from .mapping import MappingConfig
from .validation import has_errors, process_row


class FillRequest(BaseModel):
    row: dict[str, Any] = Field(..., description="One record, keyed by source column name")
    flatten: bool | None = None


class AutomapRequest(BaseModel):
    columns: list[str]
    threshold: float = 0.6


def create_app(config: MappingConfig | str | Path) -> FastAPI:
    cfg = config if isinstance(config, MappingConfig) else MappingConfig.load(config)
    pdf_fields = discover_fields(cfg.template)
    template_bytes = Path(cfg.template).read_bytes()
    app = FastAPI(title="PDF Form Auto-Filler", version="1.0.0")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "template": Path(cfg.template).name, "fields": len(pdf_fields)}

    @app.get("/fields")
    def fields() -> list[dict]:
        return [f.to_dict() for f in pdf_fields.values()]

    @app.post("/fill")
    def fill(req: FillRequest):
        values, issues = process_row(cfg, req.row, pdf_fields, row_number=1)
        if has_errors(issues):
            return JSONResponse(status_code=422,
                                content={"detail": "validation failed", "issues": [i.to_dict() for i in issues]})
        flatten = cfg.flatten if req.flatten is None else req.flatten
        pdf = fill_pdf(template_bytes, values, flatten=flatten)
        warnings = [i for i in issues if i.severity == "warning"]
        return Response(content=pdf, media_type="application/pdf",
                        headers={"X-Warnings": str(len(warnings)),
                                 "Content-Disposition": 'attachment; filename="filled.pdf"'})

    @app.post("/automap")
    def automap(req: AutomapRequest) -> list[dict]:
        sug = suggest_mapping(req.columns, list(pdf_fields), threshold=req.threshold)
        return [{"column": s.column, "field": s.field, "score": s.score, "confidence": s.confidence} for s in sug]

    return app
