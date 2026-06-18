#!/usr/bin/env python3
"""
Planner Agent — 股票解析 + 生成研究规格
输入：用户字符串（如「比亚迪」）
输出：spec.json
"""

import sys
import json
import re
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any

# 添加 tushare_tools 到路径
_TUSHARE_DIR = Path(__file__).parent.parent / "tushare_tools"
sys.path.insert(0, str(_TUSHARE_DIR))

try:
    import tushare as ts
    from config import tushare_cfg
except ImportError as e:
    print(f"❌ 导入 tushare_tools 失败: {e}")
    sys.exit(1)

PROMPT_FILE = Path(__file__).parent / "prompts" / "planner.md"


# ============================================================
# Tushare 股票查询
# ============================================================

def _init_pro():
    """初始化 Tushare API"""
    token = tushare_cfg.token
    if not token:
        raise RuntimeError("TUSHARE_TOKEN 未配置")
    return ts.pro_api(token)


def _search_stock(pro, query: str) -> Optional[Dict[str, Any]]:
    """
    通过名称或代码搜索股票（支持 A 股 + 港股），返回最匹配的结果
    """
    query = query.strip()

    # ---- 港股代码检测 ----
    # 格式：00700.HK / 0700.HK / 5位数字（港股代码）
    hk_match = re.match(r'^(\d{4,5})\.HK$', query, re.IGNORECASE)
    if hk_match:
        hk_code = f"{int(hk_match.group(1)):05d}.HK"
        return _search_hk_stock(pro, hk_code)
    if re.match(r'^\d{4,5}$', query):
        hk_code = f"{int(query):05d}.HK"
        result = _search_hk_stock(pro, hk_code)
        if result:
            return result

    # ---- A 股代码检测 ----
    ts_code = None
    # 已经是标准格式（如 002594.SZ, 600519.SH）
    if re.match(r'^\d{6}\.(SH|SZ|BJ)$', query, re.IGNORECASE):
        ts_code = query.upper()
    # 6位纯数字
    elif re.match(r'^\d{6}$', query):
        symbol = query
        if symbol.startswith('60') or symbol.startswith('68'):
            ts_code = f"{symbol}.SH"
        elif symbol.startswith(('00', '30')):
            ts_code = f"{symbol}.SZ"
        elif symbol.startswith(('83', '87', '43')):
            ts_code = f"{symbol}.BJ"

    if ts_code:
        basic_df = pro.stock_basic(
            ts_code=ts_code,
            fields='ts_code,symbol,name,area,industry,list_date,market,list_status'
        )
        if basic_df is not None and not basic_df.empty:
            return basic_df.iloc[0].to_dict()

    # ---- A 股模糊搜索（按名称） ----
    basic_df = pro.stock_basic(
        name=query,
        fields='ts_code,symbol,name,area,industry,list_date,market,list_status'
    )
    if basic_df is not None and not basic_df.empty:
        if len(basic_df) > 1:
            basic_df = basic_df[basic_df['list_status'] == 'L']
            if len(basic_df) > 1:
                print(f"⚠️  找到 {len(basic_df)} 只匹配股票，取第一个: {basic_df.iloc[0]['name']}")
        return basic_df.iloc[0].to_dict()

    # ---- A 股按代码包含查询 ----
    if re.match(r'^\d+$', query):
        basic_df = pro.stock_basic(
            symbol=query,
            fields='ts_code,symbol,name,area,industry,list_date,market,list_status'
        )
        if basic_df is not None and not basic_df.empty:
            return basic_df.iloc[0].to_dict()

    # ---- 港股按名称搜索（hk_basic 的 name 参数不支持过滤，全量拉取后 pandas 筛选） ----
    try:
        hk_all = pro.hk_basic()
        if hk_all is not None and not hk_all.empty:
            hk_match = hk_all[hk_all['name'].str.contains(query, na=False)]
            if not hk_match.empty:
                if len(hk_match) > 1:
                    # 优先上市状态，其次港股通标的（通常 A 股投资者关注）
                    hk_match_active = hk_match[hk_match['list_status'] == 'L']
                    if len(hk_match_active) > 1:
                        print(f"⚠️  找到 {len(hk_match_active)} 只港股，取第一个: {hk_match_active.iloc[0]['name']}")
                        return _normalize_hk_stock(hk_match_active.iloc[0].to_dict())
                    elif len(hk_match_active) == 1:
                        return _normalize_hk_stock(hk_match_active.iloc[0].to_dict())
                return _normalize_hk_stock(hk_match.iloc[0].to_dict())
    except Exception as e:
        print(f"⚠️  港股搜索失败: {e}")

    return None


