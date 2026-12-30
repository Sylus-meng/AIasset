import json
import re
import logging
from typing import Dict, Optional

from config import LLM_CONFIG, LLM_PROVIDER, SYSTEM_PROMPT, DANGEROUS_PATTERNS, SAFE_COMMANDS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class NLUEngine:
    def __init__(self):
        self.provider = LLM_PROVIDER
        self.model = LLM_CONFIG["model"]
        self.temperature = LLM_CONFIG["temperature"]
        self.max_tokens = LLM_CONFIG["max_tokens"]

        from openai import OpenAI
        import httpx

        # 关键：trust_env=False 让 httpx 不读取 Windows 系统代理 / 环境变量代理
        # 否则开着 Clash/V2ray 等代理软件时，请求会被转发到国外节点，
        # 国内 API（如讯飞 spark-api-open.xf-yun.com）会 SSL 握手失败 -> Connection error
        http_client = httpx.Client(trust_env=False, timeout=30.0)

        if self.provider == "spark":
            self.base_url = LLM_CONFIG["base_url"]
            if self.base_url.endswith("/chat/completions"):
                self.base_url = self.base_url[: -len("/chat/completions")]

            api_key = LLM_CONFIG["api_key"]
            api_secret = LLM_CONFIG["apisecret"]

            self.client = OpenAI(
                api_key=f"{api_key}:{api_secret}",
                base_url=self.base_url,
                http_client=http_client
            )
        else:
            self.client = OpenAI(
                api_key=LLM_CONFIG["api_key"],
                base_url=LLM_CONFIG["base_url"],
                http_client=http_client
            )

    def translate_to_command(self, user_input: str) -> Dict[str, str]:
        if not user_input.strip():
            return {
                "command": "",
                "explanation": "输入为空，请重新输入",
                "danger_level": "LOW",
                "requires_confirmation": False
            }

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_input}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )

            content = response.choices[0].message.content
            logger.info(f"LLM原始响应: {content}")

            result = self._parse_response(content)
            result = self._validate_and_adjust(result)

            return result

        except Exception as e:
            logger.error(f"LLM调用失败: {str(e)}")
            return {
                "command": "",
                "explanation": f"命令翻译失败: {str(e)}",
                "danger_level": "LOW",
                "requires_confirmation": False
            }

    def _parse_response(self, content: str) -> Dict[str, str]:
        try:
            json_str = content.strip()
            if json_str.startswith("```json"):
                json_str = json_str[7:]
            if json_str.startswith("```"):
                json_str = json_str[3:]
            if json_str.endswith("```"):
                json_str = json_str[:-3]

            json_str = json_str.strip()

            try:
                result = json.loads(json_str)
            except json.JSONDecodeError:
                start = json_str.find("{")
                end = json_str.rfind("}")
                if start != -1 and end != -1 and end > start:
                    json_str = json_str[start:end + 1]
                    result = json.loads(json_str)
                else:
                    raise

            return {
                "command": result.get("command", ""),
                "explanation": result.get("explanation", ""),
                "danger_level": result.get("danger_level", "LOW"),
                "requires_confirmation": result.get("requires_confirmation", False)
            }

        except json.JSONDecodeError:
            logger.error(f"JSON解析失败: {content}")
            return {
                "command": "",
                "explanation": "命令解析失败，请重试",
                "danger_level": "LOW",
                "requires_confirmation": False
            }

    def _validate_and_adjust(self, result: Dict[str, str]) -> Dict[str, str]:
        command = result.get("command", "").strip()
        danger_level = result.get("danger_level", "LOW").upper()
        requires_confirmation = result.get("requires_confirmation", False)

        if not command:
            return result

        if command in SAFE_COMMANDS:
            danger_level = "LOW"
            requires_confirmation = False
        else:
            for pattern in DANGEROUS_PATTERNS:
                if re.search(pattern, command, re.IGNORECASE):
                    danger_level = "HIGH"
                    requires_confirmation = True
                    break

            if danger_level not in ["LOW", "MEDIUM", "HIGH"]:
                danger_level = "MEDIUM"
                requires_confirmation = True

        return {
            "command": command,
            "explanation": result.get("explanation", f"执行命令: {command}"),
            "danger_level": danger_level,
            "requires_confirmation": requires_confirmation
        }

    def get_command_info(self, user_input: str) -> Optional[Dict[str, str]]:
        result = self.translate_to_command(user_input)
        if result.get("command"):
            return result
        return None