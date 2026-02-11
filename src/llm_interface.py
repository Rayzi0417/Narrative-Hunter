# -*- coding: utf-8 -*-
"""
本地LLM接口模块
===============
基于 Ollama + Qwen3-8B 的本地大模型推理接口

功能:
1. 情绪分析 (sentiment_analysis) - 新闻/事件情绪打分
2. 叙事映射 (narrative_to_stocks) - 叙事→产业链→标的映射
3. 产业链推理 (supply_chain_reasoning) - 事件→受益/受损产业链
4. 叙事分类 (classify_narrative_stage) - 判断叙事生命周期阶段
5. 新闻摘要 (news_digest) - 批量新闻提取关键信息
6. 叙事发现 (discover_narratives_from_text) - 从原始文本中发现叙事

所有接口均返回结构化JSON，支持重试和超时处理。
"""

import sys
import json
import time
import logging
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum

import requests

logger = logging.getLogger(__name__)

# ==================== 配置 ====================

OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_MODEL = "qwen3:8b"
DEFAULT_TIMEOUT = 120  # 秒
MAX_RETRIES = 2

# DeepSeek 云端 API (复杂任务用)
DEEPSEEK_API_KEY = "sk-031654bda8124dc38cbea6d4999fe0cd"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-chat"  # deepseek-chat(V3) 或 deepseek-reasoner(R1)


# ==================== 数据类 ====================

@dataclass
class SentimentResult:
    """情绪分析结果"""
    sentiment: str = "中性"          # 正面/负面/中性
    score: int = 50                   # 0-100，50为中性
    confidence: float = 0.5           # 置信度 0-1
    sectors: List[str] = field(default_factory=list)     # 受益/受损板块
    logic: str = ""                   # 分析逻辑
    keywords: List[str] = field(default_factory=list)    # 关键词
    raw_response: str = ""


@dataclass
class NarrativeMappingResult:
    """叙事→标的映射结果"""
    narrative: str = ""               # 叙事名称
    supply_chain: List[Dict] = field(default_factory=list)  # 产业链分解
    top_picks: List[str] = field(default_factory=list)      # 推荐标的
    logic: str = ""                   # 推理逻辑
    confidence: float = 0.5
    raw_response: str = ""


@dataclass
class SupplyChainResult:
    """产业链推理结果"""
    event: str = ""
    beneficiaries: List[Dict] = field(default_factory=list)   # 受益方
    losers: List[Dict] = field(default_factory=list)          # 受损方
    chain_links: List[str] = field(default_factory=list)      # 产业链环节
    confidence: float = 0.5
    raw_response: str = ""


@dataclass
class NarrativeStageResult:
    """叙事阶段分类结果"""
    narrative: str = ""
    stage: str = ""                   # 萌芽/启动/发酵/高潮/退潮/死亡
    evidence: List[str] = field(default_factory=list)  # 判断依据
    next_stage_trigger: str = ""      # 下一阶段触发条件
    risk_factors: List[str] = field(default_factory=list)
    confidence: float = 0.5
    raw_response: str = ""


# ==================== LLM接口类 ====================

