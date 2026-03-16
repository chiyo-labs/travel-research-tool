import os
import json

import requests
from dotenv import load_dotenv
from flask import Flask, render_template, request


# .env から環境変数を読み込む
load_dotenv()

app = Flask(__name__)


def call_openai_api(prompt: str) -> dict:
    """
    OpenAI API を呼び出して、JSON 形式の旅行プラン情報を取得する関数。
    シンプルな実装にして、エラー時はわかりやすい例外を投げる。
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY が設定されていません。.env を確認してください。")

    url = "https://api.openai.com/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    # モデル名は必要に応じて変更してください
    model = "gpt-4.1-mini"

    data = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "あなたは旅行前の情報整理を手伝う日本語の旅行プランナーです。"
                    "指定された条件に基づき、旅行プランと候補スポットを日本語で考え、"
                    "指示された JSON 形式のみを返してください。"
                    "JSON 以外のテキストは一切出力しないでください。"
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        "temperature": 0.7,
    }

    try:
        response = requests.post(url, headers=headers, json=data, timeout=30)
    except requests.RequestException as e:
        raise RuntimeError(f"OpenAI API への接続に失敗しました: {e}") from e

    if response.status_code != 200:
        raise RuntimeError(f"OpenAI API エラーが発生しました (HTTP {response.status_code})")

    try:
        res_json = response.json()
    except json.JSONDecodeError as e:
        raise RuntimeError("OpenAI API から不正なレスポンスが返されました。") from e

    try:
        content = res_json["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as e:
        raise RuntimeError("OpenAI API のレスポンス形式が想定と異なります。") from e

    # モデルから返ってきた content は JSON 文字列の想定
    try:
        return json.loads(content)
    except json.JSONDecodeError as e:
        raise RuntimeError("AI からの出力を JSON として読み取れませんでした。プロンプト設定を確認してください。") from e


def build_prompt(form_data: dict) -> str:
    """
    フォームから受け取ったデータをもとに、OpenAI に渡すプロンプトを組み立てる。
    """
    base_type = form_data.get("base_type", "")
    base_place = form_data.get("base_place", "")
    trip_type = form_data.get("trip_type", "")
    start_time = form_data.get("start_time", "")
    age_group = form_data.get("age_group", "")
    theme = form_data.get("theme", "")

    # モデルに渡す条件説明（日本語）
    # 出力形式の JSON 仕様も明示する
    prompt = f"""
以下の条件で、日本語の旅行前リサーチ結果を作ってください。

- 拠点の種類: {base_type}
- 拠点となる場所: {base_place}
- 旅行タイプ: {trip_type}
- 初日の行動開始時間: {start_time}
- 年齢層: {age_group}
- テーマ: {theme}

出力は必ず次のような JSON 形式のみで返してください。余計なテキストは入れないでください。

{{
  "plan": [
    {{"day": "1日目", "time": "10:00", "category": "観光", "place": "場所名", "reason": "短い理由"}}
  ],
  "food": [
    {{"name": "店名", "reason": "理由"}}
  ],
  "cafe": [
    {{"name": "店名", "reason": "理由"}}
  ],
  "sightseeing": [
    {{"name": "スポット名", "reason": "理由"}}
  ],
  "stay": [
    {{"name": "ホテル名", "reason": "理由"}}
  ]
}}

条件:
- 旅行タイプが「日帰り」の場合、"plan" にはその日の時間順の行動を 4 件前後含めてください。
- 「1泊2日」「2泊3日」の場合、"day" フィールドで「1日目」「2日目」「3日目」のように分けてください。
- "plan" の各要素には、「day」「time」「category」「place」「reason」を必ず入れてください。
- "food", "cafe", "sightseeing", "stay" にはそれぞれ 3 件程度ずつ候補を含めてください。
- 理由はすべて日本語で、短くわかりやすく書いてください。
"""
    return prompt.strip()


@app.route("/", methods=["GET"])
def index():
    """入力フォーム画面を表示するビュー。"""
    return render_template("index.html")


@app.route("/result", methods=["POST"])
def result():
    """
    フォーム送信後の結果画面。
    OpenAI API を呼び出し、取得した JSON をテンプレートに渡す。
    """
    form_data = {
        "base_type": request.form.get("base_type", ""),
        "base_place": request.form.get("base_place", ""),
        "trip_type": request.form.get("trip_type", ""),
        "start_time": request.form.get("start_time", ""),
        "age_group": request.form.get("age_group", ""),
        "theme": request.form.get("theme", ""),
    }

    prompt = build_prompt(form_data)

    error_message = None
    ai_result = {
        "plan": [],
        "food": [],
        "cafe": [],
        "sightseeing": [],
        "stay": [],
    }

    try:
        ai_result = call_openai_api(prompt)
    except RuntimeError as e:
        # ユーザーにわかりやすい日本語メッセージを表示
        error_message = str(e)

    # 必要なキーがなければ空リストにしておく（テンプレート側で扱いやすくする）
    plan = ai_result.get("plan", [])
    food = ai_result.get("food", [])
    cafe = ai_result.get("cafe", [])
    sightseeing = ai_result.get("sightseeing", [])
    stay = ai_result.get("stay", [])

    return render_template(
        "result.html",
        form_data=form_data,
        plan=plan,
        food=food,
        cafe=cafe,
        sightseeing=sightseeing,
        stay=stay,
        error_message=error_message,
    )


if __name__ == "__main__":
    # 開発用サーバーの起動設定
    app.run(debug=True, use_reloader=False)

