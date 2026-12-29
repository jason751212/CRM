import os
import re
import uuid
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, Request, HTTPException
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from supabase import create_client, Client
from linebot.v3.messaging import (
    Configuration, ApiClient, MessagingApi, MessagingApiBlob, PushMessageRequest, TextMessage
)
from linebot.v3.webhooks import (
    MessageEvent, TextMessageContent, StickerMessageContent, ImageMessageContent, FileMessageContent, FollowEvent
)

app = FastAPI()

TW_TZ = timezone(timedelta(hours=8))

# 讀取環境變數
channel_secret = os.getenv("LINE_CHANNEL_SECRET", "")
channel_access_token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")
supabase_url = os.getenv("SUPABASE_URL", "")
supabase_key = os.getenv("SUPABASE_KEY", "")
CRON_SECRET = os.getenv("CRON_SECRET", "amour_cron_2026")

configuration = Configuration(access_token=channel_access_token)
handler = WebhookHandler(channel_secret)
supabase: Client = create_client(supabase_url, supabase_key) if supabase_url and supabase_key else None

# --- 定義關鍵字與自動貼標規則 ---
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


def mark_contact_unread(line_user_id: str):
    """客戶傳來新訊息時，未讀數 +1 並更新最新訊息時間"""
    if not supabase:
        return
    try:
        res = supabase.table("contacts").select("unread_count").eq("line_user_id", line_user_id).execute()
        current_unread = (res.data[0].get("unread_count") or 0) if res.data else 0
        supabase.table("contacts").update({
            "unread_count": current_unread + 1,
            "last_message_at": "now()"
        }).eq("line_user_id", line_user_id).execute()
    except Exception as e:
        print(f"❌ 更新未讀狀態失敗 ({line_user_id}): {e}", flush=True)


def apply_auto_tags(line_user_id: str, message_text: str):
    """偵測訊息關鍵字並自動為客戶加上不重複標籤"""
    if not supabase or not message_text:
        return

    matched_tags = {tag for keyword, tag in AUTO_TAG_RULES.items() if keyword in message_text}
    if not matched_tags:
        return

    try:
        res = supabase.table("contacts").select("tags").eq("line_user_id", line_user_id).execute()
        if res.data:
            current_tags = set(res.data[0].get("tags") or [])
            updated_tags = list(current_tags.union(matched_tags))
            if len(updated_tags) > len(current_tags):
                supabase.table("contacts").update({"tags": updated_tags}).eq("line_user_id", line_user_id).execute()
                print(f"🏷️ 自動貼標成功 ({line_user_id}): {updated_tags}", flush=True)
    except Exception as e:
        print(f"❌ 自動貼標失敗 ({line_user_id}): {e}", flush=True)


def ensure_contact_exists(line_bot_api, user_id: str):
    """確保客戶已建檔（支援加好友與傳訊息時自動建立）"""
    if not supabase:
        return "LINE 客戶"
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
                "unread_count": 0
            }).execute()
        else:
            supabase.table("contacts").update({
                "name": display_name
            }).eq("line_user_id", user_id).execute()
    except Exception as e:
        print(f"❌ 客戶建檔/更新失敗 ({user_id}): {e}", flush=True)

    return display_name


def save_message_to_db(line_bot_api, user_id: str, msg_id: str, content: str, is_text: bool = True):
    if not supabase:
        return
    display_name = ensure_contact_exists(line_bot_api, user_id)

    try:
        supabase.table("messages").insert({
            "line_message_id": msg_id,
            "line_user_id": user_id,
            "sender_type": "client",
            "message_text": content
        }).execute()

        mark_contact_unread(user_id)

        if is_text:
            apply_auto_tags(user_id, content)

        print(f"✅ 成功寫入 Supabase: {display_name} -> {content}", flush=True)
    except Exception as e:
        print(f"❌ Supabase 寫入失敗: {e}", flush=True)


# 0. 處理「加入好友 / 解除封鎖」事件
@handler.add(FollowEvent)
def handle_follow(event):
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        ensure_contact_exists(line_bot_api, event.source.user_id)
        print(f"👋 新客加入好友已建檔: {event.source.user_id}", flush=True)


# 處理 QR code 客源分流
def parse_and_apply_tracking(line_user_id: str, raw_text: str) -> str:
    pattern = r"^【來源：([^】#]+)(?:\s*#([^】]+))?】\s*"
    match = re.match(pattern, raw_text.strip())
    if not match:
        return raw_text

    utm_source = match.group(1).strip()
    auto_tag = match.group(2).strip() if match.group(2) else ""
    clean_text = re.sub(pattern, "", raw_text.strip()) or f"（透過 {utm_source} 活動進線）"

    existing = supabase.table("contacts").select("utm_source, tags").eq("line_user_id", line_user_id).execute()
    if existing.data:
        record = existing.data[0]
        current_tags = record.get("tags") or []
        if auto_tag and auto_tag not in current_tags:
            current_tags.append(auto_tag)

        update_payload = {
            "utm_source": utm_source,
            "tags": current_tags
        }
        supabase.table("contacts").update(update_payload).eq("line_user_id", line_user_id).execute()

    return clean_text