class LLMInterface:
    """
    本地LLM接口
    
    使用 Ollama REST API 与 Qwen3-8B 交互
    所有方法均为同步调用，返回结构化数据
    """
    
    def __init__(self, 
                 model: str = DEFAULT_MODEL,
                 base_url: str = OLLAMA_BASE_URL,
                 timeout: int = DEFAULT_TIMEOUT,
                 enable_thinking: bool = False):
        """
        Args:
            model: Ollama模型名称
            base_url: Ollama API地址
            timeout: 请求超时（秒）
            enable_thinking: 是否启用Qwen3的思考模式（/think）
        """
        self.model = model
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.enable_thinking = enable_thinking
        self._available = None  # 懒检测
    
    # ==================== 基础通信 ====================
    
    def is_available(self) -> bool:
        """检测 Ollama 服务是否可用"""
        if self._available is not None:
            return self._available
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if resp.status_code == 200:
                models = [m['name'] for m in resp.json().get('models', [])]
                self._available = any(self.model.split(':')[0] in m for m in models)
                if self._available:
                    logger.info(f"LLM可用: {self.model}")
                else:
                    logger.warning(f"LLM服务在线但模型 {self.model} 未找到，可用模型: {models}")
                return self._available
        except Exception as e:
            logger.warning(f"LLM服务不可用: {e}")
        self._available = False
        return False
    
    def _call_ollama(self, prompt: str, temperature: float = 0.3, 
                     max_tokens: int = 1024) -> Optional[str]:
        """
        调用 Ollama API
        
        Args:
            prompt: 提示词
            temperature: 温度参数（越低越确定性）
            max_tokens: 最大token数
            
        Returns:
            模型输出文本，失败返回None
        """
        if not self.is_available():
            return None
        
        # Qwen3 思考模式：在 prompt 末尾加上 /no_think 禁用思考以获得更快响应
        # 或加 /think 启用深度推理
        if self.enable_thinking:
            prompt = prompt + "\n/think"
        else:
            prompt = prompt + "\n/no_think"
        
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            }
        }
        
        for attempt in range(MAX_RETRIES + 1):
            try:
                start_time = time.time()
                resp = requests.post(
                    f"{self.base_url}/api/generate",
                    json=payload,
                    timeout=self.timeout
                )
                elapsed = time.time() - start_time
                
                if resp.status_code == 200:
                    result = resp.json()
                    output = result.get('response', '')
                    
                    # 提取性能指标
                    eval_count = result.get('eval_count', 0)
                    eval_duration = result.get('eval_duration', 1) / 1e9
                    tps = eval_count / eval_duration if eval_duration > 0 else 0
                    
                    logger.debug(f"LLM响应: {elapsed:.1f}s, {tps:.0f} tok/s, {eval_count} tokens")
                    
                    # 如果有思考标签，提取实际回复
                    output = self._strip_thinking(output)
                    
                    return output.strip()
                else:
                    logger.warning(f"Ollama返回 {resp.status_code}: {resp.text[:200]}")
                    
            except requests.exceptions.Timeout:
                logger.warning(f"LLM请求超时 (attempt {attempt+1}/{MAX_RETRIES+1})")
            except requests.exceptions.ConnectionError:
                logger.error("无法连接Ollama服务")
                self._available = False
                return None
            except Exception as e:
                logger.error(f"LLM调用异常: {e}")
            
            if attempt < MAX_RETRIES:
                time.sleep(1)
        
        return None
    
    def _strip_thinking(self, text: str) -> str:
        """移除 Qwen3 的思考过程标签"""
        # 移除 <think>...</think> 标签内容
        cleaned = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL)
        return cleaned.strip()
    
    def _parse_json(self, text: str) -> Optional[Dict]:
        """从LLM输出中提取JSON"""
        if not text:
            return None
        
        # 尝试1: 直接解析
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        
        # 尝试2: 提取 ```json ... ``` 代码块
        json_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1).strip())
            except json.JSONDecodeError:
                pass
        
        # 尝试3: 提取第一个 { ... } 或 [ ... ]
        brace_match = re.search(r'(\{.*\})', text, re.DOTALL)
        if brace_match:
            try:
                return json.loads(brace_match.group(1))
            except json.JSONDecodeError:
                pass
        
        bracket_match = re.search(r'(\[.*\])', text, re.DOTALL)
        if bracket_match:
            try:
                return json.loads(bracket_match.group(1))
            except json.JSONDecodeError:
                pass
        
        logger.warning(f"无法解析JSON: {text[:200]}...")
        return None
    
    # ==================== 1. 情绪分析 ====================
    
    def analyze_sentiment(self, news_text: str, context: str = "") -> SentimentResult:
        """
        分析新闻/事件的市场情绪
        
        Args:
            news_text: 新闻文本
            context: 额外上下文（如当前市场状态）
            
        Returns:
            SentimentResult 情绪分析结果
        """
        result = SentimentResult()
        
        context_str = f"\n当前市场背景：{context}" if context else ""
        
        prompt = f"""你是资深A股分析师。请分析以下新闻对A股市场的影响。
{context_str}
新闻内容：{news_text}

请以严格JSON格式输出（不要输出任何其他内容）：
{{"sentiment": "正面/负面/中性", "score": 0到100的整数(50为中性,100为极度利好,0为极度利空), "confidence": 0.0到1.0, "sectors": ["受影响板块1", "受影响板块2"], "logic": "一句话分析逻辑", "keywords": ["关键词1", "关键词2"]}}"""
        
        output = self._call_ollama(prompt, temperature=0.2, max_tokens=512)
        if output:
            result.raw_response = output
            data = self._parse_json(output)
            # 处理返回列表的情况（取第一个元素）
            if isinstance(data, list) and len(data) > 0:
                data = data[0]
            if isinstance(data, dict):
                result.sentiment = data.get('sentiment', '中性')
                result.score = int(data.get('score', 50))
                result.confidence = float(data.get('confidence', 0.5))
                result.sectors = data.get('sectors', [])
                result.logic = data.get('logic', '')
                result.keywords = data.get('keywords', [])
        
        return result
    
    def batch_analyze_sentiment(self, news_list: List[str], 
                                  max_items: int = 10) -> List[SentimentResult]:
        """
        批量分析新闻情绪
        
        Args:
            news_list: 新闻标题列表
            max_items: 最大处理条数（控制延迟）
            
        Returns:
            情绪分析结果列表
        """
        if not self.is_available():
            return [SentimentResult() for _ in news_list[:max_items]]
        
        truncated = news_list[:max_items]
        
        # 批量处理：将多条新闻合并为一次请求
        news_formatted = "\n".join([f"{i+1}. {n}" for i, n in enumerate(truncated)])
        
        prompt = f"""你是资深A股分析师。请逐一分析以下{len(truncated)}条新闻对A股的影响。

新闻列表：
{news_formatted}

请以严格JSON数组格式输出（不要输出任何其他内容）：
[{{"id": 1, "sentiment": "正面/负面/中性", "score": 0-100, "sectors": ["板块"], "logic": "一句话"}}, ...]"""
        
        output = self._call_ollama(prompt, temperature=0.2, max_tokens=2048)
        results = []
        
        if output:
            data = self._parse_json(output)
            if isinstance(data, list):
                for item in data:
                    r = SentimentResult(
                        sentiment=item.get('sentiment', '中性'),
                        score=int(item.get('score', 50)),
                        sectors=item.get('sectors', []),
                        logic=item.get('logic', ''),
                        raw_response=json.dumps(item, ensure_ascii=False)
                    )
                    results.append(r)
        
        # 补齐缺失的结果
        while len(results) < len(truncated):
            results.append(SentimentResult())
        
        return results
    
    # ==================== 2. 叙事→标的映射 ====================
    
    def narrative_to_stocks(self, narrative: str, 
                            market_context: str = "") -> NarrativeMappingResult:
        """
        根据叙事推理相关A股标的
        
        Args:
            narrative: 叙事名称/描述
            market_context: 市场上下文
            
        Returns:
            NarrativeMappingResult 叙事映射结果
        """
        result = NarrativeMappingResult(narrative=narrative)
        
        prompt = f"""你是A股行业研究员，擅长产业链分析。

当前叙事/主题：{narrative}
{f"市场背景：{market_context}" if market_context else ""}

请分析该叙事的完整产业链，并推荐最受益的A股标的。

以严格JSON格式输出（不要输出任何其他内容）：
{{"narrative": "{narrative}", "supply_chain": [{{"layer": "上游", "description": "环节说明", "companies": ["公司A", "公司B"]}}, {{"layer": "中游", "description": "环节说明", "companies": ["公司C"]}}, {{"layer": "下游", "description": "环节说明", "companies": ["公司D"]}}], "top_picks": ["最受益标的1", "最受益标的2", "最受益标的3"], "logic": "推理逻辑", "confidence": 0.0到1.0}}"""
        
        output = self._call_ollama(prompt, temperature=0.3, max_tokens=1024)
        if output:
            result.raw_response = output
            data = self._parse_json(output)
            if isinstance(data, list) and len(data) > 0:
                data = data[0]
            if isinstance(data, dict):
                result.supply_chain = data.get('supply_chain', [])
                result.top_picks = data.get('top_picks', [])
                result.logic = data.get('logic', '')
                result.confidence = float(data.get('confidence', 0.5))
        
        return result
    
    # ==================== 3. 产业链推理 ====================
    
    def supply_chain_reasoning(self, event: str) -> SupplyChainResult:
        """
        事件→产业链影响推理（Chain-of-Thought）
        
        Args:
            event: 事件描述
            
        Returns:
            SupplyChainResult 产业链推理结果
        """
        result = SupplyChainResult(event=event)
        
        prompt = f"""你是A股产业链研究专家。请对以下事件进行深度产业链影响分析。

事件：{event}

请用Chain-of-Thought（思维链）方式推理：
1. 这个事件直接影响哪个产业？
2. 上下游产业链有哪些环节会受影响？
3. 哪些A股上市公司会受益？哪些会受损？

以严格JSON格式输出：
{{"event": "事件描述", "chain_links": ["产业链环节1→环节2→环节3"], "beneficiaries": [{{"company": "公司名", "code": "股票代码(如知道)", "reason": "受益原因", "impact_level": "高/中/低"}}], "losers": [{{"company": "公司名", "reason": "受损原因", "impact_level": "高/中/低"}}], "confidence": 0.0到1.0}}"""
        
        output = self._call_ollama(prompt, temperature=0.3, max_tokens=1500)
        if output:
            result.raw_response = output
            data = self._parse_json(output)
            if isinstance(data, list) and len(data) > 0:
                data = data[0]
            if isinstance(data, dict):
                result.chain_links = data.get('chain_links', [])
                result.beneficiaries = data.get('beneficiaries', [])
                result.losers = data.get('losers', [])
                result.confidence = float(data.get('confidence', 0.5))
        
        return result
    
    # ==================== 4. 叙事阶段分类 ====================
    
    def classify_narrative_stage(self, narrative: str,
                                  indicators: Dict) -> NarrativeStageResult:
        """
        结合量化指标和语义分析判断叙事所处阶段
        
        Args:
            narrative: 叙事名称
            indicators: 量化指标字典，可包含:
                - limit_up_count: 涨停家数
                - max_continuous: 最高连板数
                - heat_score: 热度评分
                - days_active: 活跃天数
                - news_mentions: 新闻提及次数
                
        Returns:
            NarrativeStageResult 阶段分类结果
        """
        result = NarrativeStageResult(narrative=narrative)
        
        indicator_str = "\n".join([f"  - {k}: {v}" for k, v in indicators.items()])
        
        prompt = f"""你是A股叙事分析专家。请根据叙事名称和量化指标，判断该叙事当前所处的生命周期阶段。

叙事：{narrative}

量化指标：
{indicator_str}

阶段定义（六阶段模型）：
- 萌芽期：刚出现，少数人关注，涨停<3只
- 启动期：开始扩散，连板出现，涨停3-5只
- 发酵期：广泛传播，龙头连板，涨停5-10只
- 高潮期：全面爆发，龙头高位，涨停>10只
- 退潮期：情绪衰退，炸板增多，资金撤离
- 死亡期：叙事已熄灭，无人关注

以严格JSON格式输出：
{{"narrative": "{narrative}", "stage": "阶段名称", "evidence": ["依据1", "依据2"], "next_stage_trigger": "触发下一阶段的条件", "risk_factors": ["风险因素1"], "confidence": 0.0到1.0}}"""
        
        output = self._call_ollama(prompt, temperature=0.2, max_tokens=800)
        if output:
            result.raw_response = output
            data = self._parse_json(output)
            if isinstance(data, list) and len(data) > 0:
                data = data[0]
            if isinstance(data, dict):
                result.stage = data.get('stage', '')
                result.evidence = data.get('evidence', [])
                result.next_stage_trigger = data.get('next_stage_trigger', '')
                result.risk_factors = data.get('risk_factors', [])
                result.confidence = float(data.get('confidence', 0.5))
        
        return result
    
    # ==================== 5. 新闻摘要 ====================
    
    def news_digest(self, news_titles: List[str]) -> Dict:
        """
        从新闻标题列表中提取关键叙事和投资方向
        
        Args:
            news_titles: 新闻标题列表
            
        Returns:
            Dict: {narratives: [...], market_tone: str, key_events: [...]}
        """
        if not news_titles:
            return {"narratives": [], "market_tone": "中性", "key_events": []}
        
        titles_str = "\n".join([f"{i+1}. {t}" for i, t in enumerate(news_titles[:20])])
        
        prompt = f"""你是A股策略分析师。请从以下今日财经新闻中提取关键投资信息。

今日新闻：
{titles_str}

请以严格JSON格式输出：
{{"narratives": [{{"name": "叙事主题名称", "related_news": [序号], "sentiment": "正面/负面/中性", "importance": "高/中/低"}}], "market_tone": "今日市场整体基调(一句话)", "key_events": [{{"event": "事件描述", "impact": "对A股的影响", "sectors": ["受影响板块"]}}]}}"""
        
        output = self._call_ollama(prompt, temperature=0.2, max_tokens=1500)
        if output:
            data = self._parse_json(output)
            if data:
                return data
        
        return {"narratives": [], "market_tone": "分析失败", "key_events": []}
    
    # ==================== 6. 叙事发现（从原始文本）====================
    
    def discover_narratives_from_text(self, text: str, 
                                       existing_narratives: List[str] = None) -> List[Dict]:
        """
        从原始文本中发现新叙事
        
        Args:
            text: 需要分析的文本（新闻、公告等）
            existing_narratives: 已知叙事列表（用于去重）
            
        Returns:
            新发现的叙事列表
        """
        existing_str = ""
        if existing_narratives:
            existing_str = f"\n已知叙事（避免重复）：{', '.join(existing_narratives)}"
        
        prompt = f"""你是A股叙事分析专家。请从以下文本中发现可能形成市场叙事的主题。
{existing_str}

文本内容：
{text[:2000]}

叙事应具备以下特征：
1. 有明确的投资逻辑
2. 能影响特定板块/公司
3. 有传播和发酵的潜力

以严格JSON格式输出：
[{{"name": "叙事名称", "description": "一句话描述", "related_sectors": ["板块1", "板块2"], "catalyst": "催化剂/触发事件", "potential": "高/中/低"}}]"""
        
        output = self._call_ollama(prompt, temperature=0.3, max_tokens=1024)
        if output:
            data = self._parse_json(output)
            if isinstance(data, list):
                return data
        
        return []
    
    # ==================== 7. NEI情感打分（集成到NIS计算）====================
    
    def calculate_nei_score(self, narrative: str, 
                             texts: List[str]) -> Tuple[float, Dict]:
        """
        计算叙事情感强度 NEI (Narrative Emotion Intensity)
        
        通过分析相关文本的情感倾向，计算 NEI 指标
        范围: [-1, 1]，正面为正，负面为负
        
        Args:
            narrative: 叙事名称
            texts: 相关文本列表（新闻标题、股吧帖子等）
            
        Returns:
            (nei_score, details)
        """
        if not texts:
            return 0.0, {"error": "无文本输入"}
        
        texts_str = "\n".join([f"- {t}" for t in texts[:15]])
        
        prompt = f"""你是A股情感分析专家。请分析以下关于"{narrative}"的文本整体情感倾向。

相关文本：
{texts_str}

请评估：
1. 整体情感倾向（-1极度悲观 到 +1极度乐观）
2. 看多与看空的比例
3. 情感关键词

以严格JSON格式输出：
{{"nei_score": -1.0到1.0的浮点数, "bull_ratio": 0.0到1.0, "bear_ratio": 0.0到1.0, "key_sentiments": ["情感关键词1", "情感关键词2"], "summary": "一句话情感总结"}}"""
        
        output = self._call_ollama(prompt, temperature=0.2, max_tokens=512)
        
        nei = 0.0
        details = {}
        
        if output:
            data = self._parse_json(output)
            if isinstance(data, list) and len(data) > 0:
                data = data[0]
            if isinstance(data, dict):
                nei = float(data.get('nei_score', 0.0))
                nei = max(-1.0, min(1.0, nei))  # 裁剪到 [-1, 1]
                details = {
                    'bull_ratio': data.get('bull_ratio', 0.5),
                    'bear_ratio': data.get('bear_ratio', 0.5),
                    'key_sentiments': data.get('key_sentiments', []),
                    'summary': data.get('summary', ''),
                    'source': 'LLM-Qwen3',
                    'text_count': len(texts)
                }
        
        return nei, details
    
    # ==================== 8. 全球事件→A股映射 ====================
    
    def global_event_to_ashare(self, event: str) -> Dict:
        """
        全球事件/海外市场异动→A股映射
        
        Args:
            event: 全球事件描述（如"美股英伟达暴涨15%"）
            
        Returns:
            映射结果
        """
        prompt = f"""你是全球宏观策略分析师，专注于海外事件对A股的映射。

全球事件：{event}

请分析该事件如何传导至A股市场：
1. 直接映射：哪些A股板块/标的直接受影响
2. 间接传导：通过产业链/情绪面的间接影响
3. A/H股映射：如有港股对标，指出A股对应标的

以严格JSON格式输出：
{{"event": "事件概述", "direct_impact": [{{"sector": "板块", "direction": "利好/利空", "stocks": ["标的"], "reason": "原因"}}], "indirect_impact": [{{"sector": "板块", "direction": "利好/利空", "transmission": "传导路径"}}], "ah_mapping": [{{"hk_stock": "港股标的", "a_stock": "A股标的", "premium": "溢价情况"}}], "confidence": 0.0到1.0}}"""
        
        output = self._call_ollama(prompt, temperature=0.3, max_tokens=1200)
        if output:
            data = self._parse_json(output)
            if data:
                return data
        
        return {"event": event, "direct_impact": [], "indirect_impact": [], 
                "ah_mapping": [], "confidence": 0.0}


