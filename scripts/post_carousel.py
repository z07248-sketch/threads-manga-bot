"""
Threads に漫画（カルーセル）を自動投稿するスクリプト。

queue/YYYY-MM-DD/ フォルダ（日本時間の今日）を探して、
  - 画像 01.jpg 〜 10.jpg（.jpg / .jpeg / .png、2〜20枚）
  - caption.txt（投稿文）
を Threads API でカルーセル投稿する。投稿できたら posted.txt を作る（二重投稿防止）。

必要な環境変数（GitHub の Secrets に登録）:
  THREADS_ACCESS_TOKEN  … Threads の長期アクセストークン
  THREADS_USER_ID       … Threads のユーザーID
GitHub Actions が自動で入れるもの:
  GITHUB_REPOSITORY, GITHUB_REF_NAME
"""

import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://graph.threads.net/v1.0"
JST = datetime.timezone(datetime.timedelta(hours=9))
IMAGE_EXT = (".jpg", ".jpeg", ".png")

# 投稿前チェックで止める言葉（薬機法・煽り対策）。必要に応じて追加してください。
NG_WORDS = [
    "治る", "治す", "完治", "シミが消える", "シワが消える", "痩せる", "若返る",
    "絶対", "必ず", "100%", "楽に稼げる", "誰でも稼げる", "即日高収入",
]


def log(msg):
    print(msg, flush=True)


def call(method, path, params):
    """Threads API を呼ぶ。エラーなら内容を表示して止まる。"""
    url = f"{API}/{path}"
    data = urllib.parse.urlencode(params).encode()
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}")
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return json.loads(res.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        # トークンがログに出ないように伏せる
        body = body.replace(params.get("access_token", "") or "§", "***")
        sys.exit(f"Threads API エラー ({e.code}) {path}: {body}")


def wait_until_ready(container_id, token, label):
    """コンテナの準備ができるまで待つ（最大約3分）。"""
    for _ in range(36):
        res = call("GET", container_id, {"fields": "status,error_message", "access_token": token})
        status = res.get("status")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            sys.exit(f"{label} の準備に失敗しました: {res}")
        time.sleep(5)
    sys.exit(f"{label} の準備がタイムアウトしました")


def check_caption(caption, image_count):
    problems = []
    if not caption.startswith("#PR"):
        problems.append("投稿文の先頭が「#PR」ではありません")
    if len(caption) > 500:
        problems.append(f"投稿文が500文字を超えています（{len(caption)}文字）")
    if len(re.findall(r"https?://", caption)) > 5:
        problems.append("リンクが5個を超えています")
    if caption.count("#") > 2:  # #PR ＋ ハッシュタグ1つまで
        problems.append("ハッシュタグが多すぎます（#PR以外は1つまで）")
    for w in NG_WORDS:
        if w in caption:
            problems.append(f"NGワード「{w}」が入っています")
    if not 2 <= image_count <= 20:
        problems.append(f"画像は2〜20枚にしてください（今は{image_count}枚）")
    return problems


def main():
    token = os.environ.get("THREADS_ACCESS_TOKEN")
    user_id = os.environ.get("THREADS_USER_ID")
    repo = os.environ.get("GITHUB_REPOSITORY")
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    if not (token and user_id and repo):
        sys.exit("THREADS_ACCESS_TOKEN / THREADS_USER_ID / GITHUB_REPOSITORY が設定されていません")

    day = os.environ.get("POST_DATE") or datetime.datetime.now(JST).strftime("%Y-%m-%d")
    folder = os.path.join("queue", day)
    if not os.path.isdir(folder):
        log(f"{folder} がないので、今日は投稿しません。")
        return
    if os.path.exists(os.path.join(folder, "posted.txt")):
        log(f"{folder} は投稿済みです。二重投稿しません。")
        return
    if os.path.exists(os.path.join(folder, "skip.txt")):
        log(f"{folder} に skip.txt があるので、今日は投稿しません。")
        return

    images = sorted(f for f in os.listdir(folder) if f.lower().endswith(IMAGE_EXT))
    caption_path = os.path.join(folder, "caption.txt")
    if not os.path.exists(caption_path):
        sys.exit(f"{caption_path} がありません")
    with open(caption_path, encoding="utf-8") as f:
        caption = f.read().strip()

    problems = check_caption(caption, len(images))
    if problems:
        sys.exit("投稿前チェックで止めました:\n- " + "\n- ".join(problems))

    base = f"https://raw.githubusercontent.com/{repo}/{branch}/{folder}"
    log(f"{day} の漫画（{len(images)}枚）を投稿します")

    # 1. 画像ごとにカルーセル用のコンテナを作る
    children = []
    for name in images:
        image_url = f"{base}/{urllib.parse.quote(name)}"
        res = call("POST", f"{user_id}/threads", {
            "media_type": "IMAGE",
            "image_url": image_url,
            "is_carousel_item": "true",
            "access_token": token,
        })
        children.append(res["id"])
        log(f"  画像を登録: {name}")
    for i, cid in enumerate(children, 1):
        wait_until_ready(cid, token, f"画像{i}")

    # 2. カルーセルのコンテナを作る
    res = call("POST", f"{user_id}/threads", {
        "media_type": "CAROUSEL",
        "children": ",".join(children),
        "text": caption,
        "access_token": token,
    })
    carousel_id = res["id"]
    wait_until_ready(carousel_id, token, "カルーセル")

    # 3. 公開する
    res = call("POST", f"{user_id}/threads_publish", {
        "creation_id": carousel_id,
        "access_token": token,
    })
    media_id = res.get("id")
    log(f"投稿しました。media id: {media_id}")

    with open(os.path.join(folder, "posted.txt"), "w", encoding="utf-8") as f:
        f.write(f"posted_at={datetime.datetime.now(JST).isoformat()}\nmedia_id={media_id}\n")


if __name__ == "__main__":
    main()
