"""
A股叙事发现 MVP Demo
使用 BGE-M3 模型进行向量化，BERTopic 进行聚类
"""

import os
import random
from typing import List, Dict
import torch
from sentence_transformers import SentenceTransformer
from bertopic import BERTopic
import numpy as np

# 设置环境变量，强制使用 safetensors 格式（避免 PyTorch 版本限制）
os.environ['TRANSFORMERS_SAFE_WEIGHTS_ONLY'] = '1'  # 只使用 safetensors
os.environ['SAFETENSORS_FAST_GPU'] = '1'

# ==================== 配置区域 ====================
# OpenAI 格式 API 配置（预留接口，后续填写豆包 API）
OPENAI_BASE_URL = ""  # 后续填写豆包 base_url
OPENAI_API_KEY = ""   # 后续填写豆包 api_key

# CUDA 设备配置
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
print(f"使用设备: {DEVICE}")
if DEVICE == "cuda":
    print(f"CUDA 设备: {torch.cuda.get_device_name(0)}")
    print(f"CUDA 内存: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.2f} GB")

# ==================== 模拟数据生成 ====================
def generate_mock_news_titles() -> List[str]:
    """生成 50 条关于商业航天、固态电池、猪肉价格的混合假新闻标题"""
    
    # 填充词库
    space_companies = ["航天科技", "蓝箭航天", "星际荣耀", "零壹空间", "星河动力"]
    battery_companies = ["宁德时代", "比亚迪", "国轩高科", "亿纬锂能", "中创新航"]
    pork_companies = ["牧原股份", "温氏股份", "新希望", "正邦科技", "天邦股份"]
    regions = ["北京", "上海", "广东", "山东", "河南", "四川", "湖南", "湖北"]
    
    numbers = ["10", "20", "30", "50", "100", "200", "500", "1000"]
    percentages = ["10", "20", "30", "40", "50", "60"]
    years = ["2024", "2025", "2026", "2027"]
    weeks_months = ["1", "2", "3", "4", "5", "6"]
    
    titles = []
    
    # 生成商业航天标题（17条）
    space_titles = [
        f"商业航天公司{random.choice(space_companies)}成功发射{random.choice(numbers)}颗卫星",
        f"{random.choice(space_companies)}航天技术突破，成本降低{random.choice(percentages)}%",
        f"民营火箭{random.choice(space_companies)}完成{random.choice(numbers)}次发射任务",
        f"{random.choice(space_companies)}公司获得{random.choice(numbers)}亿元商业航天订单",
        f"商业航天市场预计{random.choice(years)}年达到{random.choice(numbers)}亿元规模",
        f"{random.choice(space_companies)}卫星星座计划启动，覆盖全球",
        f"商业航天{random.choice(['火箭', '卫星', '发射'])}技术获得重大突破",
        f"{random.choice(space_companies)}公司商业火箭{random.choice(numbers)}发射成功",
        f"商业航天产业{random.choice(years)}年投资规模达{random.choice(numbers)}亿元",
        f"{random.choice(space_companies)}成功完成{random.choice(numbers)}次商业发射",
        f"商业航天{random.choice(['回收', '复用', '低成本'])}技术取得突破",
        f"{random.choice(space_companies)}获得{random.choice(numbers)}颗卫星订单",
        f"商业航天市场{random.choice(years)}年预计增长{random.choice(percentages)}%",
        f"{random.choice(space_companies)}火箭发射成功率提升至{random.choice(['95', '98', '99'])}%",
        f"商业航天{random.choice(['卫星', '火箭', '发射场'])}建设加速",
        f"{random.choice(space_companies)}完成{random.choice(numbers)}亿元融资",
        f"商业航天产业链{random.choice(['上游', '中游', '下游'])}快速发展",
    ]
    titles.extend(space_titles)
    
    # 生成固态电池标题（17条）
    battery_titles = [
        f"固态电池技术{random.choice(['能量密度', '安全性', '成本'])}取得突破性进展",
        f"{random.choice(battery_companies)}公司固态电池能量密度达到{random.choice(numbers)}Wh/kg",
        f"固态电池{random.choice(years)}年有望实现量产",
        f"{random.choice(battery_companies)}企业固态电池项目获得{random.choice(numbers)}亿元投资",
        f"固态电池成本预计{random.choice(years)}年下降{random.choice(percentages)}%",
        f"{random.choice(battery_companies)}公司固态电池通过{random.choice(numbers)}项安全测试",
        f"固态电池{random.choice(['硫化物', '氧化物', '聚合物'])}技术路线获得认可",
        f"{random.choice(battery_companies)}车企宣布{random.choice(years)}年搭载固态电池",
        f"固态电池{random.choice(['充电速度', '循环寿命', '安全性'])}大幅提升",
        f"{random.choice(battery_companies)}固态电池项目启动，投资{random.choice(numbers)}亿元",
        f"固态电池{random.choice(years)}年市场规模预计达{random.choice(numbers)}亿元",
        f"{random.choice(battery_companies)}固态电池能量密度突破{random.choice(['400', '500', '600'])}Wh/kg",
        f"固态电池{random.choice(['材料', '工艺', '设备'])}技术获得突破",
        f"{random.choice(battery_companies)}固态电池通过{random.choice(['针刺', '挤压', '过充'])}测试",
        f"固态电池产业链{random.choice(['上游', '中游', '下游'])}加速布局",
        f"{random.choice(battery_companies)}固态电池{random.choice(years)}年量产计划公布",
        f"固态电池技术路线{random.choice(['硫化物', '氧化物', '聚合物'])}竞争激烈",
    ]
    titles.extend(battery_titles)
    
    # 生成猪肉价格标题（16条）
    pork_titles = [
        f"猪肉价格{random.choice(weeks_months)}周{random.choice(weeks_months)}涨{random.choice(percentages)}%",
        f"{random.choice(regions)}地区猪肉价格{random.choice(['25', '30', '35', '40'])}元/公斤",
        f"生猪存栏量{random.choice(['增加', '减少', '稳定'])}, 猪肉价格{random.choice(['25', '30', '35'])}元",
        f"{random.choice(weeks_months)}月猪肉价格环比{random.choice(percentages)}%",
        f"猪肉价格受{random.choice(['供应', '需求', '成本'])}因素影响上涨{random.choice(percentages)}%",
        f"{random.choice(regions)}地区猪肉供应{random.choice(['充足', '紧张', '稳定'])}, 价格{random.choice(['25', '30', '35'])}元",
        f"猪肉价格{random.choice(['上涨', '下跌', '震荡'])}趋势，预计{random.choice(['25', '30', '35'])}元",
        f"{random.choice(pork_companies)}企业猪肉销量{random.choice(['增长', '下降', '持平'])}, 价格{random.choice(['25', '30', '35'])}元",
        f"猪肉价格{random.choice(weeks_months)}月环比{random.choice(percentages)}%，{random.choice(regions)}地区涨幅最大",
        f"{random.choice(regions)}地区猪肉价格{random.choice(['连续', '首次'])}{random.choice(weeks_months)}周{random.choice(['上涨', '下跌'])}",
        f"生猪价格{random.choice(['上涨', '下跌', '稳定'])}, 猪肉价格{random.choice(['同步', '滞后'])}调整",
        f"{random.choice(pork_companies)}{random.choice(weeks_months)}月猪肉销量{random.choice(numbers)}万头，价格{random.choice(['25', '30', '35'])}元",
        f"猪肉价格受{random.choice(['饲料', '运输', '疫情'])}成本影响{random.choice(['上涨', '下跌'])}{random.choice(percentages)}%",
        f"{random.choice(regions)}地区猪肉{random.choice(['批发', '零售'])}价格{random.choice(['25', '30', '35'])}元/公斤",
        f"猪肉价格{random.choice(years)}年{random.choice(weeks_months)}月{random.choice(['同比', '环比'])}{random.choice(['上涨', '下跌'])}{random.choice(percentages)}%",
        f"{random.choice(pork_companies)}预计{random.choice(years)}年猪肉价格{random.choice(['上涨', '下跌', '稳定'])}",
    ]
    titles.extend(pork_titles)
    
    # 打乱顺序
    random.shuffle(titles)
    
    return titles


