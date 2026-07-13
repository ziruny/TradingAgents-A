"""
新闻平台配置常量

统一管理所有支持的新闻平台，确保前后端一致。
数据来源：NewsNow 信息源配置
"""

from typing import Dict, List, Tuple


# 🔥 当前开放的平台（用户可以选择的平台）
# 格式：平台ID -> (API ID, 平台名称)
ENABLED_PLATFORMS: Dict[str, Tuple[str, str]] = {
    # === 社交/短视频/娱乐类 ===
    "weibo": ("weibo", "微博"),
    "zhihu": ("zhihu", "知乎"),
    "tieba": ("tieba", "贴吧"),
    
    # === 综合新闻媒体类 ===
    "toutiao": ("toutiao", "今日头条"),
    "baidu": ("baidu", "百度热搜"),
    "thepaper": ("thepaper", "澎湃新闻"),
    "ifeng": ("ifeng", "凤凰网"),
    
    # === 财经投资类 ===
    "wallstreetcn-hot": ("wallstreetcn-hot", "华尔街见闻 最热"),
    "cls-hot": ("cls-hot", "财联社热门"),
    "xueqiu": ("xueqiu", "雪球"),
    "jin10": ("jin10", "金十数据"),
    
    # === 科技类平台 ===
    "ithome": ("ithome", "IT之家"),
    "juejin": ("juejin", "掘金"),
    "sspai": ("sspai", "少数派"),
}


# 🔥 默认勾选的平台（新用户进来默认全选）
# 这是 ENABLED_PLATFORMS 的所有键
DEFAULT_ENABLED_PLATFORMS: List[str] = list(ENABLED_PLATFORMS.keys())


# 🔥 未开放的平台（暂时不对用户开放，将来可能开放）
DISABLED_PLATFORMS: Dict[str, Tuple[str, str]] = {
    # === 综合新闻媒体类 ===
    "cankaoxiaoxi": ("cankaoxiaoxi", "参考消息"),
    "sputniknewscn": ("sputniknewscn", "卫星通讯社"),
    "zaobao": ("zaobao", "联合早报"),
    "mktnews": ("mktnews", "MKT新闻"),
    "kaopu": ("kaopu", "靠谱新闻"),
    
    # === 财经投资类 ===
    "wallstreetcn-quick": ("wallstreetcn-quick", "华尔街见闻 快讯"),
    "wallstreetcn-news": ("wallstreetcn-news", "华尔街见闻 最新"),
    "gelonghui": ("gelonghui", "格隆汇"),
    "fastbull": ("fastbull", "快讯通"),
    "tencent-hot": ("tencent-hot", "腾讯新闻 综合早报"),
    "cls-telegraph": ("cls-telegraph", "财联社 电报"),
    "cls-depth": ("cls-depth", "财联社 深度"),
    "fastbull-express": ("fastbull-express", "法布财经 快讯"),
    "fastbull-news": ("fastbull-news", "法布财经 头条"),
    
    # === 社交/短视频/娱乐类 ===
    "douyin": ("douyin", "抖音"),
    "bilibili-hot-search": ("bilibili-hot-search", "bilibili 热搜"),
    "hupu": ("hupu", "虎扑"),
    
    # === 科技类平台 ===
    "github": ("github", "GitHub"),
    "hackernews": ("hackernews", "Hacker News"),
    "solidot": ("solidot", "Solidot"),
    "v2ex": ("v2ex", "V2EX"),
    "nowcoder": ("nowcoder", "牛客网"),
    "pcbeta": ("pcbeta", "远景论坛"),
    "producthunt": ("producthunt", "ProductHunt"),
    
    # === 其他/工具类 ===
    "chongbuluo": ("chongbuluo", "虫部落"),
}


# 🔥 失败的渠道（暂时不可用，保留以便将来修复）
FAILED_PLATFORMS: Dict[str, Tuple[str, str, str]] = {
    # 平台ID -> (API ID, 平台名称, 失败原因)
    "sina": ("sina", "新浪", "接口可能已变更"),
    "sohu": ("sohu", "搜狐", "接口可能已变更"),
    "ghxi": ("ghxi", "国海证券", "接口可能已变更"),
    "kuaishou": ("kuaishou", "快手", "接口可能已变更"),
    "smzdm": ("smzdm", "什么值得买", "接口可能已变更"),
    "36kr": ("36kr", "36氪", "接口可能已变更"),
    "linuxdo": ("linuxdo", "LinuxDo", "接口可能已变更"),
}


def get_all_platforms() -> List[Dict[str, str]]:
    """
    获取所有开放的平台列表（用于前端显示）
    
    Returns:
        平台列表，格式：[{"id": "weibo", "name": "微博"}, ...]
    """
    return [
        {"id": platform_id, "name": name}
        for platform_id, (_, name) in ENABLED_PLATFORMS.items()
    ]


def get_platform_name(platform_id: str) -> str:
    """
    根据平台ID获取平台名称
    
    Args:
        platform_id: 平台ID
        
    Returns:
        平台名称，如果不存在则返回平台ID
    """
    if platform_id in ENABLED_PLATFORMS:
        return ENABLED_PLATFORMS[platform_id][1]
    elif platform_id in DISABLED_PLATFORMS:
        return DISABLED_PLATFORMS[platform_id][1]
    elif platform_id in FAILED_PLATFORMS:
        return FAILED_PLATFORMS[platform_id][1]
    else:
        return platform_id


def get_platform_api_id(platform_id: str) -> str:
    """
    根据平台ID获取API ID（用于调用 NewsNow API）
    
    Args:
        platform_id: 平台ID
        
    Returns:
        API ID，如果不存在则返回平台ID
    """
    if platform_id in ENABLED_PLATFORMS:
        return ENABLED_PLATFORMS[platform_id][0]
    elif platform_id in DISABLED_PLATFORMS:
        return DISABLED_PLATFORMS[platform_id][0]
    elif platform_id in FAILED_PLATFORMS:
        return FAILED_PLATFORMS[platform_id][0]
    else:
        return platform_id


def is_platform_available(platform_id: str) -> bool:
    """
    检查平台是否可用（已开放）
    
    Args:
        platform_id: 平台ID
        
    Returns:
        是否可用
    """
    return platform_id in ENABLED_PLATFORMS
