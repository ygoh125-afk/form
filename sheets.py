import os
import gspread
from dotenv import load_dotenv

load_dotenv()

HEADER_MAP = {
    # URL
    "URL": "url",
    # 件名
    "件名": "件名",
    # 電話番号
    "電話番号": "電話番号",
    "Tel": "電話番号",
    # 姓名（フルネーム）
    "姓名（フルネーム）": "姓名",
    "姓名（フルネーム・カタカナ）": "姓名",
    "姓名": "姓名",
    "氏名": "姓名",
    "名前": "姓名",
    "お名前": "姓名",
    "フルネーム": "姓名",
    # 姓名（カタカナ）
    "姓名（カタカナ）": "姓名カタカナ",
    "フリガナ": "姓名カタカナ",
    "ふりがな": "姓名カタカナ",
    "カタカナ": "姓名カタカナ",
    # メールアドレス
    "メールアドレス": "メールアドレス",
    "メール": "メールアドレス",
    "Email": "メールアドレス",
    # 会社名
    "会社名": "会社名",
    "組織名": "会社名",
    "企業名": "会社名",
    "法人名": "会社名",
    # 会社リンク
    "会社リンク": "会社リンク",
    "会社URL": "会社リンク",
    "URL（会社）": "会社リンク",
    # 郵便番号
    "郵便番号": "郵便番号",
    # 本社住所
    "本社住所": "本社住所",
    "住所": "本社住所",
    # 問い合わせ内容
    "問い合わせ内容": "問い合わせ内容",
    "お問い合わせ内容": "問い合わせ内容",
}


def read_spreadsheet() -> list:
    client = gspread.oauth()
    sheet = client.open_by_key(os.environ["SPREADSHEET_ID"]).sheet1
    records = sheet.get_all_records()

    if records:
        print(f"  📋 スプレッドシートの列名: {list(records[0].keys())}")

    result = []
    for record in records:
        row = {}
        for sheet_header, internal_key in HEADER_MAP.items():
            if sheet_header in record:
                val = str(record[sheet_header]).strip()
                if val and internal_key not in row:
                    row[internal_key] = val
        if not row.get("url"):
            continue
        print(f"  📝 読み込んだデータ: {row}")
        result.append(row)

    return result
