from pathlib import Path
from typing import Optional, Tuple
import torch
from PIL import Image

# Global model instance
_clip_model = None
_clip_processor = None


def _get_clip_model():
    """Load CLIP model for visual-text similarity"""
    global _clip_model, _clip_processor
    
    if _clip_model is None:
        try:
            from sentence_transformers import SentenceTransformer
            # Use a sentence transformer that supports vision
            # Since full CLIP may be heavy, we'll use a text encoder for now
            # and implement image encoding separately
            _clip_model = SentenceTransformer('all-MiniLM-L6-v2')
        except Exception as e:
            print(f"Failed to load sentence transformer: {e}")
            _clip_model = None
    
    return _clip_model


def encode_image(image_path: str) -> Optional[list]:
    """Encode image to embedding vector"""
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer('clip-ViT-B-32')
        
        image = Image.open(image_path)
        # Convert RGB if needed
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        embedding = model.encode(image)
        return embedding.tolist()
    except Exception as e:
        print(f"Failed to encode image: {e}")
        return None


def encode_text(text: str) -> Optional[list]:
    """Encode text to embedding vector"""
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer('all-MiniLM-L6-v2')
        
        embedding = model.encode(text)
        return embedding.tolist()
    except Exception as e:
        print(f"Failed to encode text: {e}")
        return None


def compute_similarity(embedding1: list, embedding2: list) -> float:
    """Compute cosine similarity between two embeddings"""
    import numpy as np
    
    vec1 = np.array(embedding1)
    vec2 = np.array(embedding2)
    
    # Cosine similarity
    dot_product = np.dot(vec1, vec2)
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)
    
    if norm1 == 0 or norm2 == 0:
        return 0.0
    
    similarity = dot_product / (norm1 * norm2)
    return float(similarity)


def calculate_visual_similarity(image_path1: str, image_path2: str) -> float:
    """Calculate visual similarity between two images"""
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer('clip-ViT-B-32')
        
        img1 = Image.open(image_path1)
        img2 = Image.open(image_path2)
        
        if img1.mode != 'RGB':
            img1 = img1.convert('RGB')
        if img2.mode != 'RGB':
            img2 = img2.convert('RGB')
        
        emb1 = model.encode(img1)
        emb2 = model.encode(img2)
        
        return compute_similarity(emb1.tolist(), emb2.tolist())
    except Exception as e:
        print(f"Failed to calculate visual similarity: {e}")
        return 0.0


def calculate_text_image_similarity(text: str, image_path: str) -> float:
    """Calculate similarity between text and image"""
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer('clip-ViT-B-32')
        
        img = Image.open(image_path)
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        text_emb = model.encode(text)
        img_emb = model.encode(img)
        
        return compute_similarity(text_emb.tolist(), img_emb.tolist())
    except Exception as e:
        print(f"Failed to calculate text-image similarity: {e}")
        return 0.0