def _search_hk_stock(pro, ts_code: str) -> Optional[Dict[str, Any]]:
    """通过港股代码精确查询"""
    try:
        hk_df = pro.hk_basic(ts_code=ts_code)
        if hk_df is not None and not hk_df.empty:
            return _normalize_hk_stock(hk_df.iloc[0].to_dict())
    except Exception as e:
        print(f"⚠️  hk_basic 查询失败: {e}")
    return None


def _normalize_hk_stock(raw: Dict[str, Any]) -> Dict[str, Any]:
    """
    将 hk_basic 返回字段统一为与 stock_basic 兼容的格式
    hk_basic: ts_code, name, fullname, enname, market, list_status, list_date, ...
    stock_basic: ts_code, symbol, name, area, industry, market, list_date, list_status

    注：hk_basic 无 industry 字段，以 market（主板/创业板）作为参考
    """
    ts_code = raw.get('ts_code', '')
    symbol = ts_code.replace('.HK', '') if '.HK' in ts_code else ts_code[:5]
    # 港股 industry 需后续从 hk_fina_indicator 或其他来源补充
    # 暂时用 '互联网'/'金融' 等常见分类做简单推断
    name = raw.get('name', '')
    industry = _guess_hk_industry(name)
    return {
        'ts_code': ts_code,
        'symbol': symbol,
        'name': name,
        'area': '香港',
        'industry': industry,
        'list_date': raw.get('list_date', ''),
        'market': '港股',
        'list_status': raw.get('list_status', 'L'),
    }


def _guess_hk_industry(name: str) -> str:
    """根据港股名称推测行业（后续可替换为 hk_fina_indicator 的 industry 字段）"""
    name_lower = name.lower()
    if any(kw in name for kw in ['腾讯', '阿里', '百度', '网易', '美团', '京东', '快手', '哔哩', '微博', '小米', '联想']):
        return '互联网'
    if any(kw in name for kw in ['银行', '金融', '保险', '证券', '信托']):
        return '金融'
    if any(kw in name for kw in ['石油', '石化', '中海油', '中石油', '中石化', '能源', '煤炭', '电力', '燃气']):
        return '能源'
    if any(kw in name for kw in ['汽车', '比亚迪', '吉利', '长城', '蔚来', '小鹏', '理想']):
        return '汽车'
    if any(kw in name for kw in ['医药', '生物', '医疗', '药明', '百济', '信达', '康希诺']):
        return '医药'
    if any(kw in name for kw in ['地产', '置业', '物业', '房产', '碧桂园', '万科', '龙湖', '华润置地']):
        return '房地产'
    if any(kw in name for kw in ['消费', '食品', '饮料', '啤酒', '蒙牛', '农夫', '海底捞', '百胜']):
        return '消费'
    if any(kw in name for kw in ['电信', '移动', '联通', '通信']):
        return '电信'
    if any(kw in name for kw in ['航运', '港口', '物流', '运输', '航空']):
        return '交通运输'
    if any(kw in name for kw in ['半导体', '芯片', '中芯', '华虹']):
        return '半导体'
    return '综合'


# ============================================================
# 行业 → 板块映射
# ============================================================

