import os
import re
import tempfile
import shutil
from pathlib import Path
from typing import List, Optional
from datetime import datetime
import zipfile
import io

try:
    from PyPDF2 import PdfReader, PdfWriter
    from PIL import Image
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False


class DocumentStudio:
    """Document Studio for PDF and image manipulation operations."""
    
    @staticmethod
    def check_support() -> dict:
        """Check which document operations are supported."""
        return {
            "pdf_support": PDF_SUPPORT,
            "merge_pdf": PDF_SUPPORT,
            "split_pdf": PDF_SUPPORT,
            "extract_pages": PDF_SUPPORT,
            "delete_pages": PDF_SUPPORT,
            "reorder_pages": PDF_SUPPORT,
            "rotate_pages": PDF_SUPPORT,
            "compress_pdf": PDF_SUPPORT,
            "compress_image": PDF_SUPPORT,
            "image_to_pdf": PDF_SUPPORT,
            "pdf_to_images": PDF_SUPPORT,
            "create_zip": True,
            "ocr": False  # OCR handled separately
        }
    
    @staticmethod
    def merge_pdfs(pdf_paths: List[str], output_path: str) -> dict:
        """Merge multiple PDF files into one."""
        if not PDF_SUPPORT:
            return {"success": False, "error": "PDF support not available"}
        
        try:
            writer = PdfWriter()
            
            for pdf_path in pdf_paths:
                reader = PdfReader(pdf_path)
                for page in reader.pages:
                    writer.add_page(page)
            
            with open(output_path, 'wb') as output_file:
                writer.write(output_file)
            
            return {
                "success": True,
                "output_path": output_path,
                "pages": len(writer.pages),
                "input_files": len(pdf_paths)
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def split_pdf(pdf_path: str, output_dir: str, split_type: str = "all") -> dict:
        """Split PDF into individual pages or ranges."""
        if not PDF_SUPPORT:
            return {"success": False, "error": "PDF support not available"}
        
        try:
            reader = PdfReader(pdf_path)
            output_files = []
            
            if split_type == "all":
                # Split each page into separate PDF
                for i, page in enumerate(reader.pages):
                    writer = PdfWriter()
                    writer.add_page(page)
                    output_path = os.path.join(output_dir, f"page_{i+1}.pdf")
                    with open(output_path, 'wb') as output_file:
                        writer.write(output_file)
                    output_files.append(output_path)
            
            return {
                "success": True,
                "output_files": output_files,
                "total_pages": len(reader.pages),
                "split_type": split_type
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def extract_pages(pdf_path: str, page_numbers: List[int], output_path: str) -> dict:
        """Extract specific pages from a PDF."""
        if not PDF_SUPPORT:
            return {"success": False, "error": "PDF support not available"}
        
        try:
            reader = PdfReader(pdf_path)
            writer = PdfWriter()
            
            for page_num in page_numbers:
                if 0 <= page_num < len(reader.pages):
                    writer.add_page(reader.pages[page_num])
            
            with open(output_path, 'wb') as output_file:
                writer.write(output_file)
            
            return {
                "success": True,
                "output_path": output_path,
                "pages_extracted": len(page_numbers),
                "total_pages": len(reader.pages)
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def delete_pages(pdf_path: str, page_numbers: List[int], output_path: str) -> dict:
        """Delete specific pages from a PDF."""
        if not PDF_SUPPORT:
            return {"success": False, "error": "PDF support not available"}
        
        try:
            reader = PdfReader(pdf_path)
            writer = PdfWriter()
            
            for i, page in enumerate(reader.pages):
                if i not in page_numbers:
                    writer.add_page(page)
            
            with open(output_path, 'wb') as output_file:
                writer.write(output_file)
            
            return {
                "success": True,
                "output_path": output_path,
                "pages_deleted": len(page_numbers),
                "remaining_pages": len(writer.pages)
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def reorder_pages(pdf_path: str, new_order: List[int], output_path: str) -> dict:
        """Reorder pages in a PDF according to new order list."""
        if not PDF_SUPPORT:
            return {"success": False, "error": "PDF support not available"}
        
        try:
            reader = PdfReader(pdf_path)
            writer = PdfWriter()
            
            for page_num in new_order:
                if 0 <= page_num < len(reader.pages):
                    writer.add_page(reader.pages[page_num])
            
            with open(output_path, 'wb') as output_file:
                writer.write(output_file)
            
            return {
                "success": True,
                "output_path": output_path,
                "pages_reordered": len(new_order)
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def rotate_pages(pdf_path: str, rotation: int, page_numbers: Optional[List[int]] = None, output_path: str = None) -> dict:
        """Rotate pages in a PDF. Rotation should be 90, 180, or 270 degrees."""
        if not PDF_SUPPORT:
            return {"success": False, "error": "PDF support not available"}
        
        try:
            reader = PdfReader(pdf_path)
            writer = PdfWriter()
            
            for i, page in enumerate(reader.pages):
                if page_numbers is None or i in page_numbers:
                    page.rotate(rotation)
                writer.add_page(page)
            
            output_path = output_path or pdf_path.replace('.pdf', '_rotated.pdf')
            with open(output_path, 'wb') as output_file:
                writer.write(output_file)
            
            return {
                "success": True,
                "output_path": output_path,
                "rotation": rotation,
                "pages_rotated": len(page_numbers) if page_numbers else len(reader.pages)
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def compress_pdf(pdf_path: str, output_path: str, quality: str = "medium") -> dict:
        """Compress PDF by reducing quality (basic implementation)."""
        if not PDF_SUPPORT:
            return {"success": False, "error": "PDF support not available"}
        
        try:
            # Basic PDF compression - this is a simplified version
            # Real compression would require more sophisticated libraries
            reader = PdfReader(pdf_path)
            writer = PdfWriter()
            
            for page in reader.pages:
                writer.add_page(page)
            
            # In a real implementation, you would compress images within the PDF
            # For now, we just copy the PDF
            with open(output_path, 'wb') as output_file:
                writer.write(output_file)
            
            # Get file sizes
            original_size = os.path.getsize(pdf_path)
            compressed_size = os.path.getsize(output_path)
            
            return {
                "success": True,
                "output_path": output_path,
                "original_size": original_size,
                "compressed_size": compressed_size,
                "compression_ratio": compressed_size / original_size if original_size > 0 else 1.0,
                "note": "Basic compression - advanced compression requires additional libraries"
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def compress_image(image_path: str, output_path: str, quality: int = 85) -> dict:
        """Compress an image by reducing quality."""
        try:
            img = Image.open(image_path)
            
            # Convert to RGB if necessary
            if img.mode in ('RGBA', 'LA', 'P'):
                background = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'P':
                    img = img.convert('RGBA')
                background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
                img = background
            
            # Save with compression
            img.save(output_path, 'JPEG', quality=quality, optimize=True)
            
            original_size = os.path.getsize(image_path)
            compressed_size = os.path.getsize(output_path)
            
            return {
                "success": True,
                "output_path": output_path,
                "original_size": original_size,
                "compressed_size": compressed_size,
                "compression_ratio": compressed_size / original_size if original_size > 0 else 1.0
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def image_to_pdf(image_paths: List[str], output_path: str) -> dict:
        """Convert images to PDF."""
        if not PDF_SUPPORT:
            return {"success": False, "error": "PDF support not available"}
        
        try:
            writer = PdfWriter()
            
            for image_path in image_paths:
                img = Image.open(image_path)
                
                # Convert to RGB if necessary
                if img.mode != 'RGB':
                    img = img.convert('RGB')
                
                # Create a temporary PDF for this image
                img_pdf_path = image_path + '.temp.pdf'
                img.save(img_pdf_path, 'PDF')
                
                # Add the image PDF to the writer
                img_reader = PdfReader(img_pdf_path)
                for page in img_reader.pages:
                    writer.add_page(page)
                
                # Clean up temp file
                os.remove(img_pdf_path)
            
            with open(output_path, 'wb') as output_file:
                writer.write(output_file)
            
            return {
                "success": True,
                "output_path": output_path,
                "images_converted": len(image_paths)
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def pdf_to_images(pdf_path: str, output_dir: str, dpi: int = 200) -> dict:
        """Convert PDF pages to images."""
        if not PDF_SUPPORT:
            return {"success": False, "error": "PDF support not available"}
        
        try:
            # This requires pdf2image library which is not in basic requirements
            # Returning error for now
            return {
                "success": False,
                "error": "PDF to images conversion requires pdf2image library. Install with: pip install pdf2image"
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def create_zip(file_paths: List[str], output_path: str, folder_name: str = "documents") -> dict:
        """Create a ZIP file from multiple files."""
        try:
            with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for file_path in file_paths:
                    if os.path.exists(file_path):
                        # Add file to ZIP with just the filename
                        filename = os.path.basename(file_path)
                        zipf.write(file_path, os.path.join(folder_name, filename))
            
            total_size = os.path.getsize(output_path)
            
            return {
                "success": True,
                "output_path": output_path,
                "files_added": len(file_paths),
                "total_size": total_size
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def rename_copy(file_path: str, new_name: str, output_dir: str) -> dict:
        """Create a copy of a file with a new name."""
        try:
            # Get file extension
            _, ext = os.path.splitext(file_path)
            new_filename = new_name + ext if not new_name.endswith(ext) else new_name
            output_path = os.path.join(output_dir, new_filename)
            
            # Copy the file
            shutil.copy2(file_path, output_path)
            
            return {
                "success": True,
                "output_path": output_path,
                "original_name": os.path.basename(file_path),
                "new_name": new_filename
            }
        except Exception as e:
            return {"success": False, "error": str(e)}


class RequirementProcessor:
    """Process document requirements and generate packages."""
    
    @staticmethod
    def parse_requirements(requirements_text: str) -> List[dict]:
        """Parse requirements from text description."""
        requirements = []
        lines = requirements_text.split('\n')
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Parse common requirement patterns
            # Example: "Resume PDF under 2MB"
            req = {
                "description": line,
                "document_type": "unknown",
                "format": "unknown",
                "max_size_mb": None,
                "page_count": None,
                "extracted": False
            }
            
            # Detect document type
            if "resume" in line.lower():
                req["document_type"] = "resume"
            elif "aadhaar" in line.lower():
                req["document_type"] = "aadhaar"
            elif "certificate" in line.lower():
                req["document_type"] = "certificate"
            elif "mark" in line.lower() or "transcript" in line.lower():
                req["document_type"] = "marksheet"
            elif "photo" in line.lower():
                req["document_type"] = "photo"
            
            # Detect format
            if "pdf" in line.lower():
                req["format"] = "pdf"
            elif "jpg" in line.lower() or "jpeg" in line.lower():
                req["format"] = "jpg"
            elif "png" in line.lower():
                req["format"] = "png"
            
            # Detect size constraint
            size_match = re.search(r'(\d+)\s*(MB|mb)', line)
            if size_match:
                req["max_size_mb"] = int(size_match.group(1))
            
            # Detect page count constraint
            page_match = re.search(r'(\d+)\s*pages?', line)
            if page_match:
                req["page_count"] = int(page_match.group(1))
            
            requirements.append(req)
        
        return requirements
    
    @staticmethod
    def validate_document(document_path: str, requirement: dict) -> dict:
        """Validate a document against a requirement."""
        if not os.path.exists(document_path):
            return {"valid": False, "error": "File not found"}
        
        validation = {
            "valid": True,
            "errors": [],
            "warnings": [],
            "file_size": os.path.getsize(document_path),
            "file_size_mb": os.path.getsize(document_path) / (1024 * 1024)
        }
        
        # Check file size
        if requirement["max_size_mb"]:
            if validation["file_size_mb"] > requirement["max_size_mb"]:
                validation["valid"] = False
                validation["errors"].append(f"File size {validation['file_size_mb']:.2f}MB exceeds maximum {requirement['max_size_mb']}MB")
        
        # Check format
        file_ext = os.path.splitext(document_path)[1].lower().replace('.', '')
        if requirement["format"] != "unknown" and file_ext != requirement["format"].lower():
            validation["valid"] = False
            validation["errors"].append(f"File format {file_ext} does not match required {requirement['format']}")
        
        return validation
    
    @staticmethod
    def generate_package(requirements: List[dict], document_mappings: dict, output_dir: str, package_name: str = "document_package") -> dict:
        """
        Generate a document package based on requirements.
        
        Args:
            requirements: List of requirement dicts
            document_mappings: Dict mapping requirement types to document paths
            output_dir: Directory to save the package
            package_name: Name for the package folder
            
        Returns:
            Dict with package generation results
        """
        os.makedirs(output_dir, exist_ok=True)
        package_dir = os.path.join(output_dir, package_name)
        os.makedirs(package_dir, exist_ok=True)
        
        results = {
            "success": True,
            "package_dir": package_dir,
            "processed_files": [],
            "failed_requirements": [],
            "warnings": []
        }
        
        for req in requirements:
            doc_type = req["document_type"]
            if doc_type in document_mappings:
                doc_path = document_mappings[doc_type]
                
                # Validate document against requirements
                validation = RequirementProcessor.validate_document(doc_path, req)
                
                if not validation["valid"]:
                    # Try to fix issues if possible
                    output_filename = f"{doc_type}_processed"
                    
                    # Handle compression if size issue
                    if any("size" in error.lower() for error in validation["errors"]):
                        if req["max_size_mb"]:
                            try:
                                output_path = os.path.join(package_dir, f"{output_filename}.{req['format']}")
                                if req["format"] in ["jpg", "jpeg", "png"]:
                                    compress_result = DocumentStudio.compress_image(doc_path, output_path, quality=70)
                                    if compress_result["success"]:
                                        doc_path = output_path
                                        validation["errors"] = [e for e in validation["errors"] if "size" not in e.lower()]
                                        results["warnings"].append(f"Compressed {doc_type} to meet size requirement")
                                elif req["format"] == "pdf":
                                    compress_result = DocumentStudio.compress_pdf(doc_path, output_path)
                                    if compress_result["success"]:
                                        doc_path = output_path
                                        validation["errors"] = [e for e in validation["errors"] if "size" not in e.lower()]
                                        results["warnings"].append(f"Compressed {doc_type} PDF to meet size requirement")
                            except Exception as e:
                                results["warnings"].append(f"Could not compress {doc_type}: {str(e)}")
                    
                    # Handle format conversion
                    if any("format" in error.lower() for error in validation["errors"]):
                        try:
                            if req["format"] == "pdf" and doc_path.lower().endswith(('.jpg', '.jpeg', '.png')):
                                output_path = os.path.join(package_dir, f"{output_filename}.pdf")
                                convert_result = DocumentStudio.image_to_pdf([doc_path], output_path)
                                if convert_result["success"]:
                                    doc_path = output_path
                                    validation["errors"] = [e for e in validation["errors"] if "format" not in e.lower()]
                                    results["warnings"].append(f"Converted {doc_type} to PDF")
                        except Exception as e:
                            results["warnings"].append(f"Could not convert {doc_type}: {str(e)}")
                
                # Final validation
                final_validation = RequirementProcessor.validate_document(doc_path, req)
                
                if final_validation["valid"]:
                    # Copy to package directory with appropriate name
                    ext = os.path.splitext(doc_path)[1]
                    dest_path = os.path.join(package_dir, f"{doc_type}{ext}")
                    shutil.copy2(doc_path, dest_path)
                    results["processed_files"].append({
                        "requirement": req["description"],
                        "file": dest_path,
                        "valid": True
                    })
                else:
                    results["failed_requirements"].append({
                        "requirement": req["description"],
                        "errors": final_validation["errors"]
                    })
                    results["success"] = False
            else:
                results["failed_requirements"].append({
                    "requirement": req["description"],
                    "errors": ["No document provided for this requirement"]
                })
                results["success"] = False
        
        # Create ZIP of the package
        zip_path = os.path.join(output_dir, f"{package_name}.zip")
        zip_result = DocumentStudio.create_zip(
            [os.path.join(package_dir, f) for f in os.listdir(package_dir)],
            zip_path,
            package_name
        )
        
        results["zip_path"] = zip_path if zip_result["success"] else None
        results["zip_size"] = zip_result.get("total_size", 0) if zip_result["success"] else 0
        
        return results