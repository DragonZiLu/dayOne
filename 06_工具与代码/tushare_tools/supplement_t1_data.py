"""
补充 T1 标的缺失的关键数据：净利润、ROE、PE/PB/市值、分红
从 Tushare 按需拉取，存入缓存 JSON。
"""
import sys
import json
import time
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import tushare as ts
from config import tushare_cfg

ts.set_token(tushare_cfg.token)
pro = ts.pro_api()

CACHE_DIR = Path(__file__).parent.parent / "cache" / "t1_financials"

def supplement_stock(code: str):
    """为单只股票补充净利润、ROE、估值、分红数据"""
    cache_file = CACHE_DIR / f"{code.replace('.', '_')}.json"
    
    if not cache_file.exists():
        return
    
    with open(cache_file, "r") as f:
        data = json.load(f)
    
    # 检查是否已补充
    if "supplement" in data:
        return
    
    supplement = {}
    
    try:
        # ── 1. 净利润（income 详细接口） ──
        time.sleep(0.2)
        income_detail = pro.income(
            ts_code=code,
            start_date="20200101",
            end_date="20251231",
            period="year",
            fields="end_date,n_income,n_income_attr_p,revenue"
        )
        if income_detail is not None and not income_detail.empty:
            supplement["income_detail"] = []
            for _, row in income_detail.sort_values("end_date").iterrows():
                supplement["income_detail"].append({
                    "end_date": str(row["end_date"]),
                    "revenue": float(row["revenue"]) if pd.notna(row.get("revenue")) else None,
                    "n_income": float(row["n_income"]) if pd.notna(row.get("n_income")) else None,
                    "n_income_attr_p": float(row["n_income_attr_p"]) if pd.notna(row.get("n_income_attr_p")) else None,
                })
        
        # ── 2. ROE (fina_indicator) ──
        time.sleep(0.2)
        fina = pro.fina_indicator(
            ts_code=code,
            start_date="20200101",
            end_date="20251231",
            period="year",
            fields="end_date,roe,roa,current_ratio,quick_ratio,debt_to_assets"
        )
        if fina is not None and not fina.empty:
            supplement["fina_indicator"] = []
            for _, row in fina.sort_values("end_date").iterrows():
                supplement["fina_indicator"].append({
                    "end_date": str(row["end_date"]),
                    "roe": float(row["roe"]) if pd.notna(row.get("roe")) else None,
                    "roa": float(row["roa"]) if pd.notna(row.get("roa")) else None,
                    "current_ratio": float(row["current_ratio"]) if pd.notna(row.get("current_ratio")) else None,
                    "quick_ratio": float(row["quick_ratio"]) if pd.notna(row.get("quick_ratio")) else None,
                    "debt_to_assets": float(row["debt_to_assets"]) if pd.notna(row.get("debt_to_assets")) else None,
                })
        
        # ── 3. 估值数据（daily_basic，最近交易日） ──
        time.sleep(0.2)
        db = pro.daily_basic(
            ts_code=code,
            trade_date="20260612",  # 最近交易日
            fields="trade_date,pe,pb,ps, total_mv,dv_ratio"
        )
        if db is not None and not db.empty:
            row = db.iloc[0]
            supplement["valuation"] = {
                "trade_date": str(row["trade_date"]),
                "pe": float(row["pe"]) if pd.notna(row.get("pe")) else None,
                "pb": float(row["pb"]) if pd.notna(row.get("pb")) else None,
                "ps": float(row["ps"]) if pd.notna(row.get("ps")) else None,
                "total_mv": float(row["total_mv"]) if pd.notna(row.get("total_mv")) else None,
                "dv_ratio": float(row["dv_ratio"]) if pd.notna(row.get("dv_ratio")) else None,
            }
        
        # ── 4. 分红数据 ──
        time.sleep(0.2)
        div = pro.dividend(
            ts_code=code,
            fields="end_date,stk_div,cash_div,cash_div_tax,record_date",
            limit=10
        )
        if div is not None and not div.empty:
            supplement["dividend"] = []
            for _, row in div.sort_values("end_date", ascending=False).iterrows():
                supplement["dividend"].append({
                    "end_date": str(row["end_date"]),
                    "stk_div": float(row["stk_div"]) if pd.notna(row.get("stk_div")) else None,
                    "cash_div": float(row["cash_div"]) if pd.notna(row.get("cash_div")) else None,
                    "cash_div_tax": float(row["cash_div_tax"]) if pd.notna(row.get("cash_div_tax")) else None,
                    "record_date": str(row["record_date"]) if pd.notna(row.get("record_date")) else None,
                })
        
    except Exception as e:
        supplement["error"] = str(e)
        print(f"  ⚠️ {code}: {e}")
    
    data["supplement"] = supplement
    
    with open(cache_file, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    return True


def main():
    import sys
    
    # 从参数或默认列表获取代码
    if len(sys.argv) > 1:
        codes = sys.argv[1:]
    else:
        # 第一批重点行业标的
        codes = [
            # 化学制药
            "002773.SZ",  # 康弘药业
            # 电气设备
            "688819.SH", "000400.SZ",  # 天能股份, 许继电气
            # 互联网
            "603444.SH", "002517.SZ", "002558.SZ",  # 吉比特, 恺英网络, 巨人网络
            # 家用电器
            "000651.SZ", "002032.SZ", "603195.SH",  # 格力电器, 苏泊尔, 公牛集团
            # 港口
            "601880.SH", "601018.SH", "601298.SH",  # 辽港股份, 宁波港, 青岛港
            # 铝
            "000933.SZ", "601600.SH", "600219.SH",  # 神火股份, 中国铝业, 南山铝业
            # 医药商业
            "603939.SH", "600511.SH",  # 益丰药房, 国药股份
        ]
    
    print(f"补充 {len(codes)} 只股票的关键数据...")
    
    for i, code in enumerate(codes):
        print(f"  [{i+1}/{len(codes)}] {code}...", end=" ")
        result = supplement_stock(code)
        if result:
            print("✅")
        else:
            print("⏭️ (已有/跳过)")
        time.sleep(0.1)
    
    print("\n✅ 完成！")


if __name__ == "__main__":
    main()
