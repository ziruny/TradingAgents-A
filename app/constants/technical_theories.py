"""
技术分析理论常量定义

统一定义所有技术分析理论的元数据，供高级技术分析和热点推送模块共同使用。
"""

from typing import Dict, List


# 技术分析理论元数据
TECHNICAL_THEORIES: Dict[str, Dict[str, str]] = {
    'candlestick': {
        'id': 'candlestick',
        'name': '蜡烛图形态',
        'description': '识别 60+ 种经典蜡烛图形态（如早晨之星、黄昏之星、锤子线等）',
        'library': 'TA-Lib',
        'enabled': True
    },
    'harmonic': {
        'id': 'harmonic',
        'name': '和谐交易',
        'description': '识别和谐交易形态（Gartley、Butterfly、Bat、Crab、Shark）',
        'library': 'pyharmonics',
        'enabled': True
    },
    'fibonacci': {
        'id': 'fibonacci',
        'name': '斐波那契',
        'description': '计算斐波那契回调位和扩展位，识别关键支撑阻力位',
        'library': 'scipy',
        'enabled': True
    },
    'market_structure': {
        'id': 'market_structure',
        'name': '市场结构',
        'description': '分析趋势、支撑阻力位、摆动高低点',
        'library': 'scipy',
        'enabled': True
    },
    'pattern': {
        'id': 'pattern',
        'name': '形态识别',
        'description': '识别经典技术形态（头肩顶/底、双顶/底、三角形等）',
        'library': 'scipy',
        'enabled': True
    },
    'volume_price': {
        'id': 'volume_price',
        'name': '量价分析',
        'description': '分析成交量与价格的关系，识别量价配合信号（量价齐升/背离/放量突破等）',
        'library': 'TA-Lib + pandas',
        'enabled': True
    }
}


def get_theory_metadata(theory_id: str) -> Dict[str, str]:
    """
    获取单个理论的元数据
    
    Args:
        theory_id: 理论ID
        
    Returns:
        理论元数据，如果不存在则返回默认值
    """
    return TECHNICAL_THEORIES.get(theory_id, {
        'id': theory_id,
        'name': theory_id,
        'description': '未知分析器',
        'library': 'unknown',
        'enabled': False
    })


def get_all_theories() -> List[Dict[str, str]]:
    """
    获取所有理论的元数据列表
    
    Returns:
        理论元数据列表
    """
    return list(TECHNICAL_THEORIES.values())


def get_enabled_theories() -> List[Dict[str, str]]:
    """
    获取所有启用的理论
    
    Returns:
        启用的理论元数据列表
    """
    return [theory for theory in TECHNICAL_THEORIES.values() if theory.get('enabled', False)]


def get_theory_ids() -> List[str]:
    """
    获取所有理论ID列表
    
    Returns:
        理论ID列表
    """
    return list(TECHNICAL_THEORIES.keys())


def get_enabled_theory_ids() -> List[str]:
    """
    获取所有启用的理论ID列表
    
    Returns:
        启用的理论ID列表
    """
    return [theory_id for theory_id, theory in TECHNICAL_THEORIES.items() if theory.get('enabled', False)]
