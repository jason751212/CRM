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

        # 1. 未讀數 +1 並更新最新互動時間
        mark_contact_unread(user_id)

        # 2. 若為純文字訊息，執行關鍵字自動貼標
        if is_text:
            apply_auto_tags(user_id, content)

        print(f"✅ 成功寫入 Supabase: {display_name} -> {content}", flush=True)
    except Exception as e:
        print(f"❌ Supabase 寫入失敗: {e}", flush=True)


# 0. 處理「加入好友 / 解除封鎖」事件（確保未說話的新客也能進入自動化破冰名單）
@handler.add(FollowEvent)
def handle_follow(event):
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        ensure_contact_exists(line_bot_api, event.source.user_id)
        print(f"👋 新客加入好友已建檔: {event.source.user_id}", flush=True)
from datetime import datetime, timedelta, timezone
from linebot.v3.messaging import PushMessageRequest, TextMessage

# 處理預約提醒
def process_tomorrow_appointment_reminders():
    """掃描明天所有未提醒的預約，並透過 LINE 主動發送提醒給客戶"""
    now_tw = datetime.now(TW_TZ)
    tomorrow_start_tw = (now_tw + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow_end_tw = tomorrow_start_tw + timedelta(days=1)

    # 轉為 ISO 格式查詢 Supabase
    res = (
        supabase.table("appointments")
        .select("*, users(name)")
        .eq("status", "已預約")
        .eq("reminder_sent", False)
        .gte("start_time", tomorrow_start_tw.isoformat())
        .lt("start_time", tomorrow_end_tw.isoformat())
        .execute()
    )

    sent_count = 0
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        for appt in res.data or []:
            line_uid = appt.get("line_user_id")
            if not line_uid:
                continue  # 若為純手動輸入無綁定 LINE 的客戶則略過推播

            # 轉換為台灣時間顯示
            dt_tw = datetime.fromisoformat(appt["start_time"]).astimezone(TW_TZ)
            time_str = dt_tw.strftime("%m/%d (%a) %H:%M")
            designer_name = (appt.get("users") or {}).get("name", "專屬設計師")
            loc_info = f"\n📍 地點：{appt['location_note']}" if appt.get("location_note") else ""

            msg_text = (
                f"【愛沐家居｜預約貼心提醒】\n"
                f"{appt['client_name']} 您好！提醒您明天有一場預約行程：\n\n"
                f"🗓 時間：{time_str}\n"
                f"📋 項目：{appt['service_item']}\n"
                f"👤 負責人員：{designer_name}{loc_info}\n\n"
                f"期待與您見面！如需調整時間請直接回覆訊息與我們聯繫。"
            )

            try:
                line_bot_api.push_message(
                    PushMessageRequest(
                        to=line_uid,
                        messages=[TextMessage(text=msg_text)]
                    )
                )
                # 標記已發送，並同步寫入對話紀錄讓設計師在前台看得到
                supabase.table("appointments").update({"reminder_sent": True}).eq("id", appt["id"]).execute()
                supabase.table("messages").insert({
                    "line_message_id": f"sys_remind_{appt['id']}",
                    "line_user_id": line_uid,
                    "sender_type": "staff",
                    "message_text": f"[系統自動預約提醒]\n{msg_text}"
                }).execute()
                sent_count += 1
            except Exception as e:
                print(f"提醒發送失敗 ({appt['id']}): {e}")

    return {"status": "ok", "reminders_sent": sent_count}

def run_appointment_reminders_with_rule() -> int:
    """讀取 automation_rules 的預約提醒規則，掃描明日未提醒預約並發送 LINE 訊息"""
    # 1. 取得前台設定的預約提醒劇本
    rule_res = (
        supabase.table("automation_rules")
        .select("*")
        .eq("target_status", "APPOINTMENT_REMINDER")
        .limit(1)
        .execute()
    )
    if not rule_res.data:
        return 0

    rule = rule_res.data[0]
    if not rule.get("is_active"):
        return 0  # 若管理員在後台關閉開關則不執行

    rule_id = rule["id"]
    template = rule["message_template"]

    # 2. 計算台灣時間「明天 00:00 ~ 23:59」區間
    now_tw = datetime.now(TW_TZ)
    tomorrow_start = (now_tw + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow_end = tomorrow_start + timedelta(days=1)

    appts_res = (
        supabase.table("appointments")
        .select("*, users(name)")
        .eq("status", "已預約")
        .eq("reminder_sent", False)
        .gte("start_time", tomorrow_start.isoformat())
        .lt("start_time", tomorrow_end.isoformat())
        .execute()
    )

    sent_count = 0
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        for appt in appts_res.data or []:
            line_uid = appt.get("line_user_id")
            if not line_uid:
                continue

            dt_tw = datetime.fromisoformat(appt["start_time"]).astimezone(TW_TZ)
            time_str = dt_tw.strftime("%m/%d %H:%M")
            designer_name = (appt.get("users") or {}).get("name", "專屬設計師")
            location_str = appt.get("location_note") or "門市 / 原約定地點"

            # 套用前台可自訂的話術模板
            msg_text = (
                template.replace("{name}", appt.get("client_name", "貴賓"))
                .replace("{time}", time_str)
                .replace("{item}", appt.get("service_item", "預約諮詢"))
                .replace("{designer}", designer_name)
                .replace("{location}", location_str)
            )

            try:
                line_bot_api.push_message(
                    PushMessageRequest(
                        to=line_uid,
                        messages=[TextMessage(text=msg_text)]
                    )
                )
                # 1. 標記該筆預約已提醒
                supabase.table("appointments").update({"reminder_sent": True}).eq("id", appt["id"]).execute()

                # 2. 寫入 messages 對話紀錄（讓設計師在 C 區看得到系統已發送提醒）
                supabase.table("messages").insert({
                    "line_message_id": f"sys_appt_{appt['id']}",
                    "line_user_id": line_uid,
                    "sender_type": "staff",
                    "message_text": msg_text
                }).execute()

                # 3. 寫入 automation_logs 統計發送次數（使用 upsert 避免同一客戶多次預約時雙鍵衝突）
                supabase.table("automation_logs").upsert(
                    {"rule_id": rule_id, "line_user_id": line_uid},
                    on_conflict="rule_id,line_user_id"
                ).execute()

                sent_count += 1
            except Exception as e:
                print(f"預約提醒發送失敗 ({appt['id']}): {e}")

    return sent_count
#  處理QR code客源分流
def parse_and_apply_tracking(line_user_id: str, raw_text: str) -> str:
    """
    解析方案 A 導流預帶文字，例如：
    '【來源：FB廣告 #線上廣告客】您好！我從 Facebook 廣告看到愛沐家居...'
    """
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

        # DEMO 測試階段：每次掃新 QR Code 都直接更新 utm_source，方便重複測試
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
        # 1. 先解析出乾淨訊息（若為新客，此時 update 不會報錯；若為舊客則直接更新來源）
        clean_text = parse_and_apply_tracking(event.source.user_id, event.message.text)
        # 2. 寫入資料庫（確保新客戶的 contacts 紀錄已建立）
        save_message_to_db(line_bot_api, event.source.user_id, event.message.id, clean_text, is_text=True)
        # 3. 再次執行歸因更新（確保剛建檔的新客也能立刻寫入 utm_source 與 tags）
        parse_and_apply_tracking(event.source.user_id, event.message.text)

# 2. 處理貼圖訊息
@handler.add(MessageEvent, message=StickerMessageContent)
def handle_sticker_message(event):
    sticker_id = event.message.sticker_id
    sticker_url = "https://" + "stickershop.line-scdn.net" + f"/stickershop/v1/sticker/{sticker_id}/android/sticker.png"

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        save_message_to_db(line_bot_api, event.source.user_id, event.message.id, sticker_url, is_text=False)
        
# 2.5 處理客戶傳來的圖片訊息（下載原圖 ➔ 存入 Supabase Storage ➔ 寫入對話紀錄）
@handler.add(MessageEvent, message=ImageMessageContent)
def handle_image_message(event):
    user_id = event.source.user_id
    msg_id = event.message.id

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        line_blob_api = MessagingApiBlob(api_client)

        try:
            # 1. 向 LINE 伺服器下載客戶傳送的圖片二進位資料
            img_bytes = line_blob_api.get_message_content(message_id=msg_id)

            # 2. 上傳至 Supabase Storage 的 crm_files 儲存桶
            file_path = f"client_{user_id}/{uuid.uuid4().hex}.jpg"
            supabase.storage.from_("crm_files").upload(
                path=file_path,
                file=img_bytes,
                file_options={"content-type": "image/jpeg"}
            )
            public_url = supabase.storage.from_("crm_files").get_public_url(file_path)

            # 3. 寫入 messages 資料表（統一加上 [IMG_URL] 前綴）並累加未讀數
            save_message_to_db(line_bot_api, user_id, msg_id, f"[IMG_URL]{public_url}", is_text=False)
            print(f"🖼️ 成功接收客戶圖片並轉存雲端: {public_url}", flush=True)
        except Exception as e:
            print(f"❌ 接收客戶圖片失敗 ({user_id}): {e}", flush=True)
            save_message_to_db(line_bot_api, user_id, msg_id, "[客戶傳送了一張圖片，但讀取失敗]", is_text=False)
# 2.6 處理客戶傳來的檔案訊息（例如 PDF 報價單、CAD/設計文件）
@handler.add(MessageEvent, message=FileMessageContent)
def handle_file_message(event):
    user_id = event.source.user_id
    msg_id = event.message.id
    orig_filename = getattr(event.message, "file_name", "客戶上傳檔案.pdf")

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        line_blob_api = MessagingApiBlob(api_client)

        try:
            # 1. 向 LINE 伺服器下載客戶傳送的檔案二進位資料
            file_bytes = line_blob_api.get_message_content(message_id=msg_id)

            # 2. 取得副檔名並產生純英數字安全路徑（避免中文檔名上傳 Supabase Storage 報錯）
            ext = orig_filename.split(".")[-1].lower() if "." in orig_filename else "pdf"
            file_path = f"client_{user_id}/{uuid.uuid4().hex}.{ext}"
            content_type = "application/pdf" if ext == "pdf" else "application/octet-stream"

            supabase.storage.from_("crm_files").upload(
                path=file_path,
                file=file_bytes,
                file_options={"content-type": content_type}
            )
            public_url = supabase.storage.from_("crm_files").get_public_url(file_path)

            # 3. 寫入 messages 資料表（沿用 [PDF_URL]原始檔名|網址 格式）並觸發未讀紅點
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
    tw_tz = timezone(timedelta(hours=8))
    sent_summary = []

    try:
        rules = supabase.table("automation_rules").select("*").eq("is_active", True).execute().data
        if not rules:
            return {"status": "ok", "triggered_count": 0, "message": "無啟用中的自動化規則"}

        logs = supabase.table("automation_logs").select("rule_id, line_user_id").execute().data
        sent_pairs = {(l["rule_id"], l["line_user_id"]) for l in logs}

        contacts = supabase.table("contacts").select("*").execute().data
        messages = supabase.table("messages").select("line_user_id, sender_type").execute().data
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
                    now_tw = datetime.now(tw_tz)
                    tomorrow_start = (now_tw + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
                    tomorrow_end = tomorrow_start + timedelta(days=1)

                    # 改為直接查詢 appointments 與 users（避免 PostgREST 外鍵名稱不符導致查詢失敗）
                    appts = (
                        supabase.table("appointments")
                        .select("*")
                        .eq("status", "已預約")
                        .eq("reminder_sent", False)
                        .gte("start_time", tomorrow_start.isoformat())
                        .lt("start_time", tomorrow_end.isoformat())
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

                        dt_tw = datetime.fromisoformat(appt["start_time"]).astimezone(tw_tz)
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

                            supabase.table("automation_logs").upsert(
                                {"rule_id": rule_id, "line_user_id": uid},
                                on_conflict="rule_id,line_user_id"
                            ).execute()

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
                        continue  # 防呆：未知 trigger_type 不發送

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
