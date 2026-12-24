import os
from fastapi import FastAPI, Request, HTTPException
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import Configuration, ApiClient, MessagingApi
from linebot.v3.webhooks import MessageEvent, TextMessageContent, StickerMessageContent
from supabase import create_client, Client
import uuid
from datetime import datetime, timezone, timedelta
from fastapi import Header, HTTPException
from linebot.v3.messaging import PushMessageRequest, TextMessage

app = FastAPI()

# 讀取環境變數
channel_secret = os.getenv("LINE_CHANNEL_SECRET", "")
channel_access_token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")
supabase_url = os.getenv("SUPABASE_URL", "")
supabase_key = os.getenv("SUPABASE_KEY", "")

configuration = Configuration(access_token=channel_access_token)
handler = WebhookHandler(channel_secret)
supabase: Client = create_client(supabase_url, supabase_key) if supabase_url and supabase_key else None

@app.api_route("/", methods=["GET", "HEAD"])
def health_check():
    return {"status": "ok"}

@app.post("/webhook")
async def webhook(request: Request):
    signature = request.headers.get("X-Line-Signature", "")
    body = await request.body()
    try:
        handler.handle(body.decode("utf-8"), signature)
    except InvalidSignatureError:
        raise HTTPException(status_code=400, detail="Invalid signature")
    except Exception as e:
        print(f"❌ Webhook 處理發生例外錯誤: {e}", flush=True)
    return "OK"

def save_message_to_db(line_bot_api, user_id: str, msg_id: str, content: str):
    if not supabase:
        return
    try:
        profile = line_bot_api.get_profile(user_id)
        display_name = profile.display_name
    except Exception:
        display_name = "LINE 客戶"

    try:
        existing = supabase.table("contacts").select("line_user_id").eq("line_user_id", user_id).execute().data
        if not existing:
            supabase.table("contacts").insert({
                "line_user_id": user_id,
                "name": display_name,
                "assigned_designer_id": None,
                "utm_source": "自然流量",
                "status": "初次洽談",
            }).execute()
        else:
            supabase.table("contacts").update({
                "name": display_name
            }).eq("line_user_id", user_id).execute()

        supabase.table("messages").insert({
            "line_message_id": msg_id,
            "line_user_id": user_id,
            "sender_type": "client",
            "message_text": content
        }).execute()
        print(f"✅ 成功寫入 Supabase: {display_name} -> {content}", flush=True)
    except Exception as e:
        print(f"❌ Supabase 寫入失敗: {e}", flush=True)

# 1. 處理純文字訊息（僅寫入資料庫，不發送機器人自動回覆）
@handler.add(MessageEvent, message=TextMessageContent)
def handle_text_message(event):
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        save_message_to_db(line_bot_api, event.source.user_id, event.message.id, event.message.text)

# 2. 處理貼圖訊息（僅寫入資料庫，不發送機器人自動回覆）
@handler.add(MessageEvent, message=StickerMessageContent)
def handle_sticker_message(event):
    sticker_id = event.message.sticker_id
    sticker_url = "https://" + "stickershop.line-scdn.net" + f"/stickershop/v1/sticker/{sticker_id}/android/sticker.png"

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        save_message_to_db(line_bot_api, event.source.user_id, event.message.id, sticker_url)

# 在 main.py 收到客戶訊息後呼叫此函式
def mark_contact_unread(supabase_client, line_user_id: str):
    """客戶傳來新訊息時，未讀數 +1 並更新最新訊息時間"""
# 在 main.py 收到客戶訊息、寫入 messages 資料表之後加入這段：
    try:
        res = supabase.table("contacts").select("unread_count").eq("line_user_id", user_id).execute()
        current_unread = (res.data[0].get("unread_count") or 0) if res.data else 0
        supabase.table("contacts").update({
            "unread_count": current_unread + 1,
            "last_message_at": "now()"
        }).eq("line_user_id", user_id).execute()
    except Exception as e:
        print(f"更新未讀狀態失敗: {e}", flush=True)


# --- 1. 定義關鍵字與自動貼標規則（可隨時擴充） ---
AUTO_TAG_RULES = {
    "北歐": "北歐風",
    "現代": "現代風",
    "侘寂": "侘寂風",
    "工業風": "工業風",
    "系統櫃": "系統櫃需求",
    "老屋": "老屋翻新",
    "中古屋": "老屋翻新",
    "新成屋": "新成屋裝潢",
    "預售": "預售屋客變",
    "商空": "商業空間",
    "店面": "商業空間"
}

