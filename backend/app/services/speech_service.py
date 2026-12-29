from pathlib import Path
from typing import Optional, Dict, Any

try:
    import whisper
    import torch
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False
    print("Whisper not available - speech recognition will be unavailable")


class SpeechRecognitionService:
    """Service for speech-to-text using Whisper"""
    
    def __init__(self, model_size: str = "base"):
        self.model_size = model_size
        self._model = None
        self._device = None
        if WHISPER_AVAILABLE:
            self._device = "cuda" if torch.cuda.is_available() else "cpu"
    
    def _load_model(self):
        """Lazy load Whisper model"""
        if not WHISPER_AVAILABLE:
            return
        
        if self._model is None:
            try:
                self._model = whisper.load_model(self.model_size, device=self._device)
            except Exception as e:
                print(f"Failed to load Whisper model: {e}")
                self._model = None
    
    def transcribe_file(
        self, audio_path: str, language: str = "en"
    ) -> Dict[str, Any]:
        """Transcribe an audio file"""
        if not WHISPER_AVAILABLE:
            return {
                "success": False,
                "error": "Whisper not available (DLL load failed or not installed)",
                "text": "",
                "language": None,
                "duration": 0.0,
            }
        
        self._load_model()
        
        if self._model is None:
            return {
                "success": False,
                "error": "Whisper model not available",
                "text": "",
                "language": None,
                "duration": 0.0,
            }
        
        try:
            result = self._model.transcribe(
                audio_path,
                language=language,
                fp16=False  # Disable FP16 for CPU compatibility
            )
            
            return {
                "success": True,
                "text": result["text"],
                "language": result.get("language"),
                "duration": result.get("duration", 0.0),
                "segments": [
                    {
                        "start": seg["start"],
                        "end": seg["end"],
                        "text": seg["text"],
                    }
                    for seg in result.get("segments", [])
                ],
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "text": "",
                "language": None,
                "duration": 0.0,
            }
    
    def transcribe_audio_data(
        self, audio_data: bytes, sample_rate: int = 16000
    ) -> Dict[str, Any]:
        """Transcribe audio data directly (bytes)"""
        if not WHISPER_AVAILABLE:
            return {
                "success": False,
                "error": "Whisper not available (DLL load failed or not installed)",
                "text": "",
            }
        
        import io
        import numpy as np
        import wave
        
        # Create WAV file from bytes
        audio_io = io.BytesIO(audio_data)
        
        try:
            # Try to decode as WAV
            with wave.open(audio_io, 'rb') as wav_file:
                frames = wav_file.getnframes()
                audio = wav_file.readframes(frames)
                sample_rate = wav_file.getframerate()
                
            # Convert to numpy array
            audio_array = np.frombuffer(audio, dtype=np.int16)
            audio_array = audio_array.astype(np.float32) / 32768.0
            
            # Transcribe with Whisper
            self._load_model()
            if self._model is None:
                return {
                    "success": False,
                    "error": "Whisper model not available",
                    "text": "",
                }
            
            result = self._model.transcribe(
                audio_array,
                sr=sample_rate,
                fp16=False
            )
            
            return {
                "success": True,
                "text": result["text"],
                "language": result.get("language"),
                "duration": result.get("duration", 0.0),
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "text": "",
            }


# Global instance
_speech_service = None


def get_speech_service(model_size: str = "base") -> Optional[SpeechRecognitionService]:
    """Get or create speech recognition service"""
    if not WHISPER_AVAILABLE:
        return None
    global _speech_service
    if _speech_service is None:
        _speech_service = SpeechRecognitionService(model_size)
    return _speech_service
