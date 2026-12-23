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

@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event):
    user_id = event.source.user_id
    user_text = event.message.text
    msg_id = event.message.id

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)

        # 1. 取得客戶的 LINE 顯示名稱
        try:
            profile = line_bot_api.get_profile(user_id)
            display_name = profile.display_name
        except Exception:
            display_name = "LINE 客戶"

        # 2. 將客戶資料與訊息寫入 Supabase
        if supabase:
            try:
                # 寫入或更新客戶名單
                supabase.table("contacts").upsert({
                    "line_user_id": user_id,
                    "name": display_name,
                    "status": "new"
                }, on_conflict="line_user_id").execute()

                # 寫入對話訊息（完全對應你的 messages 資料表欄位）
                supabase.table("messages").insert({
                    "line_message_id": msg_id,
                    "line_user_id": user_id,
                    "sender_type": "user",
                    "message_text": user_text
                }).execute()
                print(f"✅ 成功寫入 Supabase: {display_name} -> {user_text}", flush=True)
            except Exception as e:
                print(f"❌ Supabase 寫入失敗: {e}", flush=True)

        # 3. 回覆 LINE 訊息
        line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text=f"收到你的訊息：{user_text}")]
            )
        )