# ==================== 全局实例 ====================

_llm_instance = None

def get_llm(model: str = DEFAULT_MODEL, **kwargs) -> LLMInterface:
    """获取LLM全局实例（单例模式）"""
    global _llm_instance
    if _llm_instance is None:
        _llm_instance = LLMInterface(model=model, **kwargs)
    return _llm_instance


# ==================== 测试 ====================

def test_all():
    """测试所有LLM接口"""
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    
    llm = get_llm()
    
    print("=" * 60)
    print("LLM接口模块 - 全功能测试")
    print("=" * 60)
    
    # 检查可用性
    if not llm.is_available():
        print("❌ LLM服务不可用，请确保Ollama正在运行")
        return
    print("✅ LLM服务可用\n")
    
    # 1. 情绪分析
    print("─" * 50)
    print("📊 测试1: 情绪分析")
    print("─" * 50)
    start = time.time()
    result = llm.analyze_sentiment(
        "国务院发布低空经济发展纲要，2026年产业规模目标突破5000亿",
        context="当前市场处于震荡期"
    )
    print(f"  情绪: {result.sentiment} ({result.score}分)")
    print(f"  受益板块: {result.sectors}")
    print(f"  逻辑: {result.logic}")
    print(f"  耗时: {time.time()-start:.1f}s\n")
    
    # 2. 叙事→标的映射
    print("─" * 50)
    print("🗺️ 测试2: 叙事→标的映射")
    print("─" * 50)
    start = time.time()
    mapping = llm.narrative_to_stocks("AI算力", market_context="DeepSeek R2发布在即")
    print(f"  叙事: {mapping.narrative}")
    print(f"  产业链:")
    for chain in mapping.supply_chain:
        print(f"    {chain.get('layer', '?')}: {chain.get('description', '')} → {chain.get('companies', [])}")
    print(f"  推荐标的: {mapping.top_picks}")
    print(f"  耗时: {time.time()-start:.1f}s\n")
    
    # 3. 产业链推理
    print("─" * 50)
    print("🔗 测试3: 产业链推理")
    print("─" * 50)
    start = time.time()
    chain = llm.supply_chain_reasoning("特斯拉Optimus人形机器人量产计划提前至2026年Q2")
    print(f"  事件: {chain.event}")
    print(f"  产业链: {chain.chain_links}")
    print(f"  受益方:")
    for b in chain.beneficiaries[:3]:
        print(f"    ✅ {b.get('company', '?')}: {b.get('reason', '')}")
    print(f"  耗时: {time.time()-start:.1f}s\n")
    
    # 4. 叙事阶段分类
    print("─" * 50)
    print("🎯 测试4: 叙事阶段分类")
    print("─" * 50)
    start = time.time()
    stage = llm.classify_narrative_stage("商业航天", {
        "涨停家数": 8,
        "最高连板": 4,
        "热度评分": 75,
        "活跃天数": 5,
        "龙头股": "中国卫星"
    })
    print(f"  叙事: {stage.narrative}")
    print(f"  阶段: {stage.stage}")
    print(f"  依据: {stage.evidence}")
    print(f"  下一阶段触发: {stage.next_stage_trigger}")
    print(f"  风险: {stage.risk_factors}")
    print(f"  耗时: {time.time()-start:.1f}s\n")
    
    # 5. NEI情感打分
    print("─" * 50)
    print("😀 测试5: NEI情感打分")
    print("─" * 50)
    start = time.time()
    nei, details = llm.calculate_nei_score("AI算力", [
        "算力需求爆发，国产GPU迎来历史机遇",
        "多家上市公司宣布加大AI投入",
        "警惕AI概念股炒作过热风险",
        "英伟达Q4营收超预期，算力产业链全线受益"
    ])
    print(f"  NEI: {nei:.2f}")
    print(f"  多空比: 多{details.get('bull_ratio',0):.0%} vs 空{details.get('bear_ratio',0):.0%}")
    print(f"  情感关键词: {details.get('key_sentiments', [])}")
    print(f"  耗时: {time.time()-start:.1f}s\n")
    
    # 6. 全球事件映射
    print("─" * 50)
    print("🌍 测试6: 全球事件→A股映射")
    print("─" * 50)
    start = time.time()
    global_result = llm.global_event_to_ashare("美股英伟达(NVDA)财报后暴涨12%，市值突破4万亿美元")
    print(f"  事件: {global_result.get('event', '')}")
    print(f"  直接影响:")
    for impact in global_result.get('direct_impact', [])[:3]:
        print(f"    {impact.get('direction', '?')} {impact.get('sector', '')}: {impact.get('stocks', [])}")
    print(f"  A/H映射:")
    for ah in global_result.get('ah_mapping', [])[:3]:
        print(f"    {ah.get('hk_stock', '?')} → {ah.get('a_stock', '?')}")
    print(f"  耗时: {time.time()-start:.1f}s\n")
    
    print("=" * 60)
    print("✅ 所有测试完成！")
    print("=" * 60)


