"""
Generate 500 sample accounts and 500 sample todos for testing.
Run: python seed_test_data.py

生成 500 条测试账号和 500 条测试待办事项。
"""
import sys, os, json, random, string, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.database import get_connection, init_db
from backend.crypto import encrypt, decrypt

# ─── Config（配置：数量、主密码） ───
NUM_ACCOUNTS = 500   # 生成的账号数
NUM_TODOS = 500      # 生成的待办数
_MASTER_PASSWORD = "test*********-123"

# ─── Sample data pools（示例数据池） ───
PLATFORMS = [    # 常用平台列表（含中英文网站）
    "github.com", "gitlab.com", "google.com", "microsoft.com", "apple.com",
    "amazon.com", "twitter.com", "facebook.com", "instagram.com", "linkedin.com",
    "stackoverflow.com", "reddit.com", "medium.com", "notion.so", "figma.com",
    "slack.com", "discord.com", "telegram.org", "whatsapp.com", "zoom.us",
    "netflix.com", "spotify.com", "twitch.tv", "youtube.com", "aliyun.com",
    "tencent.com", "baidu.com", "taobao.com", "jd.com", "weibo.com",
]
USERNAMES = [    # 用户名池（含中文拼音）
    "alice", "bob", "charlie", "david", "eve", "frank", "grace", "heidi",
    "ivan", "judy", "mallory", "oscar", "peggy", "trent", "victor", "walter",
    "admin", "root", "user", "test", "demo", "dev", "ops", "qa",
    "zhangsan", "lisi", "wangwu", "zhaoliu", "sunqi", "zhouba",
]
TAGS_POOL = ["work", "personal", "dev", "social", "finance", "shopping", "school", "娱乐", "工具", "重要"]

TODO_TITLES = [   # 待办标题示例（中英混合）
    "完成项目文档", "修复登录页 Bug", "更新依赖版本", "重构 API 接口",
    "编写单元测试", "部署到测试环境", "代码审查", "数据库迁移",
    "添加用户反馈功能", "优化页面加载速度", "设计系统架构图",
    "整理本周周报", "准备演示文稿", "回复客户邮件", "安排团队会议",
    "学习新技术栈", "备份数据库", "更新部署脚本", "检查服务器日志",
    "处理线上告警", "编写技术方案", "对接第三方 API", "性能压测",
    "升级安全策略", "配置 CI/CD 流水线",
]
TODO_DESCS = [    # 待办描述池（部分为空，部分有详细说明）
    "", "", "", "", "",
    "需要仔细处理边界情况", "参考了官方文档的实现", "和团队成员讨论过方案",
    "优先级较高请尽快处理", "这是一个长期任务",
]

def random_date(days_ago=90):
    """生成过去 days_ago 天内的随机日期时间。"""
    d = datetime.datetime.now() - datetime.timedelta(days=random.randint(0, days_ago))
    return d.strftime("%Y-%m-%d %H:%M:%S")

def random_date_short(days_ago=90):
    """生成 [-30, +60] 天范围内的随机短日期（YYYY-MM-DD）。"""
    d = datetime.datetime.now() + datetime.timedelta(days=random.randint(-30, 60))
    return d.strftime("%Y-%m-%d")

def seed():
    """主函数：初始化数据库并填充测试数据。"""
    init_db()
    conn = get_connection()

    # Clear existing data（可选——如需保留数据请注释掉）
    conn.execute("DELETE FROM accounts")
    conn.execute("DELETE FROM todos")
    conn.execute("DELETE FROM attachments")
    conn.commit()

    print(f"Generating {NUM_ACCOUNTS} accounts...")
    seen = set()   # 用于去重 (platform, username) 组合
    for i in range(1, NUM_ACCOUNTS + 1):
        while True:
            platform = random.choice(PLATFORMS)
            username = random.choice(USERNAMES)
            if random.random() < 0.3:
                username += str(random.randint(1, 999))
            key = (platform, username)
            if key not in seen:
                seen.add(key)
                break
        plain_pwd = ''.join(random.choices(string.ascii_letters + string.digits, k=12))
        encrypted_pwd = encrypt(_MASTER_PASSWORD, plain_pwd)  # 加密后存储
        tags = ','.join(random.sample(TAGS_POOL, random.randint(1, 4)))
        note = random.choice(["", "", "", f"这是{platform}的账号", f"备用账号{random.randint(1,9)}"])
        created = random_date()
        conn.execute(
            "INSERT INTO accounts (platform, username, password, note, tags, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
            (platform, username, encrypted_pwd, note, tags, created, created),
        )
        if i % 100 == 0:
            conn.commit()
            print(f"  ... {i} accounts")
    conn.commit()
    print(f"Done: {NUM_ACCOUNTS} accounts")

    print(f"Generating {NUM_TODOS} todos...")
    for i in range(1, NUM_TODOS + 1):
        title = random.choice(TODO_TITLES)
        desc = random.choice(TODO_DESCS)
        priority = random.choices([0, 1, 2], weights=[2, 5, 3])[0]  # 权重偏向普通(1)
        completed = 1 if random.random() < 0.45 else 0  # 约 45% 已完成
        due = random_date_short() if random.random() < 0.4 else None  # 40% 有截止日期
        created = random_date()
        completed_at = None
        if completed:
            delta = random.randint(60, 86400 * 7)
            ct = datetime.datetime.strptime(created, "%Y-%m-%d %H:%M:%S") + datetime.timedelta(seconds=delta)
            completed_at = ct.strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "INSERT INTO todos (title, description, priority, completed, due_date, created_at, completed_at, sort_order) VALUES (?,?,?,?,?,?,?,?)",
            (title, desc, priority, completed, due, created, completed_at, i * 10),
        )
        if i % 100 == 0:
            conn.commit()
            print(f"  ... {i} todos")
    conn.commit()
    conn.close()
    print(f"Done: {NUM_TODOS} todos")
    print("\n✅ Seed complete! 500 accounts + 500 todos inserted.")

if __name__ == "__main__":
    seed()
