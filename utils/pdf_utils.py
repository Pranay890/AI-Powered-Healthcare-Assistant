from io import BytesIO
from pypdf import PdfReader


def extract_text_from_pdf(data):
    pdf = PdfReader(BytesIO(data))
    if pdf.is_encrypted or not 1 <= len(pdf.pages) <= 20:
        raise ValueError("Unsupported PDF")
    pages = [(page.extract_text() or "").strip() for page in pdf.pages]
    if not all(pages):
        raise ValueError("No selectable text on one or more pages")
    return "\n\n".join(pages)
