import os
import fitz

UPLOAD_DIR = "uploads"


def save_uploaded_file(uploaded_file):
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    save_path = os.path.join(UPLOAD_DIR, uploaded_file.name)
    with open(save_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    return save_path


def extract_text_from_pdf(pdf_path: str) -> list[tuple[int, str]]:
    """
    Returns a list of (page_number, page_text) tuples.
    Page numbers are 1-indexed.
    """
    document = fitz.open(pdf_path)
    pages = [
        (page_num + 1, page.get_text())
        for page_num, page in enumerate(document)
    ]
    document.close()
    return pages