# ==================== DeepSeek 云端 LLM ====================

class DeepSeekLLM:
    """
    DeepSeek 云端大模型
    
    用于复杂任务: 政策深度解读、反讽识别、产业链推理、假叙事检测。
    使用 OpenAI 兼容接口。
    
    成本: ~¥0.5/万token (非常便宜)
    """
    
    def __init__(self, api_key: str = DEEPSEEK_API_KEY, 
                 model: str = DEEPSEEK_MODEL,
                 base_url: str = DEEPSEEK_BASE_URL):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip('/')
        self._available = None
    
    def is_available(self) -> bool:
        """检查 API 是否可用"""
        if self._available is not None:
            return self._available
        self._available = bool(self.api_key)
        return self._available
    
    def call(self, prompt: str, system: str = "", 
             temperature: float = 0.3, max_tokens: int = 2048) -> Optional[str]:
        """
        调用 DeepSeek API
        
        Args:
            prompt: 用户提示词
            system: 系统提示词
            temperature: 温度
            max_tokens: 最大输出token
        """
        if not self.is_available():
            return None
        
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        
        try:
            resp = requests.post(
                f"{self.base_url}/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                timeout=60
            )
            
            if resp.status_code == 200:
                data = resp.json()
                content = data['choices'][0]['message']['content']
                
                # 记录用量
                usage = data.get('usage', {})
                tokens = usage.get('total_tokens', 0)
                logger.info(f"DeepSeek: {tokens} tokens consumed")
                
                return content
            else:
                logger.warning(f"DeepSeek API error: {resp.status_code} {resp.text[:200]}")
                return None
                
        except Exception as e:
            logger.error(f"DeepSeek API call failed: {e}")
            return None
    
    def analyze_sentiment_deep(self, text: str, context: str = "") -> Dict:
        """深度情感分析（能识别反讽/黑话/隐喻）"""
        system = (
            "你是A股金融文本情感分析专家。注意识别:\n"
            "1. 反讽/讽刺 (如'利好出尽'实际是看空)\n"
            "2. A股黑话 (如'核按钮'=暴跌, '钝刀子割肉'=阴跌)\n"
            "3. 情绪操纵 (故意夸大/制造恐慌)\n"
            "4. 政策暗语 (如'合理充裕'=宽松)\n"
            "返回JSON: {\"sentiment\": \"正面/负面/中性\", \"score\": 0-100, "
            "\"irony_detected\": true/false, \"hidden_meaning\": \"...\", "
            "\"confidence\": 0.0-1.0, \"reasoning\": \"...\"}"
        )
        prompt = f"分析以下文本的情感:\n\n{text}"
        if context:
            prompt += f"\n\n背景: {context}"
        
        result = self.call(prompt, system=system)
        if result:
            try:
                # 提取JSON
                json_match = re.search(r'\{[^{}]*\}', result, re.DOTALL)
                if json_match:
                    return json.loads(json_match.group())
            except:
                pass
        return {"sentiment": "中性", "score": 50, "confidence": 0.3}
    
    def analyze_policy_deep(self, policy_text: str) -> Dict:
        """深度政策解读"""
        system = (
            "你是中国宏观经济与A股政策分析专家。\n"
            "分析政策文本，返回JSON:\n"
            "{\n"
            "  \"policy_type\": \"货币/财政/产业/监管\",\n"
            "  \"strength\": 0.0-1.0,\n"
            "  \"beneficiary_sectors\": [\"板块1\", \"板块2\"],\n"
            "  \"negative_sectors\": [\"板块\"],\n"
            "  \"key_expression\": \"关键表述\",\n"
            "  \"market_impact\": \"强烈/中等/轻微\",\n"
            "  \"duration\": \"短期/中期/长期\",\n"
            "  \"confidence\": 0.0-1.0,\n"
            "  \"reasoning\": \"分析逻辑\"\n"
            "}"
        )
        
        result = self.call(policy_text, system=system)
        if result:
            try:
                json_match = re.search(r'\{[^{}]*\}', result, re.DOTALL)
                if json_match:
                    return json.loads(json_match.group())
            except:
                pass
        return {}
    
    def map_narrative_to_stocks(self, narrative: str, context: str = "") -> Dict:
        """叙事→股票精准映射"""
        system = (
            "你是A股产业链分析专家。\n"
            "给定一个叙事/题材，推理出完整的产业链，并找到A股上市公司。\n"
            "返回JSON:\n"
            "{\n"
            "  \"narrative\": \"叙事名\",\n"
            "  \"supply_chain\": [\n"
            "    {\"segment\": \"产业链环节\", \"companies\": [\n"
            "      {\"code\": \"600XXX\", \"name\": \"公司名\", \"relevance\": 0.9}\n"
            "    ]}\n"
            "  ],\n"
            "  \"top_picks\": [{\"code\": \"...\", \"name\": \"...\", \"reason\": \"...\"}],\n"
            "  \"confidence\": 0.0-1.0\n"
            "}"
        )
        prompt = f"叙事/题材: {narrative}"
        if context:
            prompt += f"\n背景: {context}"
        
        result = self.call(prompt, system=system, max_tokens=4096)
        if result:
            try:
                json_match = re.search(r'\{.*\}', result, re.DOTALL)
                if json_match:
                    return json.loads(json_match.group())
            except:
                pass
        return {}
    
    def detect_false_narrative(self, text: str, source: str = "", 
                                price_info: str = "") -> Dict:
        """假叙事/谣言检测"""
        system = (
            "你是金融信息验证专家。评估以下信息的真实性。\n"
            "返回JSON:\n"
            "{\n"
            "  \"is_likely_false\": true/false,\n"
            "  \"false_probability\": 0.0-1.0,\n"
            "  \"risk_type\": \"正常/夸大/操纵/谣言/过时\",\n"
            "  \"red_flags\": [\"可疑点1\", \"可疑点2\"],\n"
            "  \"recommendation\": \"正常处理/降低权重/标记审核/忽略\",\n"
            "  \"reasoning\": \"判断依据\"\n"
            "}"
        )
        prompt = f"信息内容: {text}\n信息来源: {source}"
        if price_info:
            prompt += f"\n相关股票走势: {price_info}"
        
        result = self.call(prompt, system=system)
        if result:
            try:
                json_match = re.search(r'\{[^{}]*\}', result, re.DOTALL)
                if json_match:
                    return json.loads(json_match.group())
            except:
                pass
        return {"is_likely_false": False, "false_probability": 0.2}


