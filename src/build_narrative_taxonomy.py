# -*- coding: utf-8 -*-
"""
叙事分类体系构建器
==================
从同花顺概念板块学习完整的叙事分类体系，
用 DeepSeek 进行层级聚类和归类。

运行: python src/build_narrative_taxonomy.py
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if sys.stdout.encoding != 'utf-8':
    try: sys.stdout.reconfigure(encoding='utf-8')
    except: pass
try:
    import network_config
except:
    pass

import akshare as ak
from llm_interface import DeepSeekLLM

OUTPUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'narrative_taxonomy.json')

def build_taxonomy():
    print("=" * 60)
    print("📚 叙事分类体系构建")
    print("=" * 60)
    
    # 1. 获取同花顺全部概念板块
    print("\n[1] 获取同花顺概念板块列表...")
    try:
        df = ak.stock_board_concept_name_ths()
        concepts = df['name'].tolist()
        print(f"  ✅ 获取 {len(concepts)} 个概念板块")
    except Exception as e:
        print(f"  ❌ {e}")
        return
    
    # 2. 用 DeepSeek 分批进行层级分类
    print("\n[2] 用 DeepSeek 进行层级分类...")
    ds = DeepSeekLLM()
    
    # 分批（每批50个）
    batch_size = 60
    all_categories = {}
    
    for i in range(0, len(concepts), batch_size):
        batch = concepts[i:i+batch_size]
        batch_str = '、'.join(batch)
        batch_num = i // batch_size + 1
        total_batches = (len(concepts) + batch_size - 1) // batch_size
        
        print(f"\n  批次 {batch_num}/{total_batches} ({len(batch)} 个概念)...")
        
        prompt = f"""你是A股市场概念板块分类专家。

请将以下 {len(batch)} 个同花顺概念板块，按照投资叙事逻辑分类到大类和子类中。

概念列表：
{batch_str}

要求：
1. 大类不超过15个（如：AI与算力、机器人与自动化、新能源、航天军工、消费医药、金融地产、周期资源、数字经济、前沿科技等）
2. 每个概念归到最匹配的大类下
3. 如果一个概念可以归到多个大类，选最核心的那个
4. 输出 JSON 格式

输出格式（严格JSON）：
{{
  "大类名1": ["概念A", "概念B", "概念C"],
  "大类名2": ["概念D", "概念E"],
  ...
}}

只输出JSON，不要其他内容。"""
        
        result = ds.call(prompt, temperature=0.1, max_tokens=4096)
        
        if result:
            try:
                # 提取 JSON
                import re
                json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', result, re.DOTALL)
                if json_match:
                    batch_categories = json.loads(json_match.group())
                    
                    # 合并到总结果
                    for cat, items in batch_categories.items():
                        if cat not in all_categories:
                            all_categories[cat] = []
                        all_categories[cat].extend(items)
                    
                    cat_count = len(batch_categories)
                    item_count = sum(len(v) for v in batch_categories.values())
                    print(f"    ✅ 分为 {cat_count} 个大类, 覆盖 {item_count} 个概念")
                else:
                    print(f"    ❌ 无法解析JSON")
            except Exception as e:
                print(f"    ❌ JSON解析失败: {e}")
        else:
            print(f"    ❌ DeepSeek 调用失败")
        
        time.sleep(2)  # 避免限流
    
    # 3. 去重和整理
    for cat in all_categories:
        all_categories[cat] = list(set(all_categories[cat]))
    
    # 4. 统计和输出
    print("\n" + "=" * 60)
    print("📊 叙事分类体系")
    print("=" * 60)
    
    total = 0
    for cat in sorted(all_categories.keys()):
        items = all_categories[cat]
        total += len(items)
        print(f"\n  📁 {cat} ({len(items)}个):")
        # 显示前10个
        for item in items[:10]:
            print(f"      • {item}")
        if len(items) > 10:
            print(f"      ... 还有 {len(items)-10} 个")
    
    print(f"\n  总计: {len(all_categories)} 个大类, {total} 个概念板块")
    
    # 5. 保存
    taxonomy = {
        'version': '1.0',
        'source': '同花顺概念板块',
        'total_concepts': len(concepts),
        'total_categories': len(all_categories),
        'categories': all_categories,
        'raw_concepts': concepts,
    }
    
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(taxonomy, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 已保存到: {OUTPUT_PATH}")
    
    return taxonomy


if __name__ == "__main__":
    build_taxonomy()
