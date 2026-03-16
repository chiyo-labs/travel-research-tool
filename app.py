import os
import json

import requests
from dotenv import load_dotenv
from flask import Flask, render_template, request

# .env から環境変数を読み込む
load_dotenv()

# 起動時にキー末尾4文字を確認
api_key_check = os.getenv("OPENAI_API_KEY")
print("ENV KEY LAST 4:", api_key_check[-4:] if api_key_check else None)

app = Flask(__name__)


def call_openai_api(prompt: str) -> dict:

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise RuntimeError("OPENAI_API_KEY が設定されていません")

    url = "https://api.openai.com/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    data = {
        "model": "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": "あなたは日本語の旅行プランナーです。必ずJSONのみで回答してください。"},
            {"role": "user", "content": prompt}
        ]
    }

    response = requests.post(url, headers=headers, json=data)

    print("STATUS:", response.status_code)
    print("BODY:", response.text)

    if response.status_code != 200:
        raise RuntimeError(f"OpenAI API エラー: {response.text}")

    res_json = response.json()

    content = res_json["choices"][0]["message"]["content"]

    return json.loads(content)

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

    prompt = f"""
以下の条件で、日本語の旅行前リサーチ結果を作ってください。

- 拠点の種類: {base_type}
- 拠点となる場所: {base_place}
- 旅行タイプ: {trip_type}
- 初日の行動開始時間: {start_time}
- 年齢層: {age_group}
- テーマ: {theme}

出力は必ず次の JSON 形式のみで返してください。余計なテキストは入れないでください。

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
    return render_template("index.html")


@app.route("/result", methods=["POST"])
def result():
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
        error_message = str(e)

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
    app.run(debug=True, use_reloader=False)