# 1. 處理純文字訊息
@handler.add(MessageEvent, message=TextMessageContent)
def handle_text_message(event):
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        clean_text = parse_and_apply_tracking(event.source.user_id, event.message.text)
        save_message_to_db(line_bot_api, event.source.user_id, event.message.id, clean_text, is_text=True)
        parse_and_apply_tracking(event.source.user_id, event.message.text)


# 2. 處理貼圖訊息
@handler.add(MessageEvent, message=StickerMessageContent)
def handle_sticker_message(event):
    sticker_id = event.message.sticker_id
    sticker_url = "https://" + "stickershop.line-scdn.net" + f"/stickershop/v1/sticker/{sticker_id}/android/sticker.png"

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        save_message_to_db(line_bot_api, event.source.user_id, event.message.id, sticker_url, is_text=False)


# 2.5 處理客戶傳來的圖片訊息
@handler.add(MessageEvent, message=ImageMessageContent)
def handle_image_message(event):
    user_id = event.source.user_id
    msg_id = event.message.id

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        line_blob_api = MessagingApiBlob(api_client)

        try:
            img_bytes = line_blob_api.get_message_content(message_id=msg_id)
            file_path = f"client_{user_id}/{uuid.uuid4().hex}.jpg"
            supabase.storage.from_("crm_files").upload(
                path=file_path,
                file=img_bytes,
                file_options={"content-type": "image/jpeg"}
            )
            public_url = supabase.storage.from_("crm_files").get_public_url(file_path)
            save_message_to_db(line_bot_api, user_id, msg_id, f"[IMG_URL]{public_url}", is_text=False)
            print(f"🖼️ 成功接收客戶圖片並轉存雲端: {public_url}", flush=True)
        except Exception as e:
            print(f"❌ 接收客戶圖片失敗 ({user_id}): {e}", flush=True)
            save_message_to_db(line_bot_api, user_id, msg_id, "[客戶傳送了一張圖片，但讀取失敗]", is_text=False)


# 2.6 處理客戶傳來的檔案訊息
@handler.add(MessageEvent, message=FileMessageContent)
def handle_file_message(event):
    user_id = event.source.user_id
    msg_id = event.message.id
    orig_filename = getattr(event.message, "file_name", "客戶上傳檔案.pdf")

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        line_blob_api = MessagingApiBlob(api_client)

        try:
            file_bytes = line_blob_api.get_message_content(message_id=msg_id)
            ext = orig_filename.split(".")[-1].lower() if "." in orig_filename else "pdf"
            file_path = f"client_{user_id}/{uuid.uuid4().hex}.{ext}"
            content_type = "application/pdf" if ext == "pdf" else "application/octet-stream"

            supabase.storage.from_("crm_files").upload(
                path=file_path,
                file=file_bytes,
                file_options={"content-type": content_type}
            )
            public_url = supabase.storage.from_("crm_files").get_public_url(file_path)
            db_record = f"[PDF_URL]{orig_filename}|{public_url}"
            save_message_to_db(line_bot_api, user_id, msg_id, db_record, is_text=False)
            print(f"📄 成功接收客戶檔案並轉存雲端: {orig_filename} -> {public_url}", flush=True)
        except Exception as e:
            print(f"❌ 接收客戶檔案失敗 ({user_id}): {e}", flush=True)
            save_message_to_db(line_bot_api, user_id, msg_id, f"[客戶傳送了檔案：{orig_filename}，但讀取失敗]", is_text=False)


