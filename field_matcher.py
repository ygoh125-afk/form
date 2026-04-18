FIELD_MAPPINGS = {
    "件名": [
        "件名", "タイトル", "subject", "題名", "ご用件",
        "お問い合わせ件名", "件名・ご用件", "件名／ご用件",
    ],
    "電話番号": [
        "電話番号", "tel", "電話", "phone", "お電話番号",
        "お電話", "電話（ハイフンなし）", "phone number",
    ],
    "姓名": [
        "お名前", "氏名", "名前", "フルネーム", "姓名",
        "ご氏名", "お客様名", "ご担当者名", "担当者名", "担当者",
    ],
    "姓名カタカナ": [
        "フリガナ", "ふりがな", "カタカナ", "お名前（カタカナ）",
        "お名前（フリガナ）", "氏名（カタカナ）", "氏名（フリガナ）",
        "よみがな", "ヨミガナ", "ruby",
    ],
    "姓名_姓": [
        "姓", "苗字", "last name", "family name", "お名前（姓）", "名字",
    ],
    "姓名_名": [
        "名", "first name", "given name", "お名前（名）",
    ],
    "メールアドレス": [
        "メールアドレス", "email", "e-mail", "メール", "mail",
        "メールアドレス（確認用）", "ご連絡先メール",
    ],
    "会社名": [
        "会社名", "企業名", "company", "法人名", "所属",
        "貴社名", "ご所属", "会社・組織名", "組織名", "団体名",
    ],
    "会社リンク": [
        "会社リンク", "会社url", "企業url", "website", "ホームページ",
        "url", "サイトurl", "web site", "homepage",
    ],
    "郵便番号": [
        "郵便番号", "postal code", "zip", "〒", "郵便",
    ],
    "本社住所": [
        "住所", "本社住所", "address", "所在地", "ご住所", "会社住所",
    ],
    "問い合わせ内容": [
        "お問い合わせ内容", "問い合わせ内容", "内容", "message", "本文",
        "ご質問", "ご相談内容", "お問い合わせ", "ご要望", "メッセージ",
        "お問合せ内容", "お問合わせ内容", "お問い合わせ詳細", "問い合わせ詳細",
        "詳細", "ご依頼内容", "お問合せ詳細",
    ],
}

CATEGORY_KEYWORDS = [
    "種別", "種類", "カテゴリ", "用件", "ご用件",
    "inquiry type", "category", "お問い合わせ種別",
]


def match_field(label: str):
    if not label:
        return None
    label_clean = (
        label.lower()
        .replace("（必須）", "").replace("*", "").replace("（任意）", "")
        .replace("(必須)", "").replace("(任意)", "").replace("【必須】", "")
        .replace("必須", "").replace("任意", "").replace("required", "")
        .strip()
    )
    for column, keywords in FIELD_MAPPINGS.items():
        for keyword in keywords:
            kw = keyword.lower()
            if kw in label_clean or label_clean in kw:
                return column
    return None
