"""Register the formal audit tools on the V2 application.

The tool implementations stay in ``legacy_tools`` and keep their original
``/api/<tool>`` paths so the migrated pages can call them directly.
"""
from __future__ import annotations

import sys
from pathlib import Path

from flask import Flask


def register_legacy_audit_tools(app: Flask) -> None:
    """Attach the formal calculation tools."""
    if app.config.get("TESTING"):
        return
    root = Path(__file__).resolve().parents[1] / "legacy_tools"
    root_text = str(root)
    if root_text not in sys.path:
        sys.path.insert(0, root_text)
    from routes.excel_tool import excel_tool_bp
    from routes.invoice_verify import invoice_verify_bp
    from routes.ip_lookup import ip_lookup_bp
    from routes.photo_ps_check import photo_ps_check_bp
    from routes.store_competitor import store_competitor_bp

    app.register_blueprint(ip_lookup_bp, url_prefix="/api/ip-lookup")
    app.register_blueprint(photo_ps_check_bp, url_prefix="/api/photo-ps-check")
    app.register_blueprint(store_competitor_bp, url_prefix="/api/store-competitor")
    app.register_blueprint(invoice_verify_bp, url_prefix="/api/invoice-verify")
    app.register_blueprint(excel_tool_bp, url_prefix="/api/excel-tool")
    upload_limit = 300 * 1024 * 1024
    if int(app.config.get("MAX_CONTENT_LENGTH") or 0) < upload_limit:
        app.config["MAX_CONTENT_LENGTH"] = upload_limit
