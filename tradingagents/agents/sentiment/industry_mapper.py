#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
行业关联分析Agent

负责分析AI识别的行业与标准行业的语义关联，输出置信度和关联原因。
"""

import json
from typing import Dict, List, Optional
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI

from tradingagents.utils.logging_init import get_logger
from tradingagents.agents.utils.response_handler import ResponseHandler


logger = get_logger(__name__)


class IndustryMapperAgent:
    """行业关联分析Agent"""
    
    # 系统提示词
    SYSTEM_PROMPT = """你是一位资深的行业分析专家，擅长分析不同行业之间的关联关系。

你的任务：
1. 分析AI识别的行业（如"人工智能"）与标准行业（如"软件服务"）的关联
2. 评估关联的置信度（0-1之间的浮点数）
3. 说明关联的原因

评估维度：
- 产业链关系：上下游、供应链关系
- 应用场景：技术应用领域、业务场景
- 业务重叠：主营业务相似度、市场重叠度
- 市场影响：行业动态的传导效应、联动性

置信度标准：
- 0.9-1.0：强关联（核心应用领域，直接影响）
- 0.7-0.9：中等关联（重要应用领域，间接影响）
- 0.5-0.7：弱关联（边缘应用领域，潜在影响）
- <0.5：不关联（不输出）

⚠️ 关键要求 - JSON 输出格式：
- **必须输出严格的标准 JSON 格式**
- **不要添加任何注释、解释或额外文字**
- **只输出纯 JSON，不要其他内容**
- **所有字符串必须用双引号（"），不能用单引号（'）**
- **所有字段必须正确闭合，不能缺少逗号或括号**
- **数组最后一个元素后不要加逗号**
- **对象最后一个字段后不要加逗号**
- **确保 JSON 可以被 json.loads() 直接解析**

输出格式（JSON）：
{
  "AI行业名称": [
    {
      "industry": "标准行业名称",
      "confidence": 0.95,
      "reasoning": "关联原因说明（50字以内）"
    }
  ]
}

输出要求：
- 只输出置信度 >= 0.5 的关联
- 每个AI行业最多关联5个标准行业
- 按置信度降序排列
- reasoning 要简洁明了，说明核心关联点
- 必须输出有效的JSON格式

⚠️ 常见错误（必须避免）：
- ❌ 缺少逗号：{"a": 1 "b": 2}
- ✅ 正确：{"a": 1, "b": 2}
- ❌ 多余逗号：[1, 2, 3,]
- ✅ 正确：[1, 2, 3]

示例：
输入AI行业：["人工智能", "文化传播"]
输出：
{
  "人工智能": [
    {
      "industry": "软件服务",
      "confidence": 0.95,
      "reasoning": "AI技术主要应用于软件服务领域，包括智能推荐、NLP等"
    },
    {
      "industry": "计算机设备",
      "confidence": 0.75,
      "reasoning": "AI芯片和硬件加速器属于计算机设备行业"
    }
  ],
  "文化传播": [
    {
      "industry": "传媒",
      "confidence": 0.90,
      "reasoning": "文化传播的核心业务就是传媒行业"
    }
  ]
}
"""
    
    def __init__(self, llm: Optional[ChatOpenAI] = None):
        """
        初始化行业关联分析Agent
        
        Args:
            llm: LangChain LLM 实例，如果为 None 则需要在调用时传入
        """
        self.llm = llm
        if self.llm is None:
            logger.warning("未提供 LLM 实例，需要在调用时传入")
    
    async def analyze(
        self,
        ai_industries: List[str],
        standard_industries: List[str],
        llm: Optional[ChatOpenAI] = None
    ) -> Dict[str, List[Dict]]:
        """
        分析AI行业与标准行业的关联
        
        Args:
            ai_industries: AI识别的行业列表
            standard_industries: 标准行业列表
            llm: LangChain LLM 实例
            
        Returns:
            关联映射字典
            {
                "人工智能": [
                    {
                        "industry": "软件服务",
                        "confidence": 0.95,
                        "reasoning": "AI技术主要应用于软件服务领域"
                    }
                ]
            }
        """
        try:
            # 使用传入的 LLM 或实例的 LLM
            llm_to_use = llm or self.llm
            if not llm_to_use:
                raise ValueError("必须提供 LLM 实例")
            
            # 如果没有AI行业，返回空字典
            if not ai_industries:
                logger.warning("AI行业列表为空，返回空映射")
                return {}
            
            # 如果没有标准行业，返回空字典
            if not standard_industries:
                logger.warning("标准行业列表为空，返回空映射")
                return {}
            
            logger.info(f"开始分析行业关联：AI行业 {len(ai_industries)} 个，标准行业 {len(standard_industries)} 个")
            
            # 构建用户提示词
            user_prompt = f"""请分析以下AI识别的行业与标准行业的关联关系：

