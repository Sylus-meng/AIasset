import subprocess
import logging
import platform
from typing import Dict, Optional

from config import COMMAND_CONFIG

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class CommandExecutor:
    def __init__(self):
        self.timeout = COMMAND_CONFIG["timeout"]
        self.max_output_lines = COMMAND_CONFIG["max_output_lines"]
        self.os_type = platform.system().lower()

    def execute(self, command: str) -> Dict[str, str]:
        if not command.strip():
            return {
                "success": False,
                "output": "命令为空",
                "error": "未提供命令",
                "return_code": -1
            }

        logger.info(f"执行命令: {command}")

        try:
            if self.os_type == "windows":
                process = subprocess.Popen(
                    ["powershell", "-NoProfile", "-Command", command],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="ignore"
                )
            else:
                # Linux/macOS: 显式使用 /bin/bash，保证管道、&& 等语法可用
                process = subprocess.Popen(
                    ["/bin/bash", "-c", command],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="ignore"
                )

            stdout, stderr = process.communicate(timeout=self.timeout)
            return_code = process.returncode

            output = stdout.strip() if stdout else ""
            error = stderr.strip() if stderr else ""

            if return_code == 0:
                result_output = self._truncate_output(output)
                logger.info(f"命令执行成功: {return_code}")
                return {
                    "success": True,
                    "output": result_output,
                    "error": "",
                    "return_code": return_code
                }
            else:
                logger.error(f"命令执行失败: {return_code}, 错误: {error}")
                return {
                    "success": False,
                    "output": output,
                    "error": error,
                    "return_code": return_code
                }

        except subprocess.TimeoutExpired:
            logger.error(f"命令执行超时 ({self.timeout}s)")
            return {
                "success": False,
                "output": "",
                "error": f"命令执行超时，超过{self.timeout}秒",
                "return_code": -2
            }
        except Exception as e:
            logger.error(f"命令执行异常: {str(e)}")
            return {
                "success": False,
                "output": "",
                "error": str(e),
                "return_code": -3
            }

    def _truncate_output(self, output: str) -> str:
        lines = output.split("\n")
        if len(lines) > self.max_output_lines:
            truncated = lines[:self.max_output_lines]
            truncated.append(f"\n... (省略 {len(lines) - self.max_output_lines} 行)")
            return "\n".join(truncated)
        return output

    def preview_command(self, command: str) -> str:
        return f"即将执行: {command}\n操作系统: {self.os_type}"

    def is_safe_command(self, command: str) -> bool:
        safe_prefixes = [
            "Get-", "dir", "ls", "cat", "type", "echo", "ping",
            "ipconfig", "netstat", "systeminfo", "tasklist", "whoami"
        ]
        return any(command.lower().strip().startswith(prefix) for prefix in safe_prefixes)