INDUSTRY_TO_SECTOR = {
    '白酒': '白酒',
    '汽车整车': '汽车',
    '汽车配件': '汽车',
    '汽车服务': '汽车',
    '汽车': '汽车',
    '中药': '医药',
    '化学制药': '医药',
    '生物制药': '医药',
    '医药商业': '医药',
    '医疗器械': '医药',
    '医药': '医药',
    '航运': '航运港口',
    '港口': '航运港口',
    '银行': '银行',
    '证券': '证券',
    '保险': '保险',
    '金融': '金融',
    '煤炭': '能源',
    '石油': '能源',
    '能源': '能源',
    '电力': '电力',
    '新型电力': '电力',
    '水力发电': '电力',
    '火力发电': '电力',
    '水泥': '建材',
    '钢铁': '建材',
    '半导体': '半导体',
    '互联网': '互联网',
    '软件服务': '信息技术',
    'IT设备': '信息技术',
    '通信设备': '信息技术',
    '信息技术': '信息技术',
    '电信': '电信',
    '食品': '食品饮料',
    '饮料': '食品饮料',
    '乳制品': '食品饮料',
    '消费': '消费',
    '家用电器': '家电',
    '房地产': '房地产',
    '元器件': '电子',
    '电气设备': '电气设备',
    '工程机械': '机械',
    '化工原料': '化工',
    '化纤': '化工',
    '农药化肥': '化工',
    '运输服务': '交通运输',
    '空运': '交通运输',
    '铁路': '交通运输',
    '交通运输': '交通运输',
    '供气供热': '公用事业',
    '水务': '公用事业',
    '环境保护': '公用事业',
    '广告包装': '传媒',
    '影视音像': '传媒',
    '文教休闲': '传媒',
    '矿物制品': '有色',
    '小金属': '有色',
    '铝': '有色',
    '铜': '有色',
    '黄金': '有色',
    '普钢': '钢铁',
    '专用机械': '机械',
    '纺织': '纺织服装',
    '服饰': '纺织服装',
    '百货': '商业连锁',
    '超市连锁': '商业连锁',
    '农用机械': '农业',
    '农业综合': '农业',
    '种植业': '农业',
    '渔业': '农业',
    '饲料': '农业',
    '旅游景点': '旅游',
    '酒店餐饮': '旅游',
    '医疗保健': '医疗保健',
    '区域地产': '房地产',
    '全国地产': '房地产',
    '综合': '综合',
}


def _industry_to_sector(industry: str) -> str:
    """将 Tushare 行业映射到报告目录板块"""
    for key, sector in INDUSTRY_TO_SECTOR.items():
        if key in industry:
            return sector
    return '综合'


# ============================================================
# Focus Hints 生成
# ============================================================

def _generate_focus_hints(name: str, industry: str) -> list:
    """
    根据股票名称和行业生成重点关注提示（基于规则，不依赖 LLM）
    """
    hints = []

    # 行业通用关注点
    industry_hints = {
        '白酒': ['高端化趋势与千元价格带竞争', '渠道库存周期与批价波动', '分红率提升空间', '年轻消费群体渗透'],
        '汽车': ['新能源渗透率与燃油车替代节奏', '海外出口增速与关税风险', '智能化（自动驾驶）竞争格局', '价格战与毛利率趋势'],
        '医药': ['集采政策影响（品种+金额）', '创新药管线估值', '医保控费趋势', '中药 OTC 品牌护城河'],
        '半导体': ['国产替代进度', 'AI 算力需求拉动', '库存周期位置', '美国制裁/出口管制'],
        '银行': ['净息差趋势', '资产质量（不良率）', '分红率与资本充足率', '房地产风险敞口'],
        '电力': ['煤价成本波动', '新能源装机增速', '电价市场化改革', 'CCER/碳交易收益'],
        '煤炭': ['煤价周期位置', '长协比例与稳定性', '分红能力（高股息逻辑）', '能源转型长期威胁'],
        '航运港口': ['运价周期位置', '全球贸易增速', '船队扩张节奏', '散改集政策红利'],
        '能源': ['能源价格周期', '新能源转型', '资源储量与开采年限', '政策补贴与税收'],
        '食品饮料': ['消费降级/升级趋势', '原材料成本波动', '渠道变革（线上占比）', '品牌集中度提升'],
        '家电': ['出海增速', '房地产周期关联', '智能化升级', '原材料成本（铜/钢）'],
        '房地产': ['政策松绑力度', '销售去化率', '债务到期压力', '土储质量'],
        '信息技术': ['AI 商业化进度', '客户预算趋势', 'SaaS 订阅占比', '国产替代政策红利'],
        '化工': ['产品价格周期', '产能扩张节奏', '原材料成本', '环保政策约束'],
        '机械': ['设备更新周期', '海外市场拓展', '电动化趋势', '基建/地产需求'],
    }

    for key, items in industry_hints.items():
        if key in industry:
            hints = items[:4]  # 取前4个
            break

    if not hints:
        hints = [
            f'{industry}行业景气度与周期位置',
            '行业竞争格局与集中度趋势',
            '公司核心竞争力与护城河',
            '估值水平与安全边际',
        ]

    return hints