# 3. 定時自動化旅程與明日預約提醒掃描端點
@app.get("/cron/run-journeys")
async def run_automation_journeys(key: str = ""):
    """定時掃描符合條件的客戶與明日預約行程，並發送 LINE 自動化跟進／提醒訊息"""
    if key != CRON_SECRET:
        raise HTTPException(status_code=401, detail="Invalid Cron Key")
    if not supabase:
        raise HTTPException(status_code=500, detail="Supabase not configured")
    now_utc = datetime.now(timezone.utc)
    sent_summary = []
    try:
        rules = supabase.table("automation_rules").select("*").eq("is_active", True).execute().data or []
        if not rules:
            return {"status": "ok", "triggered_count": 0, "message": "無啟用中的自動化規則"}
        logs = supabase.table("automation_logs").select("rule_id, line_user_id").execute().data or []
        sent_pairs = {(l["rule_id"], l["line_user_id"]) for l in logs}
        contacts = supabase.table("contacts").select("*").execute().data or []
        messages = supabase.table("messages").select("line_user_id, sender_type").execute().data or []
        clients_who_spoke = {m["line_user_id"] for m in messages if m.get("sender_type") in ("client", "user")}
        with ApiClient(configuration) as api_client:
            line_bot_api = MessagingApi(api_client)
            for rule in rules:
                rule_id = rule["id"]
                trigger = rule["trigger_type"]
                delay_hrs = rule["delay_hours"]
                target_status = rule["target_status"]
                template = rule["message_template"]

                # ================= 分支 A：明日預約前一天自動提醒 =================
                if trigger == "appointment_reminder":
                    now_tw = datetime.now(TW_TZ)
                    tomorrow_start_tw = (now_tw + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
                    tomorrow_end_tw = tomorrow_start_tw + timedelta(days=1)
                    # 轉為標準 UTC Z 格式，避免 +08:00 的加號在 URL 查詢參數中被誤判為空白
                    start_utc_str = tomorrow_start_tw.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    end_utc_str = tomorrow_end_tw.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    appts = (
                        supabase.table("appointments")
                        .select("*")
                        .eq("status", "已預約")
                        .eq("reminder_sent", False)
                        .gte("start_time", start_utc_str)
                        .lt("start_time", end_utc_str)
                        .execute()
                        .data
                        or []
                    )
                    users_data = supabase.table("users").select("id, name").execute().data or []
                    user_name_map = {str(u["id"]): u["name"] for u in users_data}
                    for appt in appts:
                        uid = str(appt.get("line_user_id") or "").strip()
                        if not uid.startswith("U"):
                            continue
                        dt_tw = datetime.fromisoformat(appt["start_time"]).astimezone(TW_TZ)
                        time_str = dt_tw.strftime("%m/%d %H:%M")
                        designer_name = user_name_map.get(str(appt.get("designer_id")), "專屬設計師")
                        location_str = appt.get("location_note") or "門市 / 原約定地點"
                        personalized_msg = (
                            template.replace("{name}", appt.get("client_name", "貴賓"))
                            .replace("{time}", time_str)
                            .replace("{item}", appt.get("service_item", "預約諮詢"))
                            .replace("{designer}", designer_name)
                            .replace("{location}", location_str)
                        )
                        try:
                            line_bot_api.push_message(
                                PushMessageRequest(
                                    to=uid,
                                    messages=[TextMessage(text=personalized_msg)]
                                )
                            )
                            supabase.table("appointments").update({"reminder_sent": True}).eq("id", appt["id"]).execute()
                            supabase.table("messages").insert({
                                "line_message_id": f"auto_appt_{appt['id']}",
                                "line_user_id": uid,
                                "sender_type": "staff",
                                "message_text": f"📅 [預約提醒] {personalized_msg}"
                            }).execute()
                            if (rule_id, uid) not in sent_pairs:
                                supabase.table("automation_logs").insert({
                                    "rule_id": rule_id,
                                    "line_user_id": uid
                                }).execute()
                                sent_pairs.add((rule_id, uid))
                            sent_summary.append({"rule": rule["rule_name"], "client": appt.get("client_name")})
                        except Exception as push_err:
                            print(f"❌ 預約提醒推播失敗 ({uid}): {push_err}", flush=True)
                            continue

                # ================= 分支 B：一般階段自動化跟進劇本 =================
                for c in contacts:
                    uid = c["line_user_id"]
                    if not uid.startswith("U") or (rule_id, uid) in sent_pairs:
                        continue
                    if trigger == "no_message_after_join":
                        if uid in clients_who_spoke or c.get("status") != "初次洽談":
                            continue
                        created_dt = datetime.fromisoformat(c["created_at"].replace("Z", "+00:00"))
                        if now_utc - created_dt < timedelta(hours=delay_hrs):
                            continue
                    elif trigger == "status_stagnant":
                        if c.get("status") != target_status:
                            continue
                        last_ts = c.get("last_message_at") or c.get("created_at")
                        last_dt = datetime.fromisoformat(last_ts.replace("Z", "+00:00"))
                        if now_utc - last_dt < timedelta(hours=delay_hrs):
                            continue
                    else:
                        continue

                    personalized_msg = template.replace("{name}", c.get("name", "貴賓"))
                    try:
                        line_bot_api.push_message(
                            PushMessageRequest(
                                to=uid,
                                messages=[TextMessage(text=personalized_msg)]
                            )
                        )
                        supabase.table("automation_logs").insert({
                            "rule_id": rule_id,
                            "line_user_id": uid
                        }).execute()
                        supabase.table("messages").insert({
                            "line_message_id": f"auto_{uuid.uuid4().hex}",
                            "line_user_id": uid,
                            "sender_type": "staff",
                            "message_text": f"🤖 [自動跟進] {personalized_msg}"
                        }).execute()
                        sent_pairs.add((rule_id, uid))
                        sent_summary.append({"rule": rule["rule_name"], "client": c.get("name")})
                    except Exception as push_err:
                        print(f"❌ 自動化推播失敗 ({uid}): {push_err}", flush=True)

        return {"status": "ok", "triggered_count": len(sent_summary), "details": sent_summary}
    except Exception as e:
        return {"status": "error", "detail": str(e)}