# ==================== 向量化和聚类 ====================
def perform_clustering(titles: List[str]) -> BERTopic:
    """使用 BGE-M3 模型进行向量化，BERTopic 进行聚类"""
    
    print("\n正在加载 BGE-M3 模型...")
    # 加载 BGE-M3 模型，指定使用 CUDA
    # 注意：已通过环境变量强制使用 safetensors 格式
    model = SentenceTransformer('BAAI/bge-m3', device=DEVICE)
    print("模型加载完成！")
    
    print("\n正在进行向量化...")
    # 生成嵌入向量
    embeddings = model.encode(titles, show_progress_bar=True, batch_size=32)
    print(f"向量化完成！向量维度: {embeddings.shape}")
    
    print("\n正在进行聚类...")
    # 使用 BERTopic 进行聚类
    # 设置较低的 min_topic_size，因为我们只有 50 条数据
    topic_model = BERTopic(
        embedding_model=model,
        min_topic_size=3,  # 最小主题大小
        verbose=True
    )
    
    topics, probs = topic_model.fit_transform(titles, embeddings=embeddings)
    
    print("聚类完成！")
    
    return topic_model, topics, probs


# ==================== 结果输出 ====================
def print_topic_info(topic_model: BERTopic, titles: List[str], topics: List[int]):
    """打印发现的主题信息"""
    
    print("\n" + "="*60)
    print("主题发现结果 (Topic Info)")
    print("="*60)
    
    # 获取主题信息
    topic_info = topic_model.get_topic_info()
    print("\n主题统计:")
    print(topic_info)
    
    # 显示每个主题的关键词和代表性文档
    print("\n" + "-"*60)
    print("各主题详细信息:")
    print("-"*60)
    
    for topic_id in sorted(set(topics)):
        if topic_id == -1:  # -1 表示异常值/噪声
            print(f"\n主题 -1 (异常值/噪声):")
        else:
            print(f"\n主题 {topic_id}:")
        
        # 获取主题的关键词
        topic_words = topic_model.get_topic(topic_id)
        if topic_words:
            print("  关键词:")
            for word, score in topic_words[:10]:  # 显示前10个关键词
                print(f"    - {word}: {score:.4f}")
        
        # 显示该主题下的文档
        topic_docs = [titles[i] for i, t in enumerate(topics) if t == topic_id]
        print(f"  文档数量: {len(topic_docs)}")
        print("  代表性文档:")
        for i, doc in enumerate(topic_docs[:5], 1):  # 显示前5个文档
            print(f"    {i}. {doc}")
    
    print("\n" + "="*60)