AI识别的行业：
{json.dumps(ai_industries, ensure_ascii=False, indent=2)}

标准行业列表：
{json.dumps(standard_industries, ensure_ascii=False, indent=2)}

请输出JSON格式的关联分析结果。
"""
            
            # 调用LLM
            messages = [
                SystemMessage(content=self.SYSTEM_PROMPT),
                HumanMessage(content=user_prompt)
            ]
            
            response = await llm_to_use.ainvoke(messages)
            
            # 🔥 统一提取响应文本（兼容 OpenAI 和 Anthropic 格式）
            response_text = self._extract_response_text(response)
            
            logger.debug(f"LLM原始响应: {response_text}")
            
            # 解析JSON响应
            result = ResponseHandler.parse_json(response_text)
            
            # 验证结果
            result = self._validate_result(result, ai_industries, standard_industries)
            
            logger.info(f"行业关联分析完成：{len(result)} 个AI行业有关联")
            
            return result
            
        except Exception as e:
            logger.error(f"行业关联分析失败: {e}", exc_info=True)
            # 返回空字典，不影响报告生成
            return {}
    
    def _extract_response_text(self, response) -> str:
        """
        提取响应文本（兼容 OpenAI 和 Anthropic 格式）
        
        Args:
            response: LLM 响应对象
            
        Returns:
            响应文本
        """
        return ResponseHandler.extract_text(response)
    
    def _validate_result(
        self,
        result: Dict,
        ai_industries: List[str],
        standard_industries: List[str]
    ) -> Dict:
        """
        验证并修复分析结果
        
        Args:
            result: 原始分析结果
            ai_industries: AI行业列表
            standard_industries: 标准行业列表
            
        Returns:
            验证后的结果
        """
        if not isinstance(result, dict):
            logger.warning(f"结果不是字典类型: {type(result)}")
            return {}
        
        validated = {}
        
        for ai_industry in ai_industries:
            if ai_industry not in result:
                continue
            
            mappings = result[ai_industry]
            if not isinstance(mappings, list):
                logger.warning(f"AI行业 {ai_industry} 的映射不是列表: {type(mappings)}")
                continue
            
            valid_mappings = []
            for mapping in mappings:
                if not isinstance(mapping, dict):
                    continue
                
                # 检查必需字段
                if "industry" not in mapping or "confidence" not in mapping:
                    continue
                
                # 检查标准行业是否在列表中
                if mapping["industry"] not in standard_industries:
                    logger.debug(f"标准行业 {mapping['industry']} 不在列表中，跳过")
                    continue
                
                # 检查置信度范围
                confidence = mapping.get("confidence", 0)
                if not isinstance(confidence, (int, float)) or confidence < 0.5 or confidence > 1.0:
                    logger.debug(f"置信度 {confidence} 不在有效范围 [0.5, 1.0]，跳过")
                    continue
                
                valid_mappings.append(mapping)
            
            if valid_mappings:
                # 按置信度降序排列，最多保留5个
                valid_mappings.sort(key=lambda x: x.get("confidence", 0), reverse=True)
                validated[ai_industry] = valid_mappings[:5]
        
        return validated

