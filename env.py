import os

os.environ["NO_PROXY"] = "api.deepseek.com,geocoding-api.open-meteo.com,api.open-meteo.com"


def _load_env(path=".env"):
    """从 .env 文件读取配置（.env 已被 .gitignore 排除，不会上传到 GitHub）"""
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip())


_load_env()

# 优先使用系统环境变量里的 DEEPSEEK_API_KEY，否则用 .env 文件里的
deepseek_API_key = os.environ.get("DEEPSEEK_API_KEY", "")
