"""The document vault (version 5.0): prescriptions, discharge papers, scans, vaccination cards and
old reports, kept with the health record.

- Only PDF, JPEG and PNG files, recognised by their first bytes (not by the file name), up to 6 MB.
- Every file is encrypted (AES-256-GCM, fieldcrypt.enc_bytes) before it is stored in the database,
  so backups and a host without its own disk work the same way.
- Files are always downloaded as attachments, never shown inside a page, so a crafted file can't run.
- A document can be private: hospitals see it only when the patient allows private records for a visit.
- Hospitals see documents when a request includes the "documents" section; every download is logged.
"""
from datetime import date, datetime

from flask import Blueprint, Response, abort, flash, g, redirect, render_template, request, url_for

from app import flash_done, login_required
from db import commit, execute, insert, query, query_one
from fieldcrypt import dec_bytes, enc, enc_bytes
from logic import clean_text, parse_date

bp = Blueprint("docs", __name__)
MAX_BYTES = 6 * 1024 * 1024
MAX_PER_PERSON = 200
CATEGORIES = {"prescription": "Prescription", "discharge": "Discharge summary", "lab": "Lab report",
              "imaging": "Scan or X-ray report", "vaccination": "Vaccination card", "other": "Other"}
KINDS = ((b"%PDF-", "application/pdf", "pdf"), (b"\x89PNG\r\n\x1a\n", "image/png", "png"), (b"\xff\xd8\xff", "image/jpeg", "jpg"))
EXT = {mime: ext for _, mime, ext in KINDS}


def sniff(data):
    """(mime type, extension) from the file's first bytes, or (None, None)."""
    for magic, mime, ext in KINDS:
        if data.startswith(magic):
            return mime, ext
    return None, None


def documents_of(user_id, include_private=True):
    return query("""SELECT document_id, category, title, doc_date, mime, size_bytes, is_sensitive, created_at FROM documents
                    WHERE user_id = %s AND (is_sensitive = FALSE OR %s) ORDER BY doc_date IS NULL, doc_date DESC, document_id DESC""",
                 (user_id, include_private))


def file_response(doc_id, user_id, include_private=True):
    """The decrypted file as a download, or 404."""
    row = query_one("""SELECT document_id, mime, content, is_sensitive FROM documents WHERE document_id = %s AND user_id = %s""",
                    (doc_id, user_id))
    if row is None or (row["is_sensitive"] and not include_private):
        abort(404)
    data = dec_bytes(row["content"])
    if data is None:
        abort(410, "This file can't be read: it was changed in the database, or the data key is wrong.")
    return Response(data, mimetype=row["mime"],
                    headers={"Content-Disposition": f"attachment; filename=document-{doc_id}.{EXT.get(row['mime'], 'bin')}",
                             "Content-Security-Policy": "default-src 'none'; sandbox"})


@bp.route("/documents", methods=["GET", "POST"])
@login_required
def documents():
    user = g.user
    uid = user["user_id"]
    error = None
    f = request.form
    if request.method == "POST":
        action = f.get("action", "upload")
        if action == "upload":
            upload = request.files.get("file")
            data = upload.read(MAX_BYTES + 1) if upload and upload.filename else b""
            mime, _ = sniff(data)
            title = clean_text(f.get("title"), 120)
            category = f.get("category", "")
            doc_date, err = parse_date(f.get("doc_date"), "date") if f.get("doc_date") else (None, None)
            error = ((None if data else "Choose a file.")
                     or (None if len(data) <= MAX_BYTES else "That file is bigger than 6 MB. Try a smaller scan or a PDF.")
                     or (None if mime else "Only PDF, JPG and PNG files can be stored.")
                     or (None if title else "Give the document a name, like 'Discharge summary, City Care'.")
                     or (None if category in CATEGORIES else "Choose what kind of document it is.")
                     or err or (None if not doc_date or doc_date <= date.today() else "The date can't be in the future."))
            if not error and query_one("SELECT COUNT(*) AS n FROM documents WHERE user_id = %s", (uid,))["n"] >= MAX_PER_PERSON:
                error = f"You can keep up to {MAX_PER_PERSON} documents. Delete old ones first."
            if not error:
                insert("""INSERT INTO documents (user_id, category, title, doc_date, mime, size_bytes, content, is_sensitive, created_at)
                          VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                       (uid, category, enc(title), doc_date, mime, len(data), enc_bytes(data), f.get("private") == "1",
                        datetime.now().replace(microsecond=0)))
                commit()
                flash(f"Saved: {title}. It is stored encrypted.", "success")
                return redirect(url_for("docs.documents"))
        elif action in ("delete", "private"):
            did = f.get("id", type=int)
            if action == "delete":
                n = execute("DELETE FROM documents WHERE document_id = %s AND user_id = %s", (did, uid))
            else:
                n = execute("""UPDATE documents SET is_sensitive = CASE WHEN is_sensitive THEN FALSE ELSE TRUE END
                               WHERE document_id = %s AND user_id = %s""", (did, uid))
            commit()
            flash_done(n, "Deleted." if action == "delete" else "Updated.", "That document was not found.")
            return redirect(url_for("docs.documents"))
        else:
            abort(400)
    return render_template("documents.html", docs=documents_of(uid), categories=CATEGORIES, error=error, form=f,
                           max_mb=MAX_BYTES // (1024 * 1024), today=date.today().isoformat())


@bp.route("/documents/<int:doc_id>")
@login_required
def download(doc_id):
    return file_response(doc_id, g.user["user_id"])