# ============================================================
# 主函数
# ============================================================

def run_planner(user_input: str, workspace_dir: Path) -> Dict[str, Any]:
    """
    执行 Planner：
    1. 通过 Tushare 查股票代码
    2. 生成 spec.json

    返回 spec 字典
    """
    print(f"\n{'='*60}")
    print(f"🔍 Planner: 解析输入 '{user_input}'")
    print(f"{'='*60}")

    # 初始化 Tushare
    pro = _init_pro()

    # 搜索股票
    stock_info = _search_stock(pro, user_input)
    if not stock_info:
        return {"error": f"无法识别股票: {user_input}"}

    name = stock_info.get('name', '')
    ts_code = stock_info.get('ts_code', '')
    industry = stock_info.get('industry', '')
    market = stock_info.get('market', 'A股')
    exchange = ts_code.split('.')[-1] if '.' in ts_code else ''

    # 映射报告目录
    if market == '港股':
        sector = _industry_to_sector(industry)
        report_dir = f"港股/{sector}"
    else:
        sector = _industry_to_sector(industry)
        report_dir = f"A股/{sector}"

    # 生成关注点
    focus_hints = _generate_focus_hints(name, industry)

    spec = {
        "ts_code": ts_code,
        "name": name,
        "market": market,
        "industry": industry,
        "exchange": exchange,
        "focus_hints": focus_hints,
        "report_dir": report_dir,
        "created_at": datetime.now().isoformat(),
        "raw_stock_info": stock_info,
    }

    # 写入 spec.json
    stock_dir = workspace_dir / ts_code
    stock_dir.mkdir(parents=True, exist_ok=True)
    spec_path = stock_dir / "spec.json"
    with open(spec_path, 'w', encoding='utf-8') as f:
        json.dump(spec, f, ensure_ascii=False, indent=2, default=str)

    print(f"✅ 识别: {name} ({ts_code})")
    print(f"   行业: {industry} | 市场: {market}")
    print(f"   报告目录: {report_dir}")
    print(f"   关注维度: {', '.join(focus_hints)}")
    print(f"   规格文件: {spec_path}")

    return spec


# ============================================================
# 基金 Planner（V1.0）
# ============================================================

FUND_TYPE_TO_REPORT_DIR = {
    '股票型': '基金/股票型',
    '指数型': '基金/指数型',
    '指数增强型': '基金/指数增强',
    '混合型': '基金/混合型',
    '债券型': '基金/债券型',
    '货币型': '基金/货币型',
    'QDII': '基金/QDII',
    'ETF': '基金/ETF',
    'LOF': '基金/LOF',
    'FOF': '基金/FOF',
}

def _type_to_report_dir(fund_type: str) -> str:
    """将 Tushare fund type 映射到报告目录"""
    if fund_type in FUND_TYPE_TO_REPORT_DIR:
        return FUND_TYPE_TO_REPORT_DIR[fund_type]
    # 模糊匹配
    for key, path in FUND_TYPE_TO_REPORT_DIR.items():
        if key in fund_type:
            return path
    return '基金/其他'


