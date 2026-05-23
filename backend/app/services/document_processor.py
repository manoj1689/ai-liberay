"""
Document Processor - Extract text from various file formats
"""
from typing import Dict, Any, Optional, List, Tuple
import os
import logging
from pathlib import Path
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """
    Processes uploaded documents (PDF, EPUB, TXT, DOCX) and extracts text content.
    """

    SUPPORTED_FORMATS = ["pdf", "epub", "txt", "docx", "md"]

    def __init__(self, upload_dir: str = "./uploads"):
        self.upload_dir = Path(upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    def get_file_extension(self, filename: str) -> str:
        """Get lowercase file extension"""
        return Path(filename).suffix.lower().lstrip(".")

    def is_supported(self, filename: str) -> bool:
        """Check if file format is supported"""
        ext = self.get_file_extension(filename)
        return ext in self.SUPPORTED_FORMATS

    async def save_upload(
        self,
        file_content: bytes,
        original_filename: str,
        user_id: int
    ) -> Tuple[str, str]:
        """
        Save uploaded file to disk.

        Returns:
            Tuple of (saved_filename, file_path)
        """
        ext = self.get_file_extension(original_filename)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(c for c in original_filename if c.isalnum() or c in "._- ")[:50]
        saved_filename = f"{user_id}_{timestamp}_{safe_name}"

        file_path = self.upload_dir / saved_filename

        with open(file_path, "wb") as f:
            f.write(file_content)

        return saved_filename, str(file_path)

    async def extract_text(self, file_path: str) -> Dict[str, Any]:
        """
        Extract text content from a document.

        Returns:
            Dict with 'text', 'metadata', 'chapters' (if applicable)
        """
        ext = self.get_file_extension(file_path)

        extractors = {
            "pdf": self._extract_pdf,
            "txt": self._extract_txt,
            "md": self._extract_txt,
            "epub": self._extract_epub,
            "docx": self._extract_docx,
        }

        extractor = extractors.get(ext)
        if not extractor:
            raise ValueError(f"Unsupported file format: {ext}")

        return await extractor(file_path)

    async def _extract_txt(self, file_path: str) -> Dict[str, Any]:
        """Extract text from plain text or markdown files"""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()

            # Try to detect chapters from headings
            chapters = self._detect_chapters_from_headings(text)

            return {
                "text": text,
                "metadata": {
                    "format": "txt",
                    "char_count": len(text),
                },
                "chapters": chapters
            }
        except UnicodeDecodeError:
            # Try with different encoding
            with open(file_path, "r", encoding="latin-1") as f:
                text = f.read()
            return {
                "text": text,
                "metadata": {"format": "txt", "char_count": len(text)},
                "chapters": []
            }

    async def _extract_pdf(self, file_path: str) -> Dict[str, Any]:
        """Extract text from PDF files"""
        try:
            import pypdf
        except ImportError:
            logger.error("pypdf not installed. Install with: pip install pypdf")
            raise ImportError("pypdf required for PDF processing")

        try:
            reader = pypdf.PdfReader(file_path)
            pages = []
            full_text = []

            for i, page in enumerate(reader.pages):
                page_text = page.extract_text() or ""
                pages.append({
                    "page_number": i + 1,
                    "text": page_text
                })
                full_text.append(page_text)

            combined_text = "\n\n".join(full_text)

            # Extract metadata
            metadata = {
                "format": "pdf",
                "page_count": len(reader.pages),
                "char_count": len(combined_text),
            }

            if reader.metadata:
                if reader.metadata.title:
                    metadata["title"] = reader.metadata.title
                if reader.metadata.author:
                    metadata["author"] = reader.metadata.author

            # Try to detect chapters
            chapters = self._detect_chapters_from_headings(combined_text)

            return {
                "text": combined_text,
                "pages": pages,
                "metadata": metadata,
                "chapters": chapters
            }
        except Exception as e:
            logger.error(f"PDF extraction failed: {e}")
            raise

    async def _extract_epub(self, file_path: str) -> Dict[str, Any]:
        """Extract text from EPUB files"""
        try:
            import ebooklib
            from ebooklib import epub
            from bs4 import BeautifulSoup
        except ImportError:
            logger.error("ebooklib or beautifulsoup4 not installed")
            raise ImportError("ebooklib and beautifulsoup4 required for EPUB processing")

        try:
            book = epub.read_epub(file_path)

            chapters = []
            full_text = []

            for item in book.get_items():
                if item.get_type() == ebooklib.ITEM_DOCUMENT:
                    soup = BeautifulSoup(item.get_content(), "html.parser")
                    chapter_text = soup.get_text(separator="\n", strip=True)

                    if chapter_text.strip():
                        # Try to get chapter title
                        title_tag = soup.find(["h1", "h2", "h3"])
                        title = title_tag.get_text(strip=True) if title_tag else f"Chapter {len(chapters) + 1}"

                        chapters.append({
                            "number": len(chapters) + 1,
                            "title": title[:100],
                            "content": chapter_text
                        })
                        full_text.append(chapter_text)

            combined_text = "\n\n".join(full_text)

            # Extract metadata
            metadata = {
                "format": "epub",
                "chapter_count": len(chapters),
                "char_count": len(combined_text),
            }

            title = book.get_metadata("DC", "title")
            if title:
                metadata["title"] = title[0][0]

            creator = book.get_metadata("DC", "creator")
            if creator:
                metadata["author"] = creator[0][0]

            return {
                "text": combined_text,
                "metadata": metadata,
                "chapters": chapters
            }
        except Exception as e:
            logger.error(f"EPUB extraction failed: {e}")
            raise

    async def _extract_docx(self, file_path: str) -> Dict[str, Any]:
        """Extract text from DOCX files"""
        try:
            import docx
        except ImportError:
            logger.error("python-docx not installed")
            raise ImportError("python-docx required for DOCX processing")

        try:
            doc = docx.Document(file_path)
            paragraphs = []

            for para in doc.paragraphs:
                if para.text.strip():
                    paragraphs.append(para.text)

            full_text = "\n\n".join(paragraphs)
            chapters = self._detect_chapters_from_headings(full_text)

            return {
                "text": full_text,
                "metadata": {
                    "format": "docx",
                    "paragraph_count": len(paragraphs),
                    "char_count": len(full_text),
                },
                "chapters": chapters
            }
        except Exception as e:
            logger.error(f"DOCX extraction failed: {e}")
            raise

    def _detect_chapters_from_headings(self, text: str) -> List[Dict[str, Any]]:
        """
        Try to detect chapter boundaries from text headings.
        Looks for patterns like "Chapter 1", "CHAPTER I", "1. Introduction", etc.
        """
        import re

        chapters = []

        # Common chapter patterns
        patterns = [
            r"(?m)^(?:Chapter|CHAPTER)\s+(\d+|[IVXLCDM]+)[:\.\s]+(.*)$",
            r"(?m)^(\d+)\.\s+([A-Z][A-Za-z\s]+)$",
            r"(?m)^#{1,3}\s+(.+)$",  # Markdown headings
        ]

        lines = text.split("\n")
        current_chapter = None
        current_content = []

        for i, line in enumerate(lines):
            is_heading = False

            for pattern in patterns:
                match = re.match(pattern, line.strip())
                if match:
                    # Save previous chapter
                    if current_chapter is not None:
                        current_chapter["content"] = "\n".join(current_content).strip()
                        if len(current_chapter["content"]) > 100:  # Only keep substantial chapters
                            chapters.append(current_chapter)

                    # Start new chapter
                    groups = match.groups()
                    title = groups[-1] if len(groups) > 1 else groups[0]
                    current_chapter = {
                        "number": len(chapters) + 1,
                        "title": title[:100].strip(),
                        "content": ""
                    }
                    current_content = []
                    is_heading = True
                    break

            if not is_heading and current_chapter is not None:
                current_content.append(line)

        # Save last chapter
        if current_chapter is not None:
            current_chapter["content"] = "\n".join(current_content).strip()
            if len(current_chapter["content"]) > 100:
                chapters.append(current_chapter)

        return chapters


# Singleton instance
document_processor = DocumentProcessor()
