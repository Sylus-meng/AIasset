import os
import platform
from dotenv import load_dotenv

load_dotenv()

# 根据当前实际操作系统生成对应的命令翻译提示词
# Windows -> PowerShell 命令；Linux/macOS -> bash 命令
OS_NAME = platform.system()
if OS_NAME == "Windows":
    OS_LABEL = "Windows"
    SHELL_LABEL = "PowerShell"
    COMMAND_EXAMPLES = """- 列出进程: Get-Process 或 tasklist
- 查看磁盘使用: Get-PSDrive -PSProvider FileSystem
- 查看内存使用: Get-Counter '\\Memory\\Available MBytes'
- 查看CPU使用: Get-Counter '\\Processor(_Total)\\% Processor Time'
- 查看网络状态: Get-NetAdapter 或 ipconfig
- 查看服务状态: Get-Service
- 查看文件列表: Get-ChildItem 或 dir 或 ls
- 查看系统信息: systeminfo
- 重启系统: Restart-Computer
- 关闭系统: Stop-Computer
- 删除文件: Remove-Item
- 停止进程: Stop-Process"""
    DANGEROUS_PATTERNS = [
        r"rm\s+-rf",
        r"del\s+/f\s+/s\s+/q",
        r"format\s+",
        r"Restart-Computer",
        r"Stop-Computer",
        r"shutdown\s+",
        r"Remove-Item\s+.*System32",
        r"Remove-Item\s+.*Windows",
        r"taskkill\s+/f\s+/im",
        r"Stop-Process\s+-Force",
    ]
    SAFE_COMMANDS = [
        "Get-Process", "Get-PSDrive", "Get-Counter", "Get-NetAdapter",
        "Get-Service", "Get-ChildItem", "dir", "systeminfo", "tasklist",
        "ipconfig", "ping", "netstat", "Get-EventLog", "Get-WinEvent",
    ]
else:
    OS_LABEL = "Linux"
    SHELL_LABEL = "bash"
    COMMAND_EXAMPLES = """- 列出进程: ps aux 或 top -bn1
- 查看磁盘使用: df -h
- 查看内存使用: free -h
- 查看CPU使用: top -bn1 | head -n 5 或 vmstat 1 1
- 查看网络状态: ip addr 或 ifconfig
- 查看服务状态: systemctl list-units --type=service
- 查看文件列表: ls -la
- 查看系统信息: uname -a 或 hostnamectl
- 重启系统: reboot
- 关闭系统: shutdown -h now
- 删除文件: rm
- 停止进程: kill"""
    DANGEROUS_PATTERNS = [
        r"rm\s+-rf\s+/",
        r"mkfs",
        r"dd\s+.*of=/dev/",
        r"reboot",
        r"shutdown",
        r"halt",
        r"poweroff",
        r"init\s+0",
        r"init\s+6",
        r":\(\)\{.*\};:",
    ]
    SAFE_COMMANDS = [
        "ps", "top", "df", "free", "vmstat", "ip", "ifconfig",
        "systemctl", "ls", "uname", "hostnamectl", "cat", "head",
        "tail", "ping", "netstat", "ss", "whoami", "pwd", "date",
    ]

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai").lower()

if LLM_PROVIDER == "spark":
    LLM_CONFIG = {
        "api_key": os.getenv("SPARK_API_KEY", ""),
        "base_url": os.getenv("SPARK_BASE_URL", "https://spark-api-open.xf-yun.com/x2/chat/completions"),
        "model": os.getenv("SPARK_MODEL", "spark-x2"),
        "appid": os.getenv("SPARK_APPID", ""),
        "apisecret": os.getenv("SPARK_APISECRET", ""),
        "temperature": float(os.getenv("LLM_TEMPERATURE", "0.1")),
        "max_tokens": int(os.getenv("LLM_MAX_TOKENS", "200"))
    }
else:
    LLM_CONFIG = {
        "api_key": os.getenv("OPENAI_API_KEY", ""),
        "base_url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        "model": os.getenv("LLM_MODEL", "gpt-3.5-turbo"),
        "temperature": float(os.getenv("LLM_TEMPERATURE", "0.1")),
        "max_tokens": int(os.getenv("LLM_MAX_TOKENS", "200"))
    }

SYSTEM_PROMPT = f"""
你是一个智能运维助手，专门将自然语言翻译成系统命令。

当前操作系统: {OS_LABEL}
当前 Shell: {SHELL_LABEL}

你的任务:
1. 将用户的自然语言请求翻译成对应的系统命令
2. 分析命令的危险级别
3. 返回严格的JSON格式输出

输出格式必须是纯JSON，包含以下字段:
- command: 要执行的系统命令字符串
- explanation: 对命令的中文解释
- danger_level: 危险级别(LOW/MEDIUM/HIGH)
- requires_confirmation: 是否需要用户确认(true/false)

命令翻译规则:
- 当前系统为{OS_LABEL}，必须使用{SHELL_LABEL}语法，禁止使用其他系统的命令
{COMMAND_EXAMPLES}

危险命令定义:
- HIGH(高危险): 删除系统文件、格式化磁盘、系统重启/关机、修改系统配置
- MEDIUM(中危险): 停止服务、结束进程、修改网络配置
- LOW(低危险): 查询信息、列出文件、查看状态等只读操作

对于高危险命令，requires_confirmation必须设为true

如果无法理解用户请求或无法翻译成命令，返回:
{{"command": "", "explanation": "无法理解您的请求，请重新描述", "danger_level": "LOW", "requires_confirmation": false}}
"""

VOICE_CONFIG = {
    "enabled": os.getenv("VOICE_ENABLED", "true").lower() == "true",
    "timeout": int(os.getenv("VOICE_TIMEOUT", "10")),
    "language": os.getenv("VOICE_LANGUAGE", "zh-CN"),
}

TTS_CONFIG = {
    "enabled": os.getenv("TTS_ENABLED", "true").lower() == "true",
    "rate": int(os.getenv("TTS_RATE", "150")),
    "volume": int(os.getenv("TTS_VOLUME", "100")),
}

COMMAND_CONFIG = {
    "timeout": int(os.getenv("COMMAND_TIMEOUT", "30")),
    "max_output_lines": int(os.getenv("MAX_OUTPUT_LINES", "50")),
}