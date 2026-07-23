"""
🚀 你的第一个 LangChain 程序
============================
先用最简单的方式调一次大模型，感受一下流程。
"""

# ---------- 第 1 步：设置你的 API Key ----------
# 去 https://platform.openai.com/api-keys 复制你的 key
# 然后把下面的 "sk-..." 替换成你自己的
import os
os.environ["OPENAI_API_KEY"] = "sk-你的key在这里替换"

# ---------- 第 2 步：调一次大模型 ----------
from openai import OpenAI

client = OpenAI()

response = client.chat.completions.create(
    model="gpt-4o-mini",  # 便宜又好用的模型
    messages=[
        {"role": "user", "content": "用一句话解释什么是大语言模型"}
    ]
)

# 打印结果
print("=" * 40)
print("🤖 模型的回答：")
print(response.choices[0].message.content)
print("=" * 40)
