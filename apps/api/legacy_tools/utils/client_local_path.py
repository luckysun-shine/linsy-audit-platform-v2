"""拼接用户电脑上的本地文件路径（用于 Excel 超链接，不要求服务端文件存在）"""
import os
from pathlib import PureWindowsPath


def normalize_client_root(root):
    if not root:
        return ''
    s = str(root).strip().strip('"').strip("'")
    return s.rstrip('\\/')


def join_client_local_path(local_root, relative_path):
    """
    将用户填写的本地根目录与上传时的相对路径拼成绝对路径。
    relative_path 来自 webkitRelativePath 或文件名。
    """
    root = normalize_client_root(local_root)
    rel = str(relative_path or '').strip().replace('/', '\\')
    if not root:
        return ''
    if not rel:
        return root
    return str(PureWindowsPath(root) / PureWindowsPath(rel.replace('\\', '/')))


def client_path_to_uri(local_path):
    """
    用户本地绝对路径 → Excel 可用的 file:// URI。
    注意：不可使用 Path.as_uri()，否则中文会被 %XX 编码，Excel 在 Windows 上无法打开。
    """
    if not local_path:
        return None
    s = str(local_path).strip().strip('"').strip("'")
    if not s:
        return None

    s = s.replace('/', '\\')

    # Windows: C:\Users\... → file:///C:/Users/...（保留中文，不 URL 编码）
    if len(s) >= 2 and s[1] == ':':
        drive = s[0].upper()
        rest = s[2:].lstrip('\\/')
        parts = [p for p in rest.split('\\') if p]
        return 'file:///' + drive + ':/' + '/'.join(parts)

    # UNC: \\server\share\file → file://server/share/file
    if s.startswith('\\\\'):
        unc = s.lstrip('\\').replace('\\', '/')
        return f'file://{unc}'

    return None


def path_has_non_ascii(path):
    return any(ord(c) > 127 for c in str(path or ''))


def excel_formula_escape(text):
    """Excel 公式字符串内双引号转义"""
    return str(text or '').replace('"', '""')


def should_use_excel_hyperlink_formula(path, display_text=''):
    """
    是否用 =HYPERLINK() 而非 cell.hyperlink。
    含中文、① 等符号，或路径分隔符 / 时，裸 file:// 在 Excel 中易失效。
    """
    combined = f'{path}|{display_text}'
    if path_has_non_ascii(combined):
        return True
    # 相对路径中的 / 在部分 Excel 版本下裸链接解析异常，统一走公式更稳
    if '/' in str(display_text or '') or '/' in str(path or '').replace('://', ''):
        return True
    return False
