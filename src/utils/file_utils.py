"""
文件工具
"""

import platform
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

from PySide6.QtWidgets import QFileDialog, QWidget


def get_resource_path(relative_path: str) -> Path:
    """
    获取资源文件的绝对路径
    支持开发环境和 PyInstaller 打包后的环境

    Args:
        relative_path: 相对于项目根目录的路径

    Returns:
        资源文件的绝对路径
    """
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        # PyInstaller 打包后的环境
        base_path = Path(bundle)
    else:
        # 开发环境 - 项目根目录
        base_path = Path(__file__).parent.parent.parent

    return base_path / relative_path


def format_file_size(bytes_size: int) -> str:
    """格式化文件大小"""
    if bytes_size < 1024:
        return f"{bytes_size} B"
    elif bytes_size < 1024 * 1024:
        return f"{bytes_size / 1024:.1f} KB"
    elif bytes_size < 1024 * 1024 * 1024:
        return f"{bytes_size / (1024 * 1024):.1f} MB"
    else:
        return f"{bytes_size / (1024 * 1024 * 1024):.2f} GB"


def select_files(
    parent_widget: Optional[QWidget] = None,
    file_filter: str = "PDF Files (*.pdf)",
    multiple: bool = True,
) -> List[str]:
    """选择文件对话框"""
    caption = "选择 CSV 术语表" if "*.csv" in file_filter else "选择 PDF 文件"
    if multiple:
        files, _ = QFileDialog.getOpenFileNames(parent_widget, caption, "", file_filter)
        return files
    else:
        file, _ = QFileDialog.getOpenFileName(parent_widget, caption, "", file_filter)
        return [file] if file else []


def select_directory(
    parent_widget: Optional[QWidget] = None, caption: str = "选择目录"
) -> Optional[str]:
    """选择目录对话框"""
    directory = QFileDialog.getExistingDirectory(parent_widget, caption, "")
    return directory if directory else None


def open_file_location(file_path: str) -> bool:
    """Ask the native file manager to reveal the output."""
    path = Path(file_path).absolute()
    if not path.is_file():
        return False

    if platform.system() == "Windows":
        command = ["explorer", "/select,", str(path)]
    elif platform.system() == "Darwin":
        command = ["open", "-R", str(path)]
    else:
        return open_file(str(path.parent), directory=True)
    try:
        result = subprocess.run(command, check=False, timeout=5)
        # Explorer can return 1 on hand-off to an existing process.
        return result.returncode == 0 or (
            platform.system() == "Windows" and result.returncode == 1
        )
    except (OSError, subprocess.SubprocessError):
        return False


def open_file(file_path: str, *, directory: bool = False) -> bool:
    """Delegate to Qt rather than blocking until a desktop viewer exits."""
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    path = Path(file_path).absolute()
    if not (path.is_dir() if directory else path.is_file()):
        return False
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
