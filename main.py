import sys
import logging

# 修复 Windows 中文控制台默认 GBK 编码导致的两个问题：
# 1) ✓ (\u2713)、✗ (\u2717) 等符号不在 GBK 字符集内，输出时抛 UnicodeEncodeError 直接崩溃
# 2) 中文通过 rich 的 legacy_windows_render 输出时变成乱码 (mojibake)
# 把 stdout/stderr 重配为 UTF-8，遇到无法编码的字符用 replace 兜底，避免再崩
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.table import Table

from nlu_engine import NLUEngine
from command_executor import CommandExecutor
from voice_input import VoiceInput
from tts_output import TTSOutput
from config import LLM_CONFIG

logging.basicConfig(level=logging.WARNING)

console = Console()


class AIOpsAssistant:
    def __init__(self):
        self.nlu_engine = NLUEngine()
        self.command_executor = CommandExecutor()
        self.voice_input = VoiceInput()
        self.tts_output = TTSOutput()
        self.history = []

    def print_header(self):
        header_text = Text("AI 辅助运维工具", style="bold magenta", justify="center")
        sub_text = Text("基于 Python + LLM 模型", style="dim cyan", justify="center")
        console.print(Panel(header_text))
        console.print(sub_text)
        console.print()

    def print_help(self):
        table = Table(title="使用帮助")
        table.add_column("命令", style="cyan")
        table.add_column("说明", style="green")
        table.add_row("语音输入", "按 V 键开始语音输入")
        table.add_row("文本输入", "直接输入自然语言命令")
        table.add_row("退出", "输入 exit 或按 Ctrl+C 退出")
        table.add_row("历史", "输入 history 查看历史记录")
        table.add_row("帮助", "输入 help 查看帮助信息")
        console.print(table)
        console.print()

    def print_command_info(self, command_info):
        command = command_info.get("command", "")
        explanation = command_info.get("explanation", "")
        danger_level = command_info.get("danger_level", "LOW")
        requires_confirmation = command_info.get("requires_confirmation", False)

        danger_colors = {
            "LOW": "green",
            "MEDIUM": "yellow",
            "HIGH": "red"
        }

        console.print(f"\n[bold]识别结果:[/bold]")
        console.print(f"  [cyan]命令:[/cyan] {command}")
        console.print(f"  [cyan]解释:[/cyan] {explanation}")
        console.print(f"  [cyan]危险级别:[/cyan] [{danger_colors.get(danger_level, 'white')}]{danger_level}[/{danger_colors.get(danger_level, 'white')}]")

        if requires_confirmation:
            console.print(f"  [red]需要确认执行[/red]")

    def get_user_input(self) -> str:
        while True:
            try:
                user_input = console.input("[bold green]>>>[/bold green] ")
                return user_input.strip()
            except KeyboardInterrupt:
                console.print("\n[yellow]退出程序[/yellow]")
                sys.exit(0)

    def handle_input(self, user_input: str) -> bool:
        if not user_input:
            return True

        if user_input.lower() == "exit":
            console.print("[yellow]退出程序[/yellow]")
            return False

        if user_input.lower() == "help":
            self.print_help()
            return True

        if user_input.lower() == "history":
            self.print_history()
            return True

        if user_input.lower() == "v" or user_input.lower() == "voice":
            if not self.voice_input.model:
                console.print("[yellow]语音模型未加载，请先下载Vosk中文模型[/yellow]")
                console.print("[cyan]请使用文本输入模式，直接输入中文命令[/cyan]")
                return True
            console.print("[cyan]请开始说话...[/cyan]")
            voice_text = self.voice_input.listen()
            if not voice_text:
                console.print("[red]无法识别语音，请重试或使用文本输入[/red]")
                return True

            # 语音识别结果确认/纠正环节
            # Vosk 轻量模型中文识别经常出错，这里给用户一次修正机会再决定是否继续
            console.print(f"\n[cyan]识别到:[/cyan] [bold yellow]{voice_text}[/bold yellow]")
            console.print("[dim]按回车直接使用识别结果；输入文字修正后执行；输入 n 取消[/dim]")
            try:
                confirm = console.input("[bold green]>>>[/bold green] ").strip()
            except KeyboardInterrupt:
                console.print("\n[yellow]已取消语音输入[/yellow]")
                return True

            if confirm.lower() == "n":
                console.print("[yellow]已取消本次语音输入[/yellow]")
                return True

            # 用户输入了修正文字，用修正后的文本代替识别结果
            final_text = confirm if confirm else voice_text
            if confirm:
                console.print(f"[green]使用修正文本:[/green] {final_text}")
            self.process_command(final_text)
            return True

        self.process_command(user_input)
        return True

    def process_command(self, user_input: str):
        console.print(f"\n[bold]处理请求:[/bold] {user_input}")

        command_info = self.nlu_engine.translate_to_command(user_input)

        if not command_info.get("command"):
            console.print(f"[red]{command_info.get('explanation', '无法处理请求')}[/red]")
            self.tts_output.speak(command_info.get("explanation", "无法处理请求"))
            return

        self.print_command_info(command_info)

        if command_info.get("requires_confirmation"):
            confirm = console.input("[bold red]确认执行此命令? (y/N)[/bold red] ")
            if confirm.lower() != "y":
                console.print("[yellow]已取消执行[/yellow]")
                return

        console.print("\n[cyan]执行中...[/cyan]")
        result = self.command_executor.execute(command_info["command"])

        self.print_result(result)
        self.save_history(user_input, command_info["command"], result)

        if result["success"]:
            summary = f"命令执行成功，结果已显示"
        else:
            summary = f"命令执行失败: {result.get('error', '')}"

        self.tts_output.speak_short(summary)

    def print_result(self, result):
        if result["success"]:
            console.print(f"\n[bold green]执行成功[/bold green]")
            if result["output"]:
                console.print(Panel(result["output"], title="输出结果"))
        else:
            console.print(f"\n[bold red]执行失败[/bold red]")
            if result["error"]:
                console.print(f"[red]错误信息:[/red] {result['error']}")
            if result["output"]:
                console.print(f"[yellow]部分输出:[/yellow] {result['output']}")
        console.print()

    def save_history(self, user_input, command, result):
        self.history.append({
            "input": user_input,
            "command": command,
            "success": result["success"],
            "output": result["output"][:100] if result["output"] else ""
        })
        if len(self.history) > 20:
            self.history = self.history[-20:]

    def print_history(self):
        if not self.history:
            console.print("[yellow]暂无历史记录[/yellow]")
            return

        table = Table(title="执行历史")
        table.add_column("序号", style="cyan")
        table.add_column("输入", style="green")
        table.add_column("命令", style="blue")
        table.add_column("状态", style="magenta")

        for i, item in enumerate(self.history, 1):
            status = "成功" if item["success"] else "失败"
            status_color = "green" if item["success"] else "red"
            table.add_row(
                str(i),
                item["input"],
                item["command"],
                f"[{status_color}]{status}[/{status_color}]"
            )

        console.print(table)
        console.print()

    def run(self):
        self.print_header()
        self.print_help()

        if not LLM_CONFIG["api_key"]:
            console.print("[bold red]警告: 未配置 OPENAI_API_KEY[/bold red]")
            console.print("[yellow]请在 .env 文件中配置 API Key[/yellow]")
            console.print()

        voice_available = self.voice_input.is_available()
        if voice_available:
            console.print("[green]✓ 语音输入可用[/green]")
        else:
            console.print("[yellow]✗ 语音输入不可用，请检查麦克风[/yellow]")
        console.print()

        while True:
            user_input = self.get_user_input()
            if not self.handle_input(user_input):
                break


if __name__ == "__main__":
    assistant = AIOpsAssistant()
    assistant.run()