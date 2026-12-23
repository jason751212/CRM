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
    print(f"🔔 收到 Webhook 請求 | Body: {body.decode('utf-8')}", flush=True)
    try:
        handler.handle(body.decode("utf-8"), signature)
    except InvalidSignatureError:
        print("❌ 簽章驗證失敗 (LINE_CHANNEL_SECRET 可能錯誤)", flush=True)
        raise HTTPException(status_code=400, detail="Invalid signature")
    except Exception as e:
        print(f"❌ Webhook 處理發生例外錯誤: {e}", flush=True)
    return "OK"

@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event):
    user_id = event.source.user_id
    user_text = event.message.text
    print(f"📩 進入文字訊息處理: {user_text} | Supabase已連線: {bool(supabase)}", flush=True)

    # 1. 將訊息寫入 Supabase
    if supabase:
        try:
            # 確保客戶名單 (contacts) 有此人
            supabase.table("contacts").upsert({
                "line_user_id": user_id,
                "status": "new"
            }, on_conflict="line_user_id").execute()

            # 寫入對話訊息 (messages)
            supabase.table("messages").insert({
                "line_user_id": user_id,
                "sender": "user",
                "content": user_text
            }).execute()
            print(f"✅ 成功寫入 Supabase: {user_id} -> {user_text}", flush=True)
        except Exception as e:
            print(f"❌ Supabase 寫入失敗: {e}", flush=True)
    else:
        print("⚠️ 跳過寫入：請檢查 Render 的 SUPABASE_URL 與 SUPABASE_KEY 環境變數！", flush=True)

    # 2. 回覆 LINE 訊息
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text=f"收到你的訊息：{user_text}")]
            )
        )