def run_fund_planner(user_input: str, workspace_dir: Path) -> Dict[str, Any]:
    """
    执行基金 Planner：
    1. 通过 Tushare fund_basic 查基金代码
    2. 生成 spec.json
    """
    print(f"\n{'='*60}")
    print(f"🔍 Fund Planner: 解析输入 '{user_input}'")
    print(f"{'='*60}")

    pro = _init_pro()

    from run_fund import search_fund
    fund_info = search_fund(pro, user_input)

    if not fund_info:
        # 尝试用股票 planner 搜索（可能是名称混淆）
        return {"error": f"无法识别基金: {user_input}（已尝试 Tushare fund_basic 查询）"}

    name = fund_info.get('name', '')
    ts_code = fund_info.get('ts_code', '')
    fund_type = fund_info.get('type', '')
    invest_type = fund_info.get('invest_type', '')
    management = fund_info.get('management', '')

    report_dir = _type_to_report_dir(fund_type)

    # 生成基金关注点
    focus_hints = _generate_fund_focus_hints(fund_type, name)

    spec = {
        "ts_code": ts_code,
        "name": name,
        "asset_type": "fund",
        "fund_type": fund_type,
        "invest_type": invest_type,
        "market": "A股",
        "management": management,
        "industry": fund_type,
        "focus_hints": focus_hints,
        "report_dir": report_dir,
        "exchange": "OF",
        "created_at": datetime.now().isoformat(),
        "raw_fund_info": {k: str(v) for k, v in fund_info.items()},
    }

    # 写入 spec.json
    fund_dir = workspace_dir / ts_code
    fund_dir.mkdir(parents=True, exist_ok=True)
    spec_path = fund_dir / "spec.json"
    with open(spec_path, 'w', encoding='utf-8') as f:
        json.dump(spec, f, ensure_ascii=False, indent=2, default=str)

    print(f"✅ 识别: {name} ({ts_code})")
    print(f"   类型: {fund_type} | 投资类型: {invest_type}")
    print(f"   管理公司: {management}")
    print(f"   报告目录: {report_dir}")
    print(f"   关注维度: {', '.join(focus_hints)}")
    print(f"   规格文件: {spec_path}")

    return spec


def _generate_fund_focus_hints(fund_type: str, name: str) -> list:
    """根据基金类型生成重点关注提示"""
    hints = []

    type_hints = {
        'ETF': ['跟踪误差与偏离度', '折溢价率与套利机制', '规模与流动性（日均成交额）', '费率 vs 同类最低（博格成本审计）'],
        '指数型': ['跟踪误差', '费率（博格第一关）', '规模与流动性', '是否有更便宜的替代品'],
        '指数增强型': ['超额收益稳定性（IR）', '增强策略的透明度', '费率 vs 纯被动ETF', '规模是否侵蚀超额收益'],
        '股票型': ['与沪深300ETF的费后回报对比', '基金经理能力 vs 风格运气', '换手率与隐性成本', '规模增长后业绩变化'],
        '混合型': ['股债配置比例与调仓逻辑', '费率对比', '与 60/40 基准对比', '基金经理历史择时能力'],
        '债券型': ['信用风险暴露', '久期与利率敏感度', '费率（债券基金费率对回报影响更大）', '与国债ETF对比'],
        'QDII': ['汇率风险与对冲成本', '底层资产质量', '费率（QDII通常费率更高）', '跟踪误差（跨境套利难度）'],
    }

    for key, items in type_hints.items():
        if key in fund_type:
            hints = items[:4]
            break

    if not hints:
        hints = [
            '费率水平（博格成本审计）',
            '与基准/同类对比',
            '管理人与策略稳定性',
            '规模与流动性',
        ]

    return hints


# ============================================================
# CLI 入口
# ============================================================

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python planner.py <股票名称或代码>")
        print("      python planner.py --fund <基金名称或代码>")
        print("示例: python planner.py 比亚迪")
        print("      python planner.py --fund 沪深300ETF")
        sys.exit(1)

    is_fund = sys.argv[1] == '--fund'
    if is_fund:
        if len(sys.argv) < 3:
            print("请提供基金名称或代码")
            sys.exit(1)
        user_input = sys.argv[2]
        workspace = Path(__file__).parent / "workspace"
        spec = run_fund_planner(user_input, workspace)
    else:
        user_input = sys.argv[1]
        workspace = Path(__file__).parent / "workspace"
        spec = run_planner(user_input, workspace)

    print(json.dumps(spec, ensure_ascii=False, indent=2))
