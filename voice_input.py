import logging
import os
import json
import wave
import pyaudio
from typing import Optional

from config import VOICE_CONFIG

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MODEL_DIR = "vosk-model-small-cn-0.22"


class VoiceInput:
    def __init__(self):
        self.enabled = VOICE_CONFIG["enabled"]
        self.timeout = VOICE_CONFIG["timeout"]
        self.language = VOICE_CONFIG["language"]
        self.pyaudio = None
        self.stream = None
        self.model = None
        self._init_model()

    def _init_model(self) -> bool:
        if not self.enabled:
            return False

        if not os.path.exists(MODEL_DIR):
            logger.warning(f"Vosk模型目录不存在: {MODEL_DIR}")
            return False

        try:
            from vosk import Model, KaldiRecognizer
            self.model = Model(MODEL_DIR)
            logger.info("Vosk语音识别模型加载成功")
            return True
        except Exception as e:
            logger.error(f"Vosk模型加载失败: {str(e)}")
            return False

    def init_microphone(self) -> bool:
        try:
            self.pyaudio = pyaudio.PyAudio()
            return True
        except Exception as e:
            logger.error(f"麦克风初始化失败: {str(e)}")
            return False

    def listen(self) -> Optional[str]:
        if not self.enabled:
            logger.warning("语音输入已禁用")
            return None

        if not self.model:
            if not self._init_model():
                return None

        if not self.pyaudio:
            if not self.init_microphone():
                return None

        try:
            from vosk import KaldiRecognizer

            CHUNK = 4000
            FORMAT = pyaudio.paInt16
            CHANNELS = 1
            RATE = 16000

            stream = self.pyaudio.open(
                format=FORMAT,
                channels=CHANNELS,
                rate=RATE,
                input=True,
                frames_per_buffer=CHUNK
            )

            rec = KaldiRecognizer(self.model, RATE)
            rec.SetWords(True)

            logger.info("正在听... 请说话")
            frames = []
            timeout_counter = 0
            max_timeout = self.timeout * 10  # 每10ms一帧

            while timeout_counter < max_timeout:
                data = stream.read(CHUNK, exception_on_overflow=False)
                frames.append(data)

                if rec.AcceptWaveform(data):
                    result = json.loads(rec.Result())
                    text = result.get("text", "").strip()
                    if text:
                        logger.info(f"识别结果: {text}")
                        stream.stop_stream()
                        stream.close()
                        return text

                timeout_counter += 1

            stream.stop_stream()
            stream.close()

            final_result = json.loads(rec.FinalResult())
            text = final_result.get("text", "").strip()
            if text:
                logger.info(f"最终识别结果: {text}")
                return text

            logger.warning("未识别到语音内容")
            return None

        except Exception as e:
            logger.error(f"语音输入异常: {str(e)}")
            return None

    def is_available(self) -> bool:
        if not self.enabled:
            return False
        try:
            pyaudio.PyAudio()
            return True
        except Exception:
            return False