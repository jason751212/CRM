import os
from fastapi import FastAPI, Request, HTTPException
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import Configuration, ApiClient, MessagingApi
from linebot.v3.webhooks import MessageEvent, TextMessageContent, StickerMessageContent
from supabase import create_client, Client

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

