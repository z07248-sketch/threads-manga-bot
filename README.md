# Threads 漫画 自動投稿（GitHub Actions）

毎日 **日本時間 20:27** に、`queue/今日の日付/` に入れた漫画（2〜20枚）と投稿文を、Threads にカルーセルで自動投稿します。
パソコンの電源は不要です。GitHub のサーバーが動かします（混雑時は数分〜十数分遅れることがあります）。

---

## 全体の流れ

```
あなた（週1回）: 漫画の画像と caption.txt を queue/日付/ に入れる
        ↓
GitHub Actions（毎日20:27）: 今日のフォルダを見つけて Threads に10枚で投稿
        ↓
投稿したら posted.txt を作る（同じ日に二重投稿しない）
```

---

## 準備（最初の1回だけ・1〜2時間）

### 1. GitHub のリポジトリを作る

1. https://github.com でアカウントを作る（無料）
2. 右上「＋」→「New repository」
3. 名前は `threads-manga-bot` など。**Public（公開）** を選ぶ
   - Threads に画像を渡すには、画像が誰でも開けるURLである必要があるため
   - 投稿前の漫画も見られる状態になるので、個人情報や未公開のものは入れない
4. 「Create repository」

### 2. このフォルダのファイルをアップする

リポジトリの画面で「Add file」→「Upload files」に、このフォルダの中身をドラッグして「Commit changes」。

```
threads-manga-bot/
├── .github/workflows/post-threads-manga.yml   ← 毎日の投稿
├── .github/workflows/refresh-token.yml        ← トークンの自動延長
├── scripts/post_carousel.py                   ← 投稿プログラム
├── queue/2026-12-20/                          ← 見本（中身を入れ替えて使う）
│   └── caption.txt
└── README.md
```

※ `.github` フォルダは、パソコンによっては隠しフォルダになって見えません。
見えない場合は「Add file」→「Create new file」で、ファイル名の欄に `.github/workflows/post-threads-manga.yml` と打って、中身を貼り付けてください（もう1つも同じ）。

### 3. 書き込みの許可を出す

リポジトリの「Settings」→「Actions」→「General」→ 一番下の「Workflow permissions」で
**「Read and write permissions」** を選んで「Save」。
（投稿済みの印 `posted.txt` を保存するのに必要）

### 4. Meta の開発者アプリを作る（Threads API）

1. https://developers.facebook.com にFacebookアカウントでログインし、開発者登録する
2. 「マイアプリ」→「アプリを作成」
3. ユースケースで **「Threads APIにアクセス」** を選ぶ
4. アプリの設定で、権限 **threads_basic** と **threads_content_publish** を追加
5. 「役割」→「Threadsテスター」に、投稿するアカウント **aki_l_i** を追加
6. Threadsアプリで「設定 → アカウント → ウェブサイトのアクセス許可 → 招待」を開いて、招待を承認
   - 自分のアカウントだけで使う（テスターとして使う）なら、Metaのアプリ審査は基本的に不要です
7. アプリのダッシュボードの「ユーザートークン生成ツール」で、aki_l_i のアクセストークンを発行する

### 5. 長期トークン（60日）とユーザーIDを取る

手順4で出たトークンは短期（1時間）なので、60日有効のものに交換します。
ブラウザのアドレス欄に次を入れて開きます（`アプリシークレット` は「アプリの設定 → ベーシック」にあります）。

```
https://graph.threads.net/access_token?grant_type=th_exchange_token&client_secret=アプリシークレット&access_token=短期トークン
```

表示された `"access_token":"..."` の中身が **長期トークン** です。

次に、ユーザーIDを確認します。

```
https://graph.threads.net/v1.0/me?fields=id,username&access_token=長期トークン
```

`"id":"..."` が **ユーザーID** です。`username` が `aki_l_i` になっているか確認してください。

> トークンは合鍵と同じです。チャット・LINE・スクショなどで人に見せないでください。

### 6. GitHub に秘密の値を登録する

リポジトリの「Settings」→「Secrets and variables」→「Actions」→「New repository secret」で、次の3つを登録します。

| Name | 中身 |
|---|---|
| `THREADS_ACCESS_TOKEN` | 手順5の長期トークン |
| `THREADS_USER_ID` | 手順5のユーザーID |
| `GH_PAT` | トークン自動延長用のGitHubトークン（下の手順） |

**GH_PAT の作り方**
GitHub右上のアイコン →「Settings」→「Developer settings」→「Personal access tokens」→「Fine-grained tokens」→「Generate new token」
- Repository access：このリポジトリだけ
- Permissions：**Secrets** を「Read and write」
- 有効期限は1年など。作ったトークンを `GH_PAT` に登録

### 7. テスト投稿

1. `queue/今日の日付/` に画像2枚以上と `caption.txt` を入れる
2. 「Actions」タブ →「Threads 漫画を自動投稿」→「Run workflow」→ 日付を入れて実行
3. 緑のチェックになれば成功。Threadsで投稿を確認

---

## 毎週やること（30分くらい）

1週間分のフォルダを作って、中身を入れるだけです。

```
queue/
├── 2026-12-20/
│   ├── 01.jpg 〜 10.jpg   ← 漫画のコマ。名前順に並ぶ（01, 02, …）
│   └── caption.txt        ← 投稿文
├── 2026-12-21/
│   └── …
```

**画像のルール**
- JPEG か PNG、1枚8MBまで（PNGは3MBまでが安全）
- 縦長 4:5 推奨
- 2〜20枚

**caption.txt のルール（守らないと自動で止まります）**
- 1行目が `#PR` で始まる
- 500文字以内
- ハッシュタグは #PR 以外に1つまで
- リンクは5個まで
- 「治る」「痩せる」「若返る」「絶対」「楽に稼げる」などのNGワードを入れない
  （NGワードは `scripts/post_carousel.py` の `NG_WORDS` で増やせます）

---

## 止めたいとき

- **その日だけ止める**：その日のフォルダに `skip.txt`（中身は空でOK）を入れる
- **全部止める**：「Actions」→「Threads 漫画を自動投稿」→ 右上「…」→「Disable workflow」
- **投稿時間を変える**：`post-threads-manga.yml` の `cron` を変える（UTC＝日本時間−9時間）
  - 例：日本時間 21:13 → `13 12 * * *`

---

## トークンの更新

- 長期トークンは60日で切れます。`refresh-token.yml` が毎月1日と15日に自動で延長します（`GH_PAT` が必要）
- もし「Actions」に赤いバツが出て「トークンが切れている」と表示されたら、手順4〜6をやり直してください

---

## うまくいかないとき

| 症状 | 原因と対処 |
|---|---|
| 「〜がないので、今日は投稿しません」 | 今日の日付のフォルダがない。名前が `YYYY-MM-DD` になっているか確認 |
| 「投稿前チェックで止めました」 | caption.txt のルール違反。表示された理由を直す |
| `Threads API エラー (190)` | トークン切れ。手順4〜6をやり直す |
| `Threads API エラー (400)` で画像のエラー | 画像の形式・サイズ違反、またはリポジトリが Private になっている |
| 投稿されたのに `posted.txt` が保存されない | 手順3の「Read and write permissions」を確認 |
| 60日以上何も更新していない | GitHubが自動実行を止めることがある。「Actions」から有効にし直す |