# ==================== OpenAI API 接口预留 ====================
def call_llm_api(prompt: str, model: str = "gpt-3.5-turbo") -> str:
    """
    预留的 OpenAI 格式 API 调用接口
    后续可以填写豆包的 base_url 和 api_key
    """
    if not OPENAI_BASE_URL or not OPENAI_API_KEY:
        return "API 配置未完成，请填写 OPENAI_BASE_URL 和 OPENAI_API_KEY"
    
    # 这里预留接口，后续可以接入豆包 API
    # from openai import OpenAI
    # client = OpenAI(base_url=OPENAI_BASE_URL, api_key=OPENAI_API_KEY)
    # response = client.chat.completions.create(...)
    # return response.choices[0].message.content
    
    return "LLM API 调用接口已预留"


# ==================== 主函数 ====================
def main():
    """主函数"""
    print("="*60)
    print("A股叙事发现 MVP Demo")
    print("="*60)
    
    # 1. 生成模拟数据
    print("\n正在生成模拟数据...")
    titles = generate_mock_news_titles()
    print(f"生成了 {len(titles)} 条新闻标题")
    print("\n前5条标题示例:")
    for i, title in enumerate(titles[:5], 1):
        print(f"  {i}. {title}")
    
    # 2. 向量化和聚类
    topic_model, topics, probs = perform_clustering(titles)
    
    # 3. 输出结果
    print_topic_info(topic_model, titles, topics)
    
    print("\nDemo 完成！")


if __name__ == "__main__":
    main()
