"""Check real merchant information before requesting another payment review."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from site_disclosures import load_profile, missing_information

if __name__ == '__main__':
    missing = missing_information(load_profile())
    if missing:
        print('尚未完成補件，缺少：' + '、'.join(missing))
        raise SystemExit(1)
    print('公開資訊已填齊。請核對真實性、公開頁面與金流實際狀態後再提交藍新複審。')
