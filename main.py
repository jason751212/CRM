import os
from fastapi import FastAPI, Request, HTTPException
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import Configuration, ApiClient, MessagingApi, ReplyMessageRequest, TextMessage
from linebot.v3.webhooks import MessageEvent, TextMessageContent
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

@app.get("/")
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
    return "OK"

@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event):
    user_id = event.source.user_id
    user_text = event.message.text

    # 1. 將訊息寫入 Supabase
    if supabase:
        try:
            # 確保客戶名單 (contacts) 有此人（若你的系統有外鍵關聯才需要）
            supabase.table("contacts").upsert({
                "line_user_id": user_id,
                "status": "new"
            }, on_conflict="line_user_id").execute()

            # 寫入對話訊息 (messages) ※請確認欄位名稱是否與你的資料表一致
            supabase.table("messages").insert({
                "line_user_id": user_id,
                "sender": "user",
                "content": user_text
            }).execute()
            print(f"✅ 成功寫入 Supabase: {user_id} -> {user_text}")
        except Exception as e:
            print(f"❌ Supabase 寫入失敗: {e}")

    # 2. 回覆 LINE 訊息
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text=f"收到你的訊息：{user_text}")]
            )
        )
