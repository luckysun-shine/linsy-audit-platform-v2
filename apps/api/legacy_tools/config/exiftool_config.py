"""
ExifTool配置文件
支持通过环境变量配置ExifTool路径
"""
import os
import sys

class ExifToolConfig:
    """ExifTool配置类"""
    
    # 默认路径（Windows）
    DEFAULT_WINDOWS_PATH = r"C:\exiftool\exiftool.exe"
    
    # 默认路径（Linux/Mac）
    DEFAULT_LINUX_PATH = "/usr/bin/exiftool"
    DEFAULT_MAC_PATH = "/usr/local/bin/exiftool"
    
    @classmethod
    def get_exiftool_path(cls):
        """
        获取ExifTool路径
        优先级：
        1. 环境变量 EXIFTOOL_PATH
        2. 系统默认路径（根据操作系统）
        """
        # 首先检查环境变量
        env_path = os.environ.get('EXIFTOOL_PATH')
        if env_path and os.path.exists(env_path):
            return env_path
        
        # 根据操作系统选择默认路径
        if sys.platform == 'win32':
            # Windows系统
            default_paths = [
                cls.DEFAULT_WINDOWS_PATH,
                r"C:\Program Files\ExifTool\exiftool.exe",
                r"D:\exiftool\exiftool.exe",
                # 项目相对路径
                os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'tools', 'exiftool', 'exiftool.exe')
            ]
        elif sys.platform == 'darwin':
            # macOS系统
            default_paths = [
                cls.DEFAULT_MAC_PATH,
                "/opt/homebrew/bin/exiftool",
                "/usr/bin/exiftool"
            ]
        else:
            # Linux系统
            default_paths = [
                cls.DEFAULT_LINUX_PATH,
                "/usr/local/bin/exiftool",
                "/opt/exiftool/exiftool"
            ]
        
        # 检查默认路径是否存在
        for path in default_paths:
            if os.path.exists(path):
                return path
        
        # 如果都找不到，返回第一个默认路径（让调用方处理错误）
        return default_paths[0] if default_paths else None
    
    @classmethod
    def verify_exiftool(cls, exiftool_path=None):
        """
        验证ExifTool是否可用
        返回: (is_available, version, error_message)
        """
        import subprocess
        
        if exiftool_path is None:
            exiftool_path = cls.get_exiftool_path()
        
        if not exiftool_path:
            return False, None, "ExifTool路径未配置"
        
        if not os.path.exists(exiftool_path):
            return False, None, f"ExifTool文件不存在: {exiftool_path}"
        
        try:
            result = subprocess.run(
                [exiftool_path, "-ver"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                version = result.stdout.strip()
                return True, version, None
            else:
                return False, None, f"ExifTool执行失败: {result.stderr}"
        except subprocess.TimeoutExpired:
            return False, None, "ExifTool执行超时"
        except Exception as e:
            return False, None, f"ExifTool验证失败: {str(e)}"
