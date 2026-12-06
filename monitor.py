"""
공개 텔레그램 채널 키워드 감시 스크립트
- t.me/s/<채널> 웹 미리보기를 읽어 새 메시지 중 키워드가 포함된 것을 찾아
  본인 봇으로 알림을 보냅니다.
- 마지막으로 확인한 메시지 번호는 state.json 에 저장합니다.
"""
import json
import os
import sys

import requests
from bs4 import BeautifulSoup

CHANNELS = [c.strip().lstrip("@") for c in os.environ["CHANNELS"].split(",") if c.strip()]
KEYWORDS = [k.strip() for k in os.environ["KEYWORDS"].split(",") if k.strip()]
BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
STATE_FILE = "state.json"
HEADERS = {"User-Agent": "Mozilla/5.0"}


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def fetch_messages(channel):
    """채널 웹 미리보기에서 (메시지번호, 본문, 링크) 목록을 가져옵니다."""
    r = requests.get(f"https://t.me/s/{channel}", headers=HEADERS, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out = []
    for msg in soup.select("div.tgme_widget_message[data-post]"):
        post = msg["data-post"]  # 예: "channelname/1234"
        try:
            msg_id = int(post.split("/")[-1])
        except ValueError:
            continue
        text_el = msg.select_one("div.tgme_widget_message_text")
        text = text_el.get_text("\n", strip=True) if text_el else ""
        out.append((msg_id, text, f"https://t.me/{post}"))
    return sorted(out)


def notify(text):
    requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={"chat_id": CHAT_ID, "text": text[:4000], "disable_web_page_preview": True},
        timeout=20,
    ).raise_for_status()


def main():
    state = load_state()
    errors = 0
    for ch in CHANNELS:
        try:
            msgs = fetch_messages(ch)
        except Exception as e:  # 한 채널 실패가 전체를 멈추지 않도록
            print(f"[{ch}] 읽기 실패: {e}", file=sys.stderr)
            errors += 1
            continue
        if not msgs:
            print(f"[{ch}] 메시지 없음 (비공개 채널이거나 미리보기가 꺼져 있을 수 있음)")
            continue

        last_seen = state.get(ch)
        if last_seen is None:
            # 첫 실행: 과거 메시지로 알림 폭탄이 오지 않도록 기준점만 기록
            state[ch] = msgs[-1][0]
            print(f"[{ch}] 첫 실행, 기준점 {state[ch]} 기록")
            continue

        for msg_id, text, link in msgs:
            if msg_id <= last_seen:
                continue
            hits = [k for k in KEYWORDS if k.lower() in text.lower()]
            if hits:
                notify(f"🔔 [{ch}] 키워드: {', '.join(hits)}\n\n{text}\n\n{link}")
                print(f"[{ch}] #{msg_id} 알림 전송 ({hits})")
            state[ch] = msg_id

    save_state(state)
    if errors == len(CHANNELS):
        sys.exit(1)


if __name__ == "__main__":
    main()
