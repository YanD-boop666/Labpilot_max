from io import BytesIO
from pathlib import Path

from docx import Document
from fastapi import HTTPException, UploadFile
from pypdf import PdfReader

MAX_UPLOAD_BYTES = 10_000_000
MAX_IMAGE_BYTES = 8_000_000
IMAGE_SUFFIXES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


async def extract_text(upload: UploadFile) -> str:
    filename = upload.filename or ""
    suffix = Path(filename).suffix.lower()
    if suffix not in {".txt", ".pdf", ".docx"}:
        raise HTTPException(status_code=415, detail="当前支持 PDF、DOCX 和 TXT 格式。")
    raw = await upload.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="文件不能超过 10 MB，请上传精简后的实验指导书。")
    if suffix == ".txt":
        text = raw.decode("utf-8-sig", errors="replace")
    elif suffix == ".pdf":
        try:
            reader = PdfReader(BytesIO(raw))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            raise HTTPException(status_code=400, detail="无法读取 PDF，请确认文件未损坏。") from exc
    elif suffix == ".docx":
        try:
            document = Document(BytesIO(raw))
            text = "\n".join(paragraph.text for paragraph in document.paragraphs)
            for table in document.tables:
                text += "\n" + "\n".join(" | ".join(cell.text for cell in row.cells) for row in table.rows)
        except Exception as exc:
            raise HTTPException(status_code=400, detail="无法读取 Word 文件，请确认文件未损坏。") from exc
    if not text.strip():
        raise HTTPException(status_code=422, detail="文件中没有可提取的文字；扫描版 PDF 暂不支持 OCR。")
    if len(text) > 60_000:
        text = text[:60_000]
    return text


async def extract_image_data(upload: UploadFile) -> tuple[bytes, str, str]:
    """Read a temporary image upload and return bytes, media type, and filename."""
    filename = upload.filename or "image"
    suffix = Path(filename).suffix.lower()
    media_type = IMAGE_SUFFIXES.get(suffix)
    if not media_type:
        raise HTTPException(status_code=415, detail="当前支持 PNG、JPG、JPEG 和 WEBP 图片。")
    raw = await upload.read(MAX_IMAGE_BYTES + 1)
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="图片不能超过 8 MB，请上传压缩后的实验截图。")
    if not raw:
        raise HTTPException(status_code=422, detail="图片内容为空，请重新选择图片。")
    content_type = (upload.content_type or "").lower()
    if content_type and content_type != media_type:
        raise HTTPException(status_code=415, detail="图片格式与文件扩展名不一致，请重新导出图片。")
    return raw, media_type, filename
