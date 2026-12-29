import logging
import platform
from typing import Optional

from config import TTS_CONFIG

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TTSOutput:
    def __init__(self):
        self.enabled = TTS_CONFIG["enabled"]
        self.rate = TTS_CONFIG["rate"]
        self.volume = TTS_CONFIG["volume"]
        self.speaker = None
        self._init_speaker()

    def _init_speaker(self):
        if not self.enabled:
            return

        system = platform.system().lower()
        try:
            if system == "windows":
                import win32com.client
                self.speaker = win32com.client.Dispatch("SAPI.SpVoice")
                self.speaker.Rate = self.rate
                self.speaker.Volume = self.volume
                logger.info("TTS初始化成功 (Windows SAPI)")
            else:
                # Linux/macOS: 使用 pyttsx3，底层调用 espeak
                # 需要先在系统层面装好 espeak：sudo apt install espeak
                import pyttsx3
                self.speaker = pyttsx3.init()
                self.speaker.setProperty("rate", self.rate)
                self.speaker.setProperty("volume", self.volume / 100.0)
                logger.info("TTS初始化成功 (pyttsx3/espeak)")
        except Exception as e:
            logger.error(f"TTS初始化失败: {str(e)}")
            logger.warning("Linux 下请确认已执行: sudo apt install espeak 以及 pip install pyttsx3")
            self.enabled = False

    def speak(self, text: str) -> bool:
        if not self.enabled or not self.speaker:
            return False

        if not text.strip():
            return False

        try:
            logger.info(f"TTS输出: {text[:50]}...")
            system = platform.system().lower()
            if system == "windows":
                # Windows SAPI 接口
                self.speaker.Speak(text)
            else:
                # pyttsx3 接口：say() + runAndWait()
                self.speaker.say(text)
                self.speaker.runAndWait()
            return True
        except Exception as e:
            logger.error(f"TTS播放失败: {str(e)}")
            return False

    def speak_short(self, text: str, max_length: int = 100) -> bool:
        if len(text) > max_length:
            text = text[:max_length] + "..."
        return self.speak(text)