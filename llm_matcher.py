import json
import os
from google import genai

COLUMNS = [
    "件名", "電話番号", "姓名", "姓名カタカナ", "姓名_姓", "姓名_名",
    "メールアドレス", "会社名", "会社リンク", "郵便番号", "本社住所", "問い合わせ内容",
]

_client = None


def _get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def llm_match_fields(labels):
    if not labels:
        return {}

    columns_str = "\n".join(f"- {c}" for c in COLUMNS)
    labels_str = "\n".join(f"- {l}" for l in labels)

    prompt = f"""あなたはWebフォームの入力自動化システムです。
フォームのラベルをスプレッドシートの列名にマッピングしてください。

【スプレッドシートの列名一覧】
{columns_str}

【フォームのラベル一覧】
{labels_str}

各フォームラベルに対して、最も対応するスプレッドシートの列名を選んでください。
対応する列がない場合はnullとしてください。

注意事項：
- 「姓」「苗字」「last name」などは「姓名_姓」にマッピング
- 「名」「first name」などは「姓名_名」にマッピング
- 「お名前」「氏名」など姓名一体のものは「姓名」にマッピング
- 「フリガナ」「ふりがな」「カタカナ」などは「姓名カタカナ」にマッピング
- 確認用メールアドレス欄も「メールアドレス」にマッピング（同じ値を入力）

以下のJSON形式のみで回答してください（説明不要）：
{{"results": [{{"label": "ラベル名", "column": "列名またはnull"}}]}}"""

    client = _get_client()
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
    )
    text = response.text.strip()

    if "```" in text:
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]

    data = json.loads(text)
    result = {}
    for item in data["results"]:
        label = item["label"]
        column = item["column"]
        result[label] = None if column == "null" or not column else column

    return result
