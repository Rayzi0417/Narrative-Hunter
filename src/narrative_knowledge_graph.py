# -*- coding: utf-8 -*-
"""
叙事知识图谱
============
管理「叙事 → 概念板块 → 个股」的三层映射关系。

核心能力:
1. 新闻→叙事归类: 给定一条新闻，判断属于哪个概念/叙事
2. 新叙事发现: 识别新闻中不属于任何已知概念的新话题
3. 旧瓶新酒检测: 判断新概念是否是已有叙事的新马甲
4. 叙事→个股映射: 给定叙事/概念，找到相关个股

数据来源:
- 同花顺375个概念板块 (narrative_taxonomy.json)
- DeepSeek LLM 推理
- 历史积累的映射缓存
"""

import sys
import os
import json
import logging
import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, os.path.dirname(SRC_DIR))

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

try:
    import network_config
except:
    pass

from data_cache import get_cache

logger = logging.getLogger(__name__)

TAXONOMY_PATH = os.path.join(SRC_DIR, 'narrative_taxonomy.json')
KNOWLEDGE_CACHE_PATH = os.path.join(SRC_DIR, 'data', 'narrative_kg_cache.json')


class NarrativeKnowledgeGraph:
    """
    叙事知识图谱
    
    三层结构:
    - 一级大类 (22个): AI与算力、新能源、...
    - 概念板块 (375个): 人工智能、CPO概念、固态电池、...
    - 个股 (动态): 通过 LLM 推理 + 历史积累
    """
    
    def __init__(self):
        self.cache = get_cache()
        self._taxonomy = None       # 同花顺概念分类体系
        self._concept_list = None   # 375个概念板块名列表
        self._category_map = None   # 概念→大类的映射
        self._stock_map = {}        # 概念→个股列表的缓存
        self._ds_llm = None         # DeepSeek LLM
        
        self._load_taxonomy()
        self._load_stock_cache()
    
    def _load_taxonomy(self):
        """加载同花顺概念板块分类体系"""
        if os.path.exists(TAXONOMY_PATH):
            with open(TAXONOMY_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self._taxonomy = data.get('categories', {})
            self._concept_list = data.get('raw_concepts', [])
            
            # 构建反向映射: 概念→大类
            self._category_map = {}
            for category, concepts in self._taxonomy.items():
                for concept in concepts:
                    self._category_map[concept] = category
            
            logger.info(f"知识图谱: {len(self._concept_list)}个概念, {len(self._taxonomy)}个大类")
        else:
            self._taxonomy = {}
            self._concept_list = []
            self._category_map = {}
            logger.warning("narrative_taxonomy.json 不存在, 运行 build_narrative_taxonomy.py 生成")
    
    def _load_stock_cache(self):
        """加载个股映射缓存"""
        if os.path.exists(KNOWLEDGE_CACHE_PATH):
            try:
                with open(KNOWLEDGE_CACHE_PATH, 'r', encoding='utf-8') as f:
                    self._stock_map = json.load(f)
            except:
                self._stock_map = {}
    
    def _save_stock_cache(self):
        """保存个股映射缓存"""
        os.makedirs(os.path.dirname(KNOWLEDGE_CACHE_PATH), exist_ok=True)
        with open(KNOWLEDGE_CACHE_PATH, 'w', encoding='utf-8') as f:
            json.dump(self._stock_map, f, ensure_ascii=False, indent=2)
    
    @property
    def ds_llm(self):
        """懒加载 DeepSeek LLM"""
        if self._ds_llm is None:
            try:
                from llm_interface import DeepSeekLLM
                self._ds_llm = DeepSeekLLM()
            except:
                self._ds_llm = None
        return self._ds_llm
    
    # ==================== 1. 新闻→叙事归类 ====================
    
    def classify_news(self, news_text: str) -> Dict:
        """
        给定一条新闻/消息，判断它属于哪个概念/叙事
        
        策略:
        1. 先用关键词快速匹配已知375个概念
        2. 匹配不到则调用 DeepSeek 分析
        3. DeepSeek 也判断不了则标记为「未分类」
        
        Returns:
            {
                'concepts': ['匹配的概念1', '概念2'],
                'categories': ['大类1'],
                'is_new': False,
                'confidence': 0.85,
                'method': 'keyword' / 'llm'
            }
        """
        result = {
            'concepts': [],
            'categories': [],
            'is_new': False,
            'confidence': 0.0,
            'method': 'none',
            'new_keywords': [],
        }
        
        text_lower = news_text.lower()
        
        # Step 1: 关键词匹配375个概念
        matched_concepts = []
        for concept in self._concept_list:
            # 概念名称直接出现在新闻中
            if concept in news_text:
                matched_concepts.append(concept)
        
        if matched_concepts:
            result['concepts'] = matched_concepts
            result['categories'] = list(set(
                self._category_map.get(c, '未分类') for c in matched_concepts
            ))
            result['confidence'] = 0.9
            result['method'] = 'keyword'
            return result
        
        # Step 2: 调用 DeepSeek 分析
        if self.ds_llm and self.ds_llm.is_available():
            try:
                import re
                # 给 LLM 提供概念列表的子集（太长会超token）
                # 先粗筛：选可能相关的大类的概念
                prompt = (
                    f"以下是一条A股相关新闻/消息:\n\n\"{news_text[:300]}\"\n\n"
                    f"请判断这条消息最可能关联A股的哪些概念板块。\n"
                    f"已知概念板块包括(部分): {', '.join(self._concept_list[:100])}\n\n"
                    f"返回JSON: {{\"concepts\": [\"概念1\", \"概念2\"], "
                    f"\"is_new_concept\": true/false, "
                    f"\"new_concept_name\": \"如果是新概念则填名称\", "
                    f"\"similar_to\": \"如果像某个已有概念的新名字则填\", "
                    f"\"confidence\": 0.0-1.0}}"
                )
                
                resp = self.ds_llm.call(prompt, temperature=0.1, max_tokens=512)
                if resp:
                    json_match = re.search(r'\{[^{}]*\}', resp, re.DOTALL)
                    if json_match:
                        llm_result = json.loads(json_match.group())
                        
                        concepts = llm_result.get('concepts', [])
                        result['concepts'] = [c for c in concepts if c in self._concept_list]
                        result['categories'] = list(set(
                            self._category_map.get(c, '未分类') for c in result['concepts']
                        ))
                        result['confidence'] = llm_result.get('confidence', 0.6)
                        result['method'] = 'llm'
                        
                        # 新概念检测
                        if llm_result.get('is_new_concept'):
                            result['is_new'] = True
                            new_name = llm_result.get('new_concept_name', '')
                            similar = llm_result.get('similar_to', '')
                            result['new_keywords'] = [new_name] if new_name else []
                            if similar:
                                result['similar_existing'] = similar
                        
                        return result
            except Exception as e:
                logger.warning(f"LLM分类失败: {e}")
        
        return result
    
    # ==================== 2. 批量新闻归类 ====================
    
    def classify_news_batch(self, news_list: List[str]) -> Dict[str, int]:
        """
        批量归类新闻，统计各概念/叙事的命中次数
        
        三步策略（快速+准确）:
        1. 关键词直接匹配375个概念名（毫秒级，覆盖大部分）
        2. 统计未匹配新闻中的高频词
        3. 只对高频新词调一次 DeepSeek 批量归类（省钱省时）
        
        Returns:
            {'概念名': 命中次数, ...}
        """
        concept_counts = defaultdict(int)
        unmatched_texts = []
        
        # Step 1: 关键词快速匹配（不调LLM）
        for text in news_list:
            matched = False
            for concept in self._concept_list:
                if concept in text:
                    concept_counts[concept] += 1
                    matched = True
            if not matched:
                unmatched_texts.append(text)
        
        matched_count = len(news_list) - len(unmatched_texts)
        
        # Step 2: 未匹配文本的高频词统计
        import re
        word_freq = defaultdict(int)
        stop_words = {'的是', '在于', '我们', '可以', '已经', '进行', '通过', '目前', 
                      '表示', '公司', '市场', '中国', '发展', '经济', '技术', '行业',
                      '企业', '投资', '增长', '报道', '消息', '方面', '相关', '预计'}
        
        for text in unmatched_texts:
            words = re.findall(r'[\u4e00-\u9fff]{2,6}', text)
            for w in words:
                if w not in stop_words and len(w) >= 2:
                    word_freq[w] += 1
        
        # 高频新词 TOP15
        hot_new_words = [(w, c) for w, c in word_freq.items() if c >= 2]
        hot_new_words.sort(key=lambda x: x[1], reverse=True)
        hot_new_words = hot_new_words[:15]
        
        # Step 3: 对高频新词做一次批量 LLM 归类（只调一次，不是逐条调）
        if hot_new_words and self.ds_llm and self.ds_llm.is_available():
            words_str = ', '.join(f"{w}({c}次)" for w, c in hot_new_words)
            try:
                prompt = (
                    f"以下是A股新闻中出现的高频词（括号内为出现次数）:\n{words_str}\n\n"
                    f"请判断每个词最可能属于哪个A股概念板块。\n"
                    f"已知概念板块: {', '.join(self._concept_list[:80])}\n\n"
                    f"返回JSON: {{\"词语\": \"对应概念板块或null\"}}\n只输出JSON。"
                )
                resp = self.ds_llm.call(prompt, temperature=0.1, max_tokens=1024)
                if resp:
                    json_match = re.search(r'\{[^{}]*\}', resp, re.DOTALL)
                    if json_match:
                        mapping = json.loads(json_match.group())
                        for word, concept in mapping.items():
                            if concept and concept != 'null' and concept in self._concept_list:
                                # 找到该词在原文中的出现次数
                                word_count = word_freq.get(word, 0)
                                if word_count > 0:
                                    concept_counts[concept] += word_count
                            elif concept and concept != 'null':
                                # 新概念
                                word_count = word_freq.get(word, 0)
                                if word_count >= 3:
                                    concept_counts[f"🆕{word}"] = word_count
            except Exception as e:
                logger.warning(f"批量LLM归类失败: {e}")
        else:
            # 没有 LLM，直接标记高频新词
            for word, count in hot_new_words:
                if count >= 3:
                    concept_counts[f"🆕{word}"] = count
        
        return dict(concept_counts)
    
    # ==================== 3. 叙事→个股映射 ====================
    
    def _fetch_concept_stocks_akshare(self, concept: str) -> List[Dict]:
        """
        通过 akshare 获取同花顺概念板块的真实成分股
        
        优先使用此方法（真实数据），失败后降级到 LLM 推理。
        """
        try:
            import akshare as ak
            
            # 方法1: stock_board_concept_cons_ths (同花顺概念成分股)
            try:
                df = ak.stock_board_concept_cons_ths(symbol=concept)
                if df is not None and not df.empty:
                    stocks = []
                    for _, row in df.head(30).iterrows():
                        code = str(row.get('代码', '')).strip()
                        name = str(row.get('名称', '')).strip()
                        if code and name:
                            stocks.append({
                                'code': code,
                                'name': name,
                                'relevance': 0.95,
                                'source': 'akshare_ths',
                            })
                    if stocks:
                        logger.info(f"  ✅ akshare成分股[{concept}]: {len(stocks)}只")
                        return stocks
            except Exception as e1:
                logger.debug(f"  stock_board_concept_cons_ths 不可用: {e1}")
            
            # 方法2: stock_board_concept_cons_em (东财概念成分股)
            try:
                df = ak.stock_board_concept_cons_em(symbol=concept)
                if df is not None and not df.empty:
                    stocks = []
                    for _, row in df.head(30).iterrows():
                        code = str(row.get('代码', '')).strip()
                        name = str(row.get('名称', '')).strip()
                        if code and name:
                            stocks.append({
                                'code': code,
                                'name': name,
                                'relevance': 0.9,
                                'source': 'akshare_em',
                            })
                    if stocks:
                        logger.info(f"  ✅ akshare成分股(东财)[{concept}]: {len(stocks)}只")
                        return stocks
            except Exception as e2:
                logger.debug(f"  stock_board_concept_cons_em 不可用: {e2}")
        
        except ImportError:
            pass
        
        return []
    
    def get_stocks_for_concept(self, concept: str, use_llm: bool = True) -> List[Dict]:
        """
        获取概念板块的成分股
        
        三级降级策略:
        1. 先查本地缓存 (毫秒级)
        2. 缓存miss → 调 akshare 获取真实成分股 (秒级，准确率高)
        3. akshare 也失败 → 调 DeepSeek LLM 推理 (秒级，准确率一般)
        4. 结果保存到缓存（下次直接用）
        
        Returns:
            [{'code': '688256', 'name': '寒武纪', 'relevance': 0.9}, ...]
        """
        # === 第1级: 查本地缓存 ===
        if concept in self._stock_map:
            cached = self._stock_map[concept]
            # 检查缓存时效（7天 for akshare数据，30天 for LLM数据）
            if cached.get('updated'):
                try:
                    updated = datetime.fromisoformat(cached['updated'])
                    source = cached.get('data_source', 'llm')
                    max_age = 7 if source == 'akshare' else 30
                    if (datetime.now() - updated).days < max_age:
                        return cached.get('stocks', [])
                except:
                    pass
        
        # === 第2级: akshare 真实数据 ===
        stocks = self._fetch_concept_stocks_akshare(concept)
        if stocks:
            self._stock_map[concept] = {
                'stocks': stocks,
                'updated': datetime.now().isoformat(),
                'data_source': 'akshare',
            }
            self._save_stock_cache()
            return stocks
        
        # === 第3级: DeepSeek LLM 推理 (降级方案) ===
        if not use_llm:
            return []
        
        if self.ds_llm and self.ds_llm.is_available():
            try:
                import re
                prompt = (
                    f"你是A股市场专家。\n"
                    f"请列出A股中属于「{concept}」概念板块的主要股票（最多15只）。\n"
                    f"优先列出最核心、最纯正的标的。\n\n"
                    f"返回JSON数组: [{{\"code\": \"600XXX\", \"name\": \"公司名\", \"relevance\": 0.9}}]"
                )
                
                resp = self.ds_llm.call(prompt, temperature=0.1, max_tokens=2048)
                if resp:
                    json_match = re.search(r'\[.*\]', resp, re.DOTALL)
                    if json_match:
                        stocks = json.loads(json_match.group())
                        
                        # 保存到缓存
                        self._stock_map[concept] = {
                            'stocks': stocks,
                            'updated': datetime.now().isoformat(),
                            'data_source': 'llm',
                        }
                        self._save_stock_cache()
                        
                        logger.info(f"知识图谱(LLM): [{concept}] 映射 {len(stocks)} 只股票")
                        return stocks
            except Exception as e:
                logger.warning(f"股票映射推理失败: {e}")
        
        return []
    
    def batch_prefill_stocks(self, concepts: List[str] = None, max_count: int = 20):
        """
        批量预填充概念→成分股的映射 (优先使用akshare)
        
        适合在启动时或定时任务中调用。
        """
        if concepts is None:
            # 取最常用的概念
            concepts = self._concept_list[:max_count]
        
        filled = 0
        for concept in concepts:
            if concept in self._stock_map:
                cached = self._stock_map[concept]
                if cached.get('updated'):
                    try:
                        updated = datetime.fromisoformat(cached['updated'])
                        if (datetime.now() - updated).days < 3:
                            continue  # 缓存新鲜，跳过
                    except:
                        pass
            
            stocks = self._fetch_concept_stocks_akshare(concept)
            if stocks:
                self._stock_map[concept] = {
                    'stocks': stocks,
                    'updated': datetime.now().isoformat(),
                    'data_source': 'akshare',
                }
                filled += 1
                time.sleep(0.5)  # 避免请求过快
        
        if filled > 0:
            self._save_stock_cache()
            logger.info(f"批量预填充: {filled}/{len(concepts)} 个概念的成分股已更新")
        
        return filled
    
    def get_stocks_for_narrative(self, narrative_keywords: List[str]) -> List[Dict]:
        """
        根据叙事关键词找到相关概念板块，再获取成分股
        
        Args:
            narrative_keywords: ['低空', 'eVTOL', '无人机']
            
        Returns:
            合并后的股票列表
        """
        related_concepts = []
        
        for keyword in narrative_keywords:
            for concept in self._concept_list:
                if keyword in concept or concept in keyword:
                    related_concepts.append(concept)
        
        all_stocks = {}
        for concept in related_concepts[:5]:  # 最多5个概念
            stocks = self.get_stocks_for_concept(concept)
            for s in stocks:
                code = s.get('code', '')
                if code and code not in all_stocks:
                    s['from_concept'] = concept
                    all_stocks[code] = s
        
        return list(all_stocks.values())
    
    # ==================== 4. 查询接口 ====================
    
    def get_category(self, concept: str) -> str:
        """获取概念所属大类"""
        return self._category_map.get(concept, '未分类')
    
    def get_all_concepts_in_category(self, category: str) -> List[str]:
        """获取大类下所有概念"""
        return self._taxonomy.get(category, [])
    
    def search_concepts(self, keyword: str) -> List[str]:
        """搜索包含关键词的概念"""
        return [c for c in self._concept_list if keyword in c]
    
    def get_stats(self) -> Dict:
        """获取知识图谱统计"""
        cached_concepts = len(self._stock_map)
        cached_stocks = sum(
            len(v.get('stocks', [])) for v in self._stock_map.values()
        )
        return {
            'total_concepts': len(self._concept_list),
            'total_categories': len(self._taxonomy),
            'cached_stock_maps': cached_concepts,
            'cached_stocks': cached_stocks,
        }


# ==================== CLI 测试 ====================

def main():
    print("=" * 60)
    print("📚 叙事知识图谱测试")
    print("=" * 60)
    
    kg = NarrativeKnowledgeGraph()
    stats = kg.get_stats()
    print(f"\n知识图谱: {stats['total_concepts']}个概念, {stats['total_categories']}个大类")
    print(f"已缓存: {stats['cached_stock_maps']}个概念的成分股, 共{stats['cached_stocks']}只")
    
    # 测试1: 新闻归类
    print("\n[1] 新闻→叙事归类:")
    test_news = [
        "英伟达发布新一代GB300芯片，算力提升10倍",
        "低空经济政策密集出台，eVTOL商业化加速",
        "金价突破3000美元，央行持续增持黄金储备",
        "某公司宣布量子计算取得重大突破",
        "DeepSeek发布新模型R2，推理能力超越GPT-5",
    ]
    
    for news in test_news:
        result = kg.classify_news(news)
        concepts = ', '.join(result['concepts'][:3]) if result['concepts'] else '无匹配'
        categories = ', '.join(result['categories'][:2]) if result['categories'] else '-'
        method = result['method']
        new_tag = " 🆕新概念" if result.get('is_new') else ""
        print(f"  [{method}] \"{news[:30]}...\"")
        print(f"    → 概念: {concepts} | 大类: {categories}{new_tag}")
    
    # 测试2: 概念搜索
    print("\n[2] 概念搜索:")
    for keyword in ['AI', '机器人', '光伏', '量子']:
        matches = kg.search_concepts(keyword)
        print(f"  搜索'{keyword}': {matches[:5]}")
    
    # 测试3: 概念→个股
    print("\n[3] 概念→个股映射 (DeepSeek):")
    test_concepts = ['共封装光学(CPO)', '低空经济']
    for concept in test_concepts:
        stocks = kg.get_stocks_for_concept(concept)
        if stocks:
            names = [f"{s['name']}({s['code']})" for s in stocks[:5]]
            print(f"  [{concept}]: {', '.join(names)}")
        else:
            print(f"  [{concept}]: 无数据")


if __name__ == "__main__":
    main()
