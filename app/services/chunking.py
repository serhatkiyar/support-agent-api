def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 150) -> list[str]:
    if chunk_size <= 0:
        raise ValueError("chunk_size 0'dan büyük olmalıdır")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap 0 ile chunk_size arasında bir değer olmalıdır")

    text = text.strip()
    if not text:
        return []

    paragraphs = [p.strip() for p in text.strip().split("\n\n") if p.strip()]
    if not paragraphs:
        return []

    current = ""
    chunks: list[str] = []

    for para in paragraphs:
        if len(para) > chunk_size:
            if current:
                chunks.append(current)
                current = ""
            start = 0

            while start < len(para):
                end = start + chunk_size

                if end < len(para):
                    split_at = para.rfind(" ", start, end)
                    if split_at > start:
                        end = split_at
                chunks.append(para[start:end].strip())
                if end >= len(para):
                    break
                start = max(end - overlap, start + 1)
            continue

        candidate = f"{current}\n\n{para}" if current else para

        if len(candidate) <= chunk_size:
            current = candidate
        else:
            chunks.append(current)
            current = para

    if current:
        chunks.append(current)

    return chunks