# ==================== 智能分级 LLM ====================

class SmartLLM:
    """
    智能分级LLM — 自动选择本地/云端模型
    
    策略:
    - 简单任务 (情感正负判断、关键词提取) → 本地 Qwen3-8B (快、免费)
    - 复杂任务 (政策解读、反讽、产业链、假叙事) → 云端 DeepSeek (准、便宜)
    - DeepSeek 不可用时 → 降级到本地
    
    用法:
        smart = SmartLLM()
        # 自动选择模型
        result = smart.analyze_sentiment("利好出尽是利空", deep=True)
        result = smart.map_narrative("AI算力")
    """
    
    def __init__(self):
        self._local = None
        self._cloud = None
    
    @property
    def local(self) -> LLMInterface:
        if self._local is None:
            self._local = LLMInterface()
        return self._local
    
    @property
    def cloud(self) -> DeepSeekLLM:
        if self._cloud is None:
            self._cloud = DeepSeekLLM()
        return self._cloud
    
    @property
    def has_cloud(self) -> bool:
        return self.cloud.is_available()
    
    @property
    def has_local(self) -> bool:
        return self.local.is_available()
    
    def analyze_sentiment(self, text: str, context: str = "", deep: bool = False):
        """
        情感分析
        
        Args:
            deep: True=用云端(识别反讽/黑话), False=用本地(快速)
        """
        if deep and self.has_cloud:
            return self.cloud.analyze_sentiment_deep(text, context)
        elif self.has_local:
            result = self.local.analyze_sentiment(text, context)
            return {
                "sentiment": result.sentiment,
                "score": result.score,
                "confidence": result.confidence,
                "irony_detected": False,
            }
        return {"sentiment": "中性", "score": 50}
    
    def analyze_policy(self, policy_text: str):
        """政策解读（优先用云端）"""
        if self.has_cloud:
            return self.cloud.analyze_policy_deep(policy_text)
        elif self.has_local:
            result = self.local.analyze_sentiment(policy_text, context="政策分析")
            return {"sentiment": result.sentiment, "score": result.score}
        return {}
    
    def map_narrative(self, narrative: str, context: str = ""):
        """叙事→股票映射（优先用云端）"""
        if self.has_cloud:
            return self.cloud.map_narrative_to_stocks(narrative, context)
        elif self.has_local:
            result = self.local.narrative_to_stocks(narrative)
            return {"narrative": narrative, "top_picks": result.top_picks}
        return {}
    
    def detect_false_info(self, text: str, source: str = ""):
        """假叙事检测（必须用云端）"""
        if self.has_cloud:
            return self.cloud.detect_false_narrative(text, source)
        return {"is_likely_false": False, "false_probability": 0.0, 
                "recommendation": "本地模型无法检测,建议人工判断"}
    
    def supply_chain(self, event: str):
        """产业链推理"""
        if self.has_cloud:
            return self.cloud.map_narrative_to_stocks(event)
        elif self.has_local:
            result = self.local.supply_chain_reasoning(event)
            return asdict(result) if result else {}
        return {}


def get_smart_llm() -> SmartLLM:
    """获取智能LLM实例"""
    return SmartLLM()


if __name__ == "__main__":
    test_all()