def apply_auto_tags(supabase_client, line_user_id: str, message_text: str):
    """偵測訊息關鍵字並自動為客戶加上不重複標籤"""
    if not message_text:
        return

    matched_tags = set()
    for keyword, tag in AUTO_TAG_RULES.items():
        if keyword in message_text:
            matched_tags.add(tag)

    if not matched_tags:
        return

    try:
        # 查詢客戶現有標籤
        res = supabase_client.table("contacts").select("tags").eq("line_user_id", line_user_id).execute()
        if res.data:
            current_tags = set(res.data[0].get("tags") or [])
            updated_tags = list(current_tags.union(matched_tags))
            
            # 僅在有新增標籤時才更新資料庫
            if len(updated_tags) > len(current_tags):
                supabase_client.table("contacts").update({"tags": updated_tags}).eq("line_user_id", line_user_id).execute()
    except Exception as e:
        print(f"自動貼標失敗 ({line_user_id}): {e}")

# --- 2. 在 Webhook 處理文字訊息的區塊中呼叫 ---
# 當收到 event.message.text 時，寫入 messages 表之後加入：
# apply_auto_tags(supabase, user_id, text)

CRON_SECRET = os.getenv("CRON_SECRET", "amour_cron_2026")

@app.get("/cron/run-journeys")
async def run_automation_journeys(key: str = ""):
    """定時掃描符合條件的客戶並發送 LINE 自動化跟進訊息"""
    if key != CRON_SECRET:
        raise HTTPException(status_code=401, detail="Invalid Cron Key")

    now_utc = datetime.now(timezone.utc)
    sent_summary = []

    try:
        # 1. 讀取所有啟用中的自動化規則
        rules = supabase.table("automation_rules").select("*").eq("is_active", True).execute().data
        if not rules:
            return {"status": "ok", "message": "無啟用中的自動化規則"}

        # 2. 讀取已發送過日誌，建立快速查詢集合 (rule_id, line_user_id)
        logs = supabase.table("automation_logs").select("rule_id, line_user_id").execute().data
        sent_pairs = {(l["rule_id"], l["line_user_id"]) for l in logs}

        # 3. 讀取所有客戶與訊息紀錄
        contacts = supabase.table("contacts").select("*").execute().data
        messages = supabase.table("messages").select("line_user_id, sender_type").execute().data
        
        # 整理每位客戶是否曾經發過言
        clients_who_spoke = {m["line_user_id"] for m in messages if m.get("sender_type") in ("client", "user")}

        for rule in rules:
            rule_id = rule["id"]
            trigger = rule["trigger_type"]
            delay_hrs = rule["delay_hours"]
            target_status = rule["target_status"]
            template = rule["message_template"]

            for c in contacts:
                uid = c["line_user_id"]
                if not uid.startswith("U") or (rule_id, uid) in sent_pairs:
                    continue  # 跳過測試帳號與已發送過的客戶

                # 條件 A：新客加入超過 N 小時，且從未發過任何訊息
                if trigger == "no_message_after_join":
                    if uid in clients_who_spoke or c.get("status") != "初次洽談":
                        continue
                    created_dt = datetime.fromisoformat(c["created_at"].replace("Z", "+00:00"))
                    if now_utc - created_dt < timedelta(hours=delay_hrs):
                        continue

                # 條件 B：處於特定狀態（如報價討論），且距離最後互動已超過 N 小時
                elif trigger == "status_stagnant":
                    if c.get("status") != target_status:
                        continue
                    last_ts = c.get("last_message_at") or c.get("created_at")
                    last_dt = datetime.fromisoformat(last_ts.replace("Z", "+00:00"))
                    if now_utc - last_dt < timedelta(hours=delay_hrs):
                        continue

                # 符合條件！組合個人化話術並透過 LINE Push 發送
                personalized_msg = template.replace("{name}", c.get("name", "貴賓"))
                try:
                    line_bot_api.push_message(
                        PushMessageRequest(
                            to=uid,
                            messages=[TextMessage(text=personalized_msg)]
                        )
                    )
                    # 寫入防重複日誌
                    supabase.table("automation_logs").insert({
                        "rule_id": rule_id,
                        "line_user_id": uid
                    }).execute()

                    # 同步寫入對話紀錄，讓設計師在 C 區看得到系統發了這句話
                    supabase.table("messages").insert({
                        "line_message_id": f"auto_{uuid.uuid4().hex}",
                        "line_user_id": uid,
                        "sender_type": "staff",
                        "message_text": f"🤖 [自動跟進] {personalized_msg}"
                    }).execute()

                    sent_pairs.add((rule_id, uid))
                    sent_summary.append({"rule": rule["rule_name"], "client": c.get("name")})
                except Exception as push_err:
                    print(f"自動化推播失敗 ({uid}): {push_err}", flush=True)

        return {"status": "ok", "triggered_count": len(sent_summary), "details": sent_summary}

    except Exception as e:
        return {"status": "error", "detail": str(e)}

