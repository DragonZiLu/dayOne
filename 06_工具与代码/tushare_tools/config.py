"""
Tushare Pro 配置模块
参考 weekly_harness/config/settings.py 的实现
"""
import os
from pathlib import Path
from dataclasses import dataclass, field

# 加载 .env 文件（tushare token 等敏感信息存放在此）
def load_env_file(env_path: Path):
    """手动加载 .env 文件（避免依赖 python-dotenv）"""
    if not env_path.exists():
        return
    with open(env_path, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ[key.strip()] = value.strip()

# 加载 .env 文件
_env_path = Path(__file__).parent / ".env"
if not _env_path.exists():
    # 如果 tushare_tools/.env 不存在，尝试从 weekly_harness 复制
    _weekly_env = Path.home() / "Work" / "weekly_harness" / ".env"
    if _weekly_env.exists():
        print(f"警告: tushare_tools/.env 不存在，请确保已配置 TUSHARE_TOKEN")
load_env_file(_env_path)


@dataclass
class TushareConfig:
    """Tushare Pro 配置"""
    token: str = field(default_factory=lambda: os.getenv("TUSHARE_TOKEN", ""))
    # 每分钟请求限制（根据积分档位调整）
    requests_per_minute: int = 200
    # 请求重试次数
    max_retries: int = 3
    # 重试等待秒数
    retry_delay: float = 0.5
    # 数据缓存目录
    cache_dir: Path = field(
        default_factory=lambda: Path(__file__).parent.parent / "cache"
    )


# 全局配置实例
tushare_cfg = TushareConfig()

# 检查 token 是否配置
if not tushare_cfg.token or tushare_cfg.token == "your_token_here":
    print("⚠️  警告: TUSHARE_TOKEN 未配置或使用了默认值")
    print("请编辑 dayOne/.env 文件，设置正确的 Tushare Pro token")
    print("Token 获取地址: https://tushare.pro/register")
