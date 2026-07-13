"""
股票数据标准化模块
统一处理三个数据源的字段映射和单位转换
"""
from typing import Dict, Any, Optional
from datetime import datetime
from app.utils.timezone import now_utc_naive
import logging

logger = logging.getLogger(__name__)


class StockDataStandardizer:
    """股票数据标准化器"""
    
    @staticmethod
    def format_date(date_value: Any) -> str:
        """
        格式化日期为 YYYY-MM-DD
        
        Args:
            date_value: 日期值,支持多种格式
            
        Returns:
            str: 格式化后的日期字符串 (YYYY-MM-DD)
        """
        if not date_value:
            return ""
        
        date_str = str(date_value).replace('-', '').replace('/', '').replace(' ', '')
        
        # YYYYMMDD → YYYY-MM-DD
        if len(date_str) >= 8 and date_str[:8].isdigit():
            return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
        
        return str(date_value)
    
    @staticmethod
    def get_full_symbol(symbol: str) -> str:
        """
        生成完整股票代码
        
        Args:
            symbol: 6位股票代码
            
        Returns:
            str: 完整代码 (如: 000001.SZ)
        """
        symbol = str(symbol).strip().zfill(6)
        
        # 上海证券交易所
        if symbol.startswith(('60', '68', '90')):
            return f"{symbol}.SH"
        # 深圳证券交易所
        elif symbol.startswith(('00', '30', '20')):
            return f"{symbol}.SZ"
        # 北京证券交易所
        elif symbol.startswith(('8', '4')):
            return f"{symbol}.BJ"
        else:
            # 默认深圳
            return f"{symbol}.SZ"
    
    @classmethod
    def standardize_tushare_daily(cls, raw_data: Dict[str, Any], daily_basic_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        标准化Tushare daily接口数据（可选合并 daily_basic 数据）
        
        关键转换:
        - volume: vol × 100 (手 → 股)
        - amount: amount × 1000 (千元 → 元)
        
        Args:
            raw_data: Tushare daily接口原始数据
            daily_basic_data: Tushare daily_basic接口数据（可选）
            
        Returns:
            Dict: 标准化后的数据
        """
        ts_code = raw_data.get('ts_code', '')
        symbol = ts_code.split('.')[0] if '.' in ts_code else ts_code[:6]
        
        # 计算涨跌幅(如果缺失)
        close = raw_data.get('close')
        pre_close = raw_data.get('pre_close')
        change = raw_data.get('change')
        pct_chg = raw_data.get('pct_chg')
        
        if close and pre_close and pre_close > 0:
            if change is None:
                change = close - pre_close
            if pct_chg is None:
                pct_chg = (change / pre_close) * 100
        
        result = {
            'symbol': symbol,
            'code': symbol,  # 向后兼容
            'full_symbol': ts_code,
            'market': 'CN',
            'trade_date': cls.format_date(raw_data.get('trade_date')),
            'period': 'daily',
            'open': raw_data.get('open'),
            'high': raw_data.get('high'),
            'low': raw_data.get('low'),
            'close': close,
            'pre_close': pre_close,
            'change': change,
            'pct_chg': pct_chg,
            'volume': raw_data.get('vol', 0) * 100,      # 手 → 股 ✅
            'amount': raw_data.get('amount', 0) * 1000,  # 千元 → 元 ✅
            'data_source': 'tushare',  # 记录数据来源（会被调用方覆盖）
            'created_at': now_utc_naive(),
            'updated_at': now_utc_naive(),
            'version': 1
        }
        
        # 合并 daily_basic 数据（如果提供）
        if daily_basic_data:
            result.update({
                'turnover_rate': daily_basic_data.get('turnover_rate'),
                'turnover_rate_f': daily_basic_data.get('turnover_rate_f'),
                'volume_ratio': daily_basic_data.get('volume_ratio'),
                'pe': daily_basic_data.get('pe'),
                'pe_ttm': daily_basic_data.get('pe_ttm'),
                'pb': daily_basic_data.get('pb'),
                'ps': daily_basic_data.get('ps'),
                'ps_ttm': daily_basic_data.get('ps_ttm'),
                'dv_ratio': daily_basic_data.get('dv_ratio'),
                'dv_ttm': daily_basic_data.get('dv_ttm'),
                'total_share': daily_basic_data.get('total_share'),
                'float_share': daily_basic_data.get('float_share'),
                'free_share': daily_basic_data.get('free_share'),
                'total_mv': daily_basic_data.get('total_mv'),
                'circ_mv': daily_basic_data.get('circ_mv'),
            })
        
        return result
    
    @classmethod
    def standardize_tushare_rtk(cls, raw_data: Dict[str, Any], trade_date: str) -> Dict[str, Any]:
        """
        标准化Tushare rt_k接口数据
        
        注意: rt_k接口的成交量和成交额已经是标准单位(股/元),无需转换
        
        Args:
            raw_data: Tushare rt_k接口原始数据
            trade_date: 交易日期 (YYYY-MM-DD)
            
        Returns:
            Dict: 标准化后的数据
        """
        ts_code = raw_data.get('ts_code', '')
        symbol = ts_code.split('.')[0] if '.' in ts_code else ts_code[:6]
        
        # 计算涨跌幅
        close = raw_data.get('close')
        pre_close = raw_data.get('pre_close')
        change = None
        pct_chg = None
        
        if close and pre_close and pre_close > 0:
            change = close - pre_close
            pct_chg = (change / pre_close) * 100
        
        return {
            'symbol': symbol,
            'code': symbol,
            'full_symbol': ts_code,
            'market': 'CN',
            'trade_date': trade_date,
            'period': 'daily',
            'open': raw_data.get('open'),
            'high': raw_data.get('high'),
            'low': raw_data.get('low'),
            'close': close,
            'pre_close': pre_close,
            'change': change,
            'pct_chg': pct_chg,
            'volume': raw_data.get('vol'),      # 已经是股 ✅
            'amount': raw_data.get('amount'),   # 已经是元 ✅
            'num': raw_data.get('num'),
            'data_source': 'tushare_rtk',
            'created_at': now_utc_naive(),
            'updated_at': now_utc_naive(),
            'version': 1
        }
    
    @classmethod
    def standardize_realtime_with_basic(cls, raw_data: Dict[str, Any], trade_date: str, daily_basic_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        标准化实时行情数据并合并市值数据
        
        用途：实时行情同步服务使用，合并实时价格和市值数据
        
        Args:
            raw_data: 实时行情原始数据
            trade_date: 交易日期 (YYYY-MM-DD)
            daily_basic_data: daily_basic数据（可选）
            
        Returns:
            Dict: 标准化后的数据（包含市值字段）
        """
        # 先标准化实时行情
        result = cls.standardize_tushare_rtk(raw_data, trade_date)
        
        # 合并市值数据（如果提供）
        if daily_basic_data:
            result.update({
                'turnover_rate': daily_basic_data.get('turnover_rate'),
                'turnover_rate_f': daily_basic_data.get('turnover_rate_f'),
                'volume_ratio': daily_basic_data.get('volume_ratio'),
                'pe': daily_basic_data.get('pe'),
                'pe_ttm': daily_basic_data.get('pe_ttm'),
                'pb': daily_basic_data.get('pb'),
                'ps': daily_basic_data.get('ps'),
                'ps_ttm': daily_basic_data.get('ps_ttm'),
                'dv_ratio': daily_basic_data.get('dv_ratio'),
                'dv_ttm': daily_basic_data.get('dv_ttm'),
                'total_share': daily_basic_data.get('total_share'),
                'float_share': daily_basic_data.get('float_share'),
                'free_share': daily_basic_data.get('free_share'),
                'total_mv': daily_basic_data.get('total_mv'),
                'circ_mv': daily_basic_data.get('circ_mv'),
            })
        
        return result
    
    @classmethod
    def standardize_akshare_hist(cls, raw_data: Dict[str, Any], symbol: str) -> Dict[str, Any]:
        """
        标准化AKShare历史数据
        
        注意: AKShare的成交量和成交额已经是标准单位(股/元),无需转换
        
        Args:
            raw_data: AKShare历史数据(中文列名)
            symbol: 股票代码
            
        Returns:
            Dict: 标准化后的数据
        """
        # 中文列名映射
        column_mapping = {
            '日期': 'trade_date',
            '开盘': 'open',
            '收盘': 'close',
            '最高': 'high',
            '最低': 'low',
            '成交量': 'volume',
            '成交额': 'amount',
            '振幅': 'amplitude',
            '涨跌幅': 'pct_chg',
            '涨跌额': 'change',
            '换手率': 'turnover_rate'
        }
        
        standardized = {
            'symbol': symbol,
            'code': symbol,
            'full_symbol': cls.get_full_symbol(symbol),
            'market': 'CN',
            'period': 'daily',
            'data_source': 'akshare',
            'created_at': now_utc_naive(),
            'updated_at': now_utc_naive(),
            'version': 1
        }
        
        # 映射字段
        for cn_key, en_key in column_mapping.items():
            if cn_key in raw_data:
                value = raw_data[cn_key]
                if en_key == 'trade_date':
                    value = cls.format_date(value)
                standardized[en_key] = value
        
        # 计算缺失字段
        if 'close' in standardized and 'change' in standardized and 'pre_close' not in standardized:
            standardized['pre_close'] = standardized['close'] - standardized['change']
        
        return standardized
    
class StockDataValidator:
    """股票数据验证器"""
    
    @staticmethod
    def validate_quote(data: Dict[str, Any]) -> bool:
        """
        验证行情数据完整性

        规则：
        - symbol、trade_date、data_source 必填
        - open/high/low/close 四个价格字段必须全部存在且为有效正数（不能是 None 或 NaN）
        - volume/amount 可以为 None，但不能为负数
        """
        import math

        # 必填字段
        required_fields = ['symbol', 'trade_date', 'data_source']
        for field in required_fields:
            if not data.get(field):
                logger.warning(f"⚠️ 缺少必填字段: {field}")
                return False

        # 四个价格字段必须全部有效（不能是 None 或 NaN）
        price_fields = ['open', 'high', 'low', 'close']
        for field in price_fields:
            val = data.get(field)
            if val is None:
                logger.warning(f"⚠️ 价格字段为空: {field}")
                return False
            try:
                fval = float(val)
            except (TypeError, ValueError):
                logger.warning(f"⚠️ 价格字段无法转换为数字: {field}={val}")
                return False
            if math.isnan(fval) or math.isinf(fval):
                logger.warning(f"⚠️ 价格字段为 NaN/Inf: {field}={val}")
                return False
            if fval <= 0:
                logger.warning(f"⚠️ 价格字段不合理（<=0）: {field}={fval}")
                return False

        # 成交量/额合理性（允许为 None，但不能为负）
        volume = data.get('volume')
        amount = data.get('amount')
        if volume is not None and not math.isnan(float(volume)) and float(volume) < 0:
            logger.warning(f"⚠️ 成交量为负: {volume}")
            return False
        if amount is not None and not math.isnan(float(amount)) and float(amount) < 0:
            logger.warning(f"⚠️ 成交额为负: {amount}")
            return False

        return True
    
    @staticmethod
    def validate_unit(data: Dict[str, Any]) -> Dict[str, str]:
        """
        验证数据单位是否正确
        
        Args:
            data: 行情数据
            
        Returns:
            Dict[str, str]: 问题描述字典,空字典表示无问题
        """
        issues = {}
        
        # 检查成交量单位(应该是股,不应该太小)
        volume = data.get('volume')
        if volume and volume < 100:
            issues['volume'] = f"成交量过小({volume}),可能单位错误(应为股)"
        
        # 检查成交额单位(应该是元,不应该太小)
        amount = data.get('amount')
        if amount and amount < 1000:
            issues['amount'] = f"成交额过小({amount}),可能单位错误(应为元)"
        
        return issues
