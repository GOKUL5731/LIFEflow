from dataclasses import dataclass
from pathlib import Path
import subprocess
import tempfile
import os
from typing import Optional


@dataclass
class OcrResult:
    status: str
    text: str
    confidence: float
    warnings: list[str]
    provider: str = "development-fallback"
    processing_time_ms: Optional[float] = None
    language: Optional[str] = None
    bounding_regions: Optional[list] = None


# Global EasyOCR reader instance
_easyocr_reader = None


def _get_easyocr_reader():
    global _easyocr_reader
    if _easyocr_reader is None:
        try:
            import easyocr
            _easyocr_reader = easyocr.Reader(['en'], gpu=False)
        except Exception as e:
            print(f"Failed to initialize EasyOCR: {e}")
            _easyocr_reader = None
    return _easyocr_reader


async def extract_text(path: str, mime_type: str) -> OcrResult:
    import time
    start_time = time.time()
    
    if mime_type.startswith("text/"):
        text = Path(path).read_text(encoding="utf-8", errors="replace")
        return OcrResult(
            status="completed",
            text=text,
            confidence=1.0,
            warnings=[],
            provider="text-parser",
            processing_time_ms=(time.time() - start_time) * 1000,
            language="text"
        )
    
    # Try EasyOCR first (real deep learning OCR)
    reader = _get_easyocr_reader()
    if reader is not None:
        try:
            result = reader.readtext(path, detail=1)
            if result:
                # Extract text and confidence
                text_parts = []
                confidences = []
                bounding_regions = []
                
                for bbox, text, conf in result:
                    text_parts.append(text)
                    confidences.append(conf)
                    bounding_regions.append({
                        "bbox": bbox,
                        "text": text,
                        "confidence": conf
                    })
                
                full_text = "\n".join(text_parts)
                avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
                
                return OcrResult(
                    status="completed",
                    text=full_text,
                    confidence=avg_confidence,
                    warnings=[],
                    provider="easyocr",
                    processing_time_ms=(time.time() - start_time) * 1000,
                    language="en",
                    bounding_regions=bounding_regions
                )
        except Exception as e:
            print(f"EasyOCR failed: {e}")
    
    # Try to use Tesseract OCR if available
    try:
        result = subprocess.run(["tesseract", "--version"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as temp_file:
                temp_output = temp_file.name
            
            try:
                subprocess.run(
                    ["tesseract", path, temp_output.replace(".txt", "")],
                    capture_output=True,
                    timeout=30
                )
                
                output_path = temp_output.replace(".txt", "") + ".txt"
                if os.path.exists(output_path):
                    text = Path(output_path).read_text(encoding="utf-8", errors="replace")
                    os.unlink(output_path)
                    return OcrResult(
                        status="completed",
                        text=text,
                        confidence=0.85,
                        warnings=[],
                        provider="tesseract-ocr",
                        processing_time_ms=(time.time() - start_time) * 1000,
                        language="tesseract"
                    )
            finally:
                if os.path.exists(temp_output):
                    os.unlink(temp_output)
                output_path = temp_output.replace(".txt", "") + ".txt"
                if os.path.exists(output_path):
                    os.unlink(output_path)
    except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError) as e:
        pass
    
    # Fallback to basic text extraction for PDFs
    if mime_type == "application/pdf":
        try:
            result = subprocess.run(
                ["pdftotext", path, "-"],
                capture_output=True,
                text=True,
                timeout=30
            )
            if result.returncode == 0 and result.stdout.strip():
                return OcrResult(
                    status="completed",
                    text=result.stdout,
                    confidence=0.75,
                    warnings=[],
                    provider="pdftotext",
                    processing_time_ms=(time.time() - start_time) * 1000,
                    language="pdf-text"
                )
        except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError):
            pass
    
    # Final fallback
    return OcrResult(
        status="unavailable",
        text="",
        confidence=0.0,
        warnings=["OCR provider is not configured; document text could not be extracted."],
        provider="none",
        processing_time_ms=(time.time() - start_time) * 1000
    )

