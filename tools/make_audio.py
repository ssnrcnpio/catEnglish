"""產生小貓玉英文的錄音檔（edge-tts，預設美式女聲 Jenny）。

用法：
  python tools/make_audio.py                          # 補齊所有缺少的錄音
  python tools/make_audio.py --voice en-US-GuyNeural --force   # 全部重新產生

資料夾：每個題庫／單元一個資料夾
  audio/daily/<單元>/    情境練習各單元（morning、home、food、sport、travel、study）
  audio/daily/common/    日常英文的方塊單字、聽力、填充、打字文章
  audio/words/           單字卡點單一個字時念的字
  audio/g1/ ~ audio/g6/  國小一～六年級
  audio/g7/ ~ audio/g9/  國中一～三年級
同一個字在不同題庫都有時，各自的資料夾各放一份。

要錄的句子來自兩個地方：
  1. LESSON_IDS：index.html 裡 LESSONS（情境練習）的單元 id，直接從 index.html 讀。
  2. tools/audio_texts.json：各題庫（g1~g6 國小…）會念到的英文，
     包含題目、方塊單字、聽力、填充完整句、打字文章句子。
     題庫內容改了要重新匯出：在本機網頁的主控台執行 export_texts.js 的內容，
     把結果存成 audio_texts.json。

檔名規則要和 index.html 的 audioKey() 一致：
  小寫、非英數字換成 -、去掉頭尾的 -。
  "I get up early every morning." -> i-get-up-early-every-morning.mp3
產生後會更新 audio/manifest.js（網頁靠它知道哪些句子有錄音、放在哪個資料夾）。
"""
import argparse
import asyncio
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
AUDIO = ROOT / "audio"
TEXTS_JSON = ROOT / "tools" / "audio_texts.json"

# 情境練習中要錄音的單元（index.html 裡 LESSONS 的 id）
LESSON_IDS = ["morning", "home", "food", "sport", "travel", "study"]
# audio_texts.json 中要錄音的題庫（也是資料夾名稱）
#   daily/common：日常英文的方塊單字、聽力、填充、打字文章（情境題目已在 daily/<單元>）
#   words：單字卡點單一個字時念的字
BANK_IDS = ["g1", "g2", "g3", "g4", "g5", "g6", "g7", "g8", "g9", "daily/common", "words"]
# 檔名和實際要念的字不同時（網頁裡的 key 去掉了標點）
SAY_AS = {"oclock": "o'clock"}


def audio_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def lesson_texts(lesson_id: str) -> list[str]:
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    m = re.search(r"\{id:'" + re.escape(lesson_id) + r"'.*?(?=\n \{id:|\n\];)", html, re.S)
    if not m:
        raise SystemExit(f"找不到單元 {lesson_id}")
    return re.findall(r"\['[^']*','([^']+)'\]", m.group(0))


def all_texts() -> dict[tuple[str, str], str]:
    """回傳 {(資料夾, 檔名): 英文}。"""
    groups = {f"daily/{lid}": lesson_texts(lid) for lid in LESSON_IDS}
    banks = json.loads(TEXTS_JSON.read_text(encoding="utf-8"))
    groups.update({bid: banks.get(bid, []) for bid in BANK_IDS})
    lesson_keys = {audio_key(t) for lid in LESSON_IDS for t in groups[f"daily/{lid}"]}
    jobs = {}
    for folder, texts in groups.items():
        for t in texts:
            key = audio_key(t)
            if folder == "daily/common" and key in lesson_keys:
                continue  # 情境題目已經在 daily/<單元> 裡
            jobs.setdefault((folder, key), SAY_AS.get(key, t))  # 同資料夾同檔名只錄第一次出現的寫法
    return jobs


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="en-US-JennyNeural")
    ap.add_argument("--force", action="store_true", help="已存在的檔案也重新產生")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    import edge_tts

    jobs = [(f, k, t) for (f, k), t in all_texts().items()
            if args.force or not (AUDIO / f / f"{k}.mp3").exists()]
    print(f"需要產生 {len(jobs)} 個檔案")
    sem = asyncio.Semaphore(args.workers)
    failed = []
    done = 0

    async def one(folder, key, text):
        nonlocal done
        async with sem:
            path = AUDIO / folder / f"{key}.mp3"
            path.parent.mkdir(parents=True, exist_ok=True)
            for attempt in range(3):
                try:
                    tmp = path.with_suffix(".tmp")
                    await edge_tts.Communicate(text, args.voice).save(str(tmp))
                    tmp.replace(path)
                    break
                except Exception as e:  # 網路偶發錯誤，重試
                    if attempt == 2:
                        failed.append((text, repr(e)))
                    await asyncio.sleep(2)
            done += 1
            if done % 100 == 0:
                print(f"  {done}/{len(jobs)}")

    await asyncio.gather(*(one(f, k, t) for f, k, t in jobs))

    manifest = {}
    for p in sorted(AUDIO.rglob("*.mp3")):
        manifest.setdefault(p.parent.relative_to(AUDIO).as_posix(), []).append(p.stem)
    (AUDIO / "manifest.js").write_text(
        "// 由 tools/make_audio.py 產生，請勿手動修改。格式：{資料夾: [檔名...]}\n"
        f"window.RECORDED_AUDIO={json.dumps(manifest, ensure_ascii=False)};\n",
        encoding="utf-8",
    )
    for folder, keys in manifest.items():
        print(f"  {folder}: {len(keys)} 個")
    print(f"manifest.js：共 {sum(map(len, manifest.values()))} 個錄音檔")
    for text, err in failed:
        print("失敗：", text, err)


asyncio.run(main())
