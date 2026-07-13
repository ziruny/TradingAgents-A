"""
分析路由共享代码

包含共享的请求模型和辅助函数
"""

# ==================== 辅助函数 ====================

def safe_string(value, default=""):
    """安全地转换为字符串"""
    if value is None:
        return default
    if isinstance(value, str):
        return value
    return str(value)


def safe_number(value, default=0):
    """安全地转换为数字"""
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return value
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def safe_list(value, default=None):
    """安全地转换为列表"""
    if default is None:
        default = []
    if value is None:
        return default
    if isinstance(value, list):
        return value
    return default


def safe_dict(value, default=None):
    """安全地转换为字典"""
    if default is None:
        default = {}
    if value is None:
        return default
    if isinstance(value, dict):
        return value
    return default
