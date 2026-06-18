"""
Tushare Pro 数据获取工具包初始化脚本
用于检查依赖、配置是否完整
"""
import sys
import subprocess
import importlib.util

def check_dependency(package_name: str) -> bool:
    """检查 Python 包是否已安装"""
    spec = importlib.util.find_spec(package_name)
    if spec is not None:
        return True
    return False

def install_dependency(package_name: str):
    """安装 Python 包"""
    print(f"📦 正在安装 {package_name}...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", package_name])
        print(f"✅ {package_name} 安装成功")
    except subprocess.CalledProcessError:
        print(f"❌ {package_name} 安装失败，请手动安装: pip install {package_name}")
        return False
    return True

def check_env_file():
    """检查 .env 文件是否存在"""
    from pathlib import Path
    env_path = Path(__file__).parent / ".env"
    env_template = Path(__file__).parent / ".env.template"
    
    if not env_path.exists():
        print("⚠️  .env 文件不存在")
        if env_template.exists():
            print("💡 请复制模板文件并配置 token:")
            print("   cp .env.template .env")
            print("   然后编辑 .env 文件，填入你的 Tushare Pro token")
        else:
            print("💡 请创建 .env 文件，参考以下格式:")
            print("   TUSHARE_TOKEN=your_token_here")
        return False
    
    # 检查 token 是否配置
    with open(env_path, 'r') as f:
        content = f.read()
        if "TUSHARE_TOKEN" in content:
            for line in content.split('\n'):
                if line.startswith('TUSHARE_TOKEN='):
                    token = line.split('=', 1)[1].strip()
                    if token and token != "your_token_here":
                        print("✅ TUSHARE_TOKEN 已配置")
                        return True
                    else:
                        print("⚠️  TUSHARE_TOKEN 未正确配置（使用了默认值）")
                        print("   请编辑 .env 文件，填入你的 Tushare Pro token")
                        return False
    
    print("⚠️  .env 文件中未找到 TUSHARE_TOKEN")
    return False

def main():
    """主函数：检查并安装依赖"""
    print("=" * 60)
    print("Tushare Pro 数据获取工具包 - 初始化检查")
    print("=" * 60)
    
    # 1. 检查 Python 版本
    print(f"\n1️⃣  Python 版本: {sys.version}")
    
    # 2. 检查依赖包
    print(f"\n2️⃣  检查依赖包:")
    required_packages = ['tushare', 'pandas', 'numpy', 'requests']
    missing_packages = []
    
    for pkg in required_packages:
        if check_dependency(pkg):
            print(f"  ✅ {pkg} 已安装")
        else:
            print(f"  ❌ {pkg} 未安装")
            missing_packages.append(pkg)
    
    # 安装缺失的包
    if missing_packages:
        print(f"\n📦 正在安装缺失的依赖包: {', '.join(missing_packages)}")
        for pkg in missing_packages:
            if not install_dependency(pkg):
                print(f"❌ 初始化失败，请手动安装依赖: pip install {' '.join(missing_packages)}")
                return False
    
    # 3. 检查 .env 配置
    print(f"\n3️⃣  检查配置文件:")
    if not check_env_file():
        print("❌ 配置检查失败，请先配置 .env 文件")
        return False
    
    # 4. 测试 Tushare API 连接
    print(f"\n4️⃣  测试 Tushare Pro API 连接:")
    try:
        import tushare as ts
        from pathlib import Path
        from config import tushare_cfg
        
        pro = ts.pro_api(tushare_cfg.token)
        # 测试获取交易日历
        test_df = pro.trade_cal(exchange='SSE', start_date='20260101', end_date='20260105')
        if test_df is not None and not test_df.empty:
            print("  ✅ Tushare Pro API 连接成功")
        else:
            print("  ❌ Tushare Pro API 连接失败: 无法获取数据")
            return False
    except Exception as e:
        print(f"  ❌ Tushare Pro API 连接失败: {e}")
        return False
    
    print("\n" + "=" * 60)
    print("🎉 初始化检查完成！工具包已就绪")
    print("=" * 60)
    print("\n📝 后续步骤:")
    print("  1. 运行示例: python tushare_helper.py")
    print("  2. 查看文档: cat README.md")
    print("  3. 在深度调研报告中使用本工具包获取 A股数据\n")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
