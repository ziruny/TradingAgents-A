#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LLM 响应处理工具

统一处理 OpenAI 和 Anthropic 接口的响应格式差异
"""

import json
import re
from typing import Dict, Any, Union, List
from tradingagents.utils.logging_init import get_logger

logger = get_logger(__name__)


class ResponseHandler:
    """LLM 响应处理器 - 统一处理不同接口的响应格式"""
    
    @staticmethod
    def extract_text(response: Any) -> str:
        """
        从 LLM 响应中提取文本内容
        
        自动处理：
        - OpenAI 接口：response.content 是字符串
        - Anthropic 接口：response.content 是列表（包含 text 和 thinking 块）
        
        Args:
            response: LLM 响应对象
            
        Returns:
            提取的文本内容
        """
        if not response:
            return ""
        
        if hasattr(response, 'content'):
            content = response.content
            
            # Anthropic 接口：content 是列表
            if isinstance(content, list):
                text_parts = []
                for block in content:
                    # 字典格式
                    if isinstance(block, dict):
                        if block.get('type') == 'text' and 'text' in block:
                            text_parts.append(block['text'])
                    # 对象格式
                    elif hasattr(block, 'type') and block.type == 'text':
                        text_parts.append(block.text)
                return '\n'.join(text_parts)
            
            # OpenAI 接口：content 是字符串
            elif isinstance(content, str):
                return content
        
        return ""
    
    @staticmethod
    def parse_json(response_text: Union[str, List], strict: bool = False) -> Dict[str, Any]:
        """
        解析 LLM 返回的 JSON 响应
        
        自动处理：
        - Anthropic 接口的 content blocks（列表格式）
        - JSON 代码块（```json ... ```）
        - 注释和尾随逗号
        - 缺少逗号的修复
        
        Args:
            response_text: LLM 响应文本（字符串或列表）
            strict: 是否严格模式（不尝试修复）
            
        Returns:
            解析后的字典
        """
        try:
            # 步骤 1：提取文本（处理 Anthropic 列表格式）
            if isinstance(response_text, list):
                text_blocks = []
                for block in response_text:
                    if hasattr(block, 'type') and block.type == 'text':
                        text_blocks.append(block.text)
                    elif isinstance(block, dict) and block.get('type') == 'text':
                        text_blocks.append(block.get('text', ''))
                response_text = '\n'.join(text_blocks)
                logger.debug(f"从 content blocks 提取文本: {len(text_blocks)} 个块")
            
            # 确保是字符串
            if not isinstance(response_text, str):
                response_text = str(response_text)
            
            # 步骤 2：提取 JSON（处理代码块）
            json_text = ResponseHandler._extract_json_block(response_text)
            
            # 步骤 3：清理 JSON
            json_text = ResponseHandler._clean_json(json_text)
            
            # 步骤 4：解析 JSON
            result = json.loads(json_text)
            return result
            
        except json.JSONDecodeError as e:
            logger.error(f"解析 JSON 失败: {e}")
            logger.debug(f"错误位置: line {e.lineno}, column {e.colno}")
            
            if strict:
                raise
            
            # 步骤 5：尝试修复并重新解析
            try:
                json_text = ResponseHandler._fix_json(response_text)
                result = json.loads(json_text)
                logger.info("使用修复策略成功解析 JSON")
                return result
            except Exception as e2:
                logger.error(f"修复策略也失败: {e2}")
                return {
                    "raw_response": response_text[:500],
                    "parse_error": str(e)
                }

    @staticmethod
    def sanitize_analysis_output(text: str) -> str:
        """移除任务复述、工具计划等不应展示给用户的元话术。"""
        if not text:
            return ""

        cleaned = str(text).strip()

        block_patterns = [
            r"^用户需要我.*?(?=\n\n|\n[A-Z\u4e00-\u9fff].{0,20}[：:]|\Z)",
            r"^用户要求我.*?(?=\n\n|\n[A-Z\u4e00-\u9fff].{0,20}[：:]|\Z)",
            r"^用户要求我基于.*?(?=\n\n|\n[A-Z\u4e00-\u9fff].{0,20}[：:]|\Z)",
            r"^用户要求我对.*?(?=\n\n|\n[A-Z\u4e00-\u9fff].{0,20}[：:]|\Z)",
            r"^按照系统提示.*?(?=\n\n|\n[A-Z\u4e00-\u9fff].{0,20}[：:]|\Z)",
            r"^根据系统提示.*?(?=\n\n|\n[A-Z\u4e00-\u9fff].{0,20}[：:]|\Z)",
            r"^根据我的角色定位.*?(?=\n\n|\n[A-Z\u4e00-\u9fff].{0,20}[：:]|\Z)",
            r"^股票代码是.*?我需要调用工具.*?(?=\n\n|\Z)",
            r"^##?\s*工具使用.*?(?=\n##|\n[A-Z\u4e00-\u9fff].{0,20}[：:]|\Z)",
            r"^让我分析数据.*?(?=\n\n|\Z)",
            r"^让我先调用工具获取.*?(?=\n\n|\Z)",
            r"^Let me analyze what's been said so far:?.*?(?=\n\n|\Z)",
            r"^The user wants me to act as .*?(?=\n\n|\Z)",
            r"^.*?工具调用完成，获得以下数据：.*?(?=\n\n|\Z)",
        ]
        for pattern in block_patterns:
            cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE | re.MULTILINE | re.DOTALL)

        line_patterns = [
            r"^\s*首先调用\s+get_stock_news_unified.*$",
            r"^\s*调用:\s*get_stock_news_unified.*$",
            r"^\s*\d+\.\s*首先调用.*工具.*$",
            r"^\s*\d+\.\s*基于真实数据进行分析\s*$",
            r"^\s*\d+\.\s*撰写详细的中文分析报告\s*$",
            r"^\s*\d+\.\s*严格按照用户指定的格式输出\s*$",
            r"^\s*\d+\.\s*不能使用emoji符号\s*$",
            r"^\s*\d+\.\s*报告长度不少于\d+字\s*$",
            r"^\s*\d+\.\s*然后基于真实数据进行分析\s*$",
            r"^\s*\d+\.\s*用中文撰写分析报告\s*$",
            r"^\s*\d+\.\s*只输出面向用户的最终分析[，,].*$",
            r"^\s*根据系统提示[，,:：]?\s*我必须[：:]?\s*$",
            r"^\s*股票代码是\s*\d+[，,].*调用工具.*$",
            r"^\s*请基于上述真实新闻数据撰写详细的中文分析报告。?\s*$",
            r"^\s*你可以使用以下工具[:：].*$",
            r"^\s*可用工具[:：].*$",
            r"^\s*工具结果\s*\d+[:：].*$",
            r"^\s*get_[a-zA-Z0-9_]+\s*-\s*.*$",
            r"^\s*-\s*get_[a-zA-Z0-9_]+.*$",
            r"^\s*首先调用\s+[a-zA-Z0-9_]+.*$",
            r"^\s*Previous trading day.*$",
            r"^\s*Price dropped.*$",
            r"^\s*In the China A-shares market.*$",
        ]
        for pattern in line_patterns:
            cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE | re.MULTILINE)

        # 删除明显的英文模板废话段落和工具泄漏段落
        filtered_lines = []
        for raw_line in cleaned.splitlines():
            line = raw_line.strip()
            if not line:
                filtered_lines.append(raw_line)
                continue

            lower_line = line.lower()
            if any(token in lower_line for token in [
                "get_stock_market_data_unified",
                "get_stock_news_unified",
                "get_social_sentiment",
                "get_company_info",
                "tool call",
                "tool_calls",
                "after-hours market",
                "previous trading day",
                "in the china a-shares market",
            ]):
                continue

            alpha_count = sum(ch.isascii() and ch.isalpha() for ch in line)
            chinese_count = sum('\u4e00' <= ch <= '\u9fff' for ch in line)
            if alpha_count >= 18 and chinese_count == 0:
                continue

            filtered_lines.append(raw_line)

        cleaned = "\n".join(filtered_lines)

        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        return cleaned
    
    @staticmethod
    def _extract_json_block(text: str) -> str:
        """提取 JSON 代码块"""
        # 查找 ```json 代码块
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            return text[start:end].strip()
        # 查找普通代码块
        elif "```" in text:
            start = text.find("```") + 3
            end = text.find("```", start)
            return text[start:end].strip()
        # 没有代码块，返回原文
        return text.strip()
    
    @staticmethod
    def _clean_json(json_text: str) -> str:
        """清理 JSON 文本（移除注释、尾随逗号）"""
        # 移除单行注释 // ...
        json_text = re.sub(r'//.*?$', '', json_text, flags=re.MULTILINE)
        
        # 移除多行注释 /* ... */
        json_text = re.sub(r'/\*.*?\*/', '', json_text, flags=re.DOTALL)
        
        # 移除尾随逗号（在数组或对象的最后一个元素后）
        json_text = re.sub(r',(\s*[}\]])', r'\1', json_text)
        
        return json_text
    
    @staticmethod
    def _fix_json(text: str) -> str:
        """尝试修复 JSON（激进策略）"""
        # 找到第一个 { 和最后一个 }
        start_idx = text.find('{')
        end_idx = text.rfind('}')
        
        if start_idx == -1 or end_idx == -1 or end_idx <= start_idx:
            raise ValueError("无法找到有效的 JSON 对象")
        
        json_text = text[start_idx:end_idx + 1]
        
        # 清理
        json_text = ResponseHandler._clean_json(json_text)
        
        # 修复缺少逗号
        json_text = ResponseHandler._fix_missing_commas(json_text)
        
        return json_text
    
    @staticmethod
    def _fix_missing_commas(json_text: str) -> str:
        """
        修复缺少逗号的问题
        
        增强版：处理更多边界情况
        """
        import re
        
        logger.debug("开始修复缺少逗号...")
        
        # 字符串后直接跟字符串
        before = json_text
        json_text = re.sub(r'"\s+"', '", "', json_text)
        if json_text != before:
            logger.debug("修复: 字符串后直接跟字符串")
        
        # 数字后直接跟字符串
        before = json_text
        json_text = re.sub(r'(\d)\s+"', r'\1, "', json_text)
        if json_text != before:
            logger.debug("修复: 数字后直接跟字符串")
        
        # ] 后直接跟 "
        before = json_text
        json_text = re.sub(r'\]\s+"', '], "', json_text)
        if json_text != before:
            logger.debug("修复: ] 后直接跟字符串")
        
        # } 后直接跟 {
        before = json_text
        json_text = re.sub(r'\}\s+\{', '}, {', json_text)
        if json_text != before:
            logger.debug("修复: } 后直接跟 {")
        
        # ] 后直接跟 [
        before = json_text
        json_text = re.sub(r'\]\s+\[', '], [', json_text)
        if json_text != before:
            logger.debug("修复: ] 后直接跟 [")
        
        # 🔥 新增：} 后直接跟 "（对象结尾缺少逗号）
        before = json_text
        json_text = re.sub(r'\}\s+"', '}, "', json_text)
        if json_text != before:
            logger.debug("修复: } 后直接跟字符串")
        
        # 🔥 新增：布尔值/null 后直接跟字符串
        before = json_text
        json_text = re.sub(r'(true|false|null)\s+"', r'\1, "', json_text)
        if json_text != before:
            logger.debug("修复: 布尔值/null 后直接跟字符串")
        
        # 🔥 新增：字符串后直接跟 }（字段结尾缺少逗号）
        # 但要排除最后一个字段的情况
        before = json_text
        json_text = re.sub(r'"\s+\n\s+"', '",\n"', json_text)
        if json_text != before:
            logger.debug("修复: 字符串后换行直接跟字符串")
        
        return json_text


# 便捷函数（向后兼容）
def extract_content(response: Any) -> str:
    """提取响应内容（便捷函数）"""
    return ResponseHandler.extract_text(response)


def parse_response(response_text: Union[str, List], strict: bool = False) -> Dict[str, Any]:
    """解析 JSON 响应（便捷函数）"""
    return ResponseHandler.parse_json(response_text, strict=strict)
