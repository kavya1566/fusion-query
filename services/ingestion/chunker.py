def chunk_text(
    pages: list[tuple[int, str]],
    chunk_size: int = 500,
    chunk_overlap: int = 100,
) -> list[dict]:
    """
    Accepts a list of (page_number, page_text) tuples from extract_text_from_pdf.
    Returns a list of chunk dicts, each with:
        text     : the chunk string
        page     : 1-indexed page number where the chunk begins
        chunk_id : sequential index across the whole document
    """
    chunks: list[dict] = []
    chunk_id = 0

    for page_number, page_text in pages:
        start = 0
        while start < len(page_text):
            end = start + chunk_size
            chunks.append({
                "text":     page_text[start:end],
                "page":     page_number,
                "chunk_id": chunk_id,
            })
            chunk_id += 1
            start += chunk_size - chunk_overlap

    return chunks