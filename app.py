import io
import os
import re
import json
import uuid
import random
import qrcode
import asyncio
import calendar
import mimetypes
import pandas as pd
import urllib.error
import urllib.parse
import urllib.request
import streamlit as st
from supabase import Client, create_client
from datetime import datetime, date, time, timedelta, timezone

TAIPEI_TZ = timezone(timedelta(hours=8))

st.set_page_config(
    layout="wide",
    page_title="Amour CRM 企業管理系統",
    page_icon="🏛️",
    initial_sidebar_state="expanded",  # 👈 改成 expanded，一進畫面側邊欄就直接打開
)
# ==========================================
# 🎨 企業級響應式視覺與行動端 UX 樣式表
# ==========================================
st.markdown("""
<style>
    /* 1. 全域字體與背景微漸層（溫潤北歐亞麻風） */
    html, body, [class*="css"] {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft JhengHei", sans-serif;
    }
    .stApp {
        background: linear-gradient(180deg, #F7F5F0 0%, #EFECE4 100%) !important;
    }
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 2rem !important;
        max-width: 1400px;
    }

    /* 2. 隱藏右上角 GitHub 與工具列、右下角浮水印，保留左側邊欄展開鈕 */
    [data-testid="stAppDeployButton"],
    [data-testid="stMainMenu"],
    [data-testid="stToolbarActions"] {
        display: none !important;
    }
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="collapsedControl"] {
        display: flex !important;
        visibility: visible !important;
    }
    .viewerBadge_container__r5tak,
    div[class*="viewerBadge"] {
        display: none !important;
    }

    /* 3. 品牌標題與卡片容器（白卡懸浮在暖色背景上，層次更立體） */
    h1 {
        color: #2C3531 !important;
        font-weight: 700 !important;
        letter-spacing: -0.5px;
        font-size: 1.75rem !important;
        margin-bottom: 0.2rem !important;
    }
    h2, h3, h4 {
        color: #3B4742 !important;
        font-weight: 600 !important;
    }
    /* 帶框容器（客戶列表與聊天室框）改為純白卡片＋柔和陰影 */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #FFFFFF !important;
        border: 1px solid #E5DFD3 !important;
        border-radius: 14px !important;
        box-shadow: 0 4px 14px rgba(44, 53, 49, 0.04) !important;
    }

    /* 4. 導覽切換器（Segmented Control）與按鈕質感升級 */
    .stButton > button {
        border-radius: 9px !important;
        min-height: 36px !important;
        font-weight: 500 !important;
        transition: all 0.18s ease !important;
    }
    /* C 區左側客戶清單按鈕 */
    div[data-testid="stVerticalBlockBorderWrapper"] .stButton > button,
    div[data-testid="stVerticalBlockBorderWrapper"] .stButton > button p {
        text-align: left !important;
        justify-content: flex-start !important;
        font-size: 13.5px !important;
        line-height: 1.45 !important;
        padding: 10px 14px !important;
        background-color: #d4973b !important;
        border: 1px solid #EAE4D7 !important;
        color: #2C3531 !important;
    }
    div[data-testid="stVerticalBlockBorderWrapper"] .stButton > button:hover {
        background-color: #F2EFE9 !important;
        border-color: #C7BEA9 !important;
    }
    /* 當前選中客戶：溫潤鼠尾草深綠卡片 */
    div[data-testid="stVerticalBlockBorderWrapper"] .stButton > button[kind="primary"],
    div[data-testid="stVerticalBlockBorderWrapper"] .stButton > button[kind="primary"] p {
        background-color: #4A6B5D !important;
        border-color: #4A6B5D !important;
        color: #FFFFFF !important;
        box-shadow: 0 2px 6px rgba(74, 107, 93, 0.25) !important;
    }

    /* 5. 聊天訊息氣泡層次與雙色區分（客戶 vs 客服） */
    [data-testid="stChatMessage"] {
        background-color: #FAF8F5 !important;
        border: 1px solid #EAE4D7 !important;
        border-radius: 14px !important;
        padding: 10px 14px !important;
        margin-bottom: 8px !important;
        box-shadow: 0 1px 3px rgba(0,0,0,0.02) !important;
    }
    /* 客服回覆氣泡（偶數/assistant 頭像列）帶淡鼠尾草綠底色，一眼區分雙方對話 */
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {
        background-color: #EDF3F0 !important;
        border-color: #D5E2DC !important;
    }
    [data-testid="stChatMessageContent"] p {
        font-size: 15px !important;
        line-height: 1.55 !important;
        color: #2C3531 !important;
        margin-bottom: 4px !important;
    }
    [data-testid="stChatMessageContent"] p:first-child {
        font-size: 12.5px !important;
        color: #6B7872 !important;
        font-weight: 600 !important;
        margin-bottom: 2px !important;
    }

    /* 6. 摺疊工具列與輸入框美化 */
    [data-testid="stExpander"] {
        background-color: #FFFFFF !important;
        border: 1px solid #E5DFD3 !important;
        border-radius: 12px !important;
    }

    /* 7. 手機版專屬適配 */
    @media (max-width: 768px) {
        .block-container {
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
            padding-top: 1rem !important;
        }
        input, textarea, select, [data-testid="stChatInput"] textarea {
            font-size: 16px !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            max-height: 480px !important;
        }
        [data-testid="stChatMessageContent"] p {
            font-size: 16px !important;
        }
    }
    /* 縮小區塊之間的垂直間距，讓聊天室、備忘錄與工具列更緊湊 */
    [data-testid="stVerticalBlock"] {
        gap: 0.55rem !important;
    }
</style>
""", unsafe_allow_html=True)

def fmt_taipei_time(ts: str, fmt: str = "%H:%M") -> str:
    """將 Supabase 回傳的 UTC 時間字串轉換為台灣時間 (UTC+8)"""
    if not ts:
        return ""
    try:
        # 解析 ISO 時間字串並轉換為 UTC+8
        dt_utc = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt_utc.tzinfo is None:
            dt_utc = dt_utc.replace(tzinfo=timezone.utc)
        dt_tw = dt_utc.astimezone(TAIPEI_TZ)
        return dt_tw.strftime(fmt)
    except Exception:
        return ts[11:16] if len(ts) >= 16 else ts

# 順便把原本 A 區進件總表的 fmt_time 也升級成台灣時間（顯示 月/日 時:分）
def fmt_time(ts) -> str:
    return fmt_taipei_time(ts, "%Y-%m-%d %H:%M")
# ==========================================
# 🏦 1. Supabase 連線初始化
# ==========================================

LINE_OA_ID = "@798pcbua"
try:
    SUPABASE_URL = st.secrets["SUPABASE_URL"]
    SUPABASE_KEY = st.secrets["SUPABASE_KEY"]
except Exception:
    SUPABASE_URL = "https://ircwnrndujzokezhkiyh.supabase.co"
    SUPABASE_KEY = "sb_publishable_hPrkBJqWGR-3xiU3LhbZrQ_tQLUCp1u"

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
try:
    LINE_ACCESS_TOKEN = st.secrets["LINE_CHANNEL_ACCESS_TOKEN"]
except Exception:
    LINE_ACCESS_TOKEN = ""
# ==========================================
# ⚙️ 2. 常數設定
# ==========================================
TENANTS = ["愛沐家居", "詩肯柚木"]
AD_SOURCES = [
    "FB_2026現代北歐風專案",
    "IG_工業風限時送丈量",
    "門市實體QR_Code",
    "自然流量",
]
STATUS_OPTIONS = ["初次洽談", "現場丈量", "報價討論", "已簽約成交", "暫緩追蹤"]
ADDR_MSG = "我們竹北旗艦店的地址是：新竹縣竹北市成功十五街XX號，歡迎預約參觀！"
BANK_MSG = "專用帳戶：玉山銀行 (808) 帳號：XXXX-XXXX-XXXX"
PHONE_MSG = "我們竹北旗艦店的服務專線是：(03) 658-XXXX，歡迎隨時來電洽詢！"
SAMPLE_STATS = [
    {"ad_source": "FB_2026現代北歐風專案", "case_status": "已簽約成交", "designer_name": "小華"},
    {"ad_source": "FB_2026現代北歐風專案", "case_status": "現場丈量", "designer_name": "小華"},
    {"ad_source": "IG_工業風限時送丈量", "case_status": "已簽約成交", "designer_name": "小美"},
    {"ad_source": "門市實體QR_Code", "case_status": "已簽約成交", "designer_name": "小華"},
    {"ad_source": "門市實體QR_Code", "case_status": "初次洽談", "designer_name": "小美"},
    {"ad_source": "自然流量", "case_status": "初次洽談", "designer_name": "小美"},
]
QUICK_STICKERS = [
    {"package_id": "446", "sticker_id": "1988"},  # 打招呼
    {"package_id": "446", "sticker_id": "1989"},  # 鞠躬感謝
    {"package_id": "446", "sticker_id": "1990"},  # OK 手勢
    {"package_id": "446", "sticker_id": "1991"},  # 開心比讚
    {"package_id": "446", "sticker_id": "1992"},  # 慶祝太棒了
    {"package_id": "446", "sticker_id": "1993"},  # 鼓掌喝采
    {"package_id": "446", "sticker_id": "1994"},  # 微笑點頭
    {"package_id": "446", "sticker_id": "1995"},  # 害羞臉紅
    {"package_id": "446", "sticker_id": "2001"},  # 思考中
    {"package_id": "789", "sticker_id": "10855"}, # 敬禮收到
    {"package_id": "789", "sticker_id": "10856"}, # 開心飛舞
    {"package_id": "789", "sticker_id": "10858"}, # 加油打氣
]

# ==========================================
# 🗄️ 3. 資料存取層
# ==========================================
def insert_message(line_message_id: str, line_user_id: str, sender_type: str, message_text: str) -> None:
    supabase.table("messages").insert({
        "line_message_id": line_message_id,
        "line_user_id": line_user_id,
        "sender_type": sender_type,
        "message_text": message_text,
    }).execute()

    # 👇 只要是客戶傳來的訊息（包含模擬測試），自動把該客戶設為未讀 +1 並更新時間
    if sender_type in ("client", "user"):
        res = supabase.table("contacts").select("unread_count").eq("line_user_id", line_user_id).execute()
        curr = (res.data[0].get("unread_count") or 0) if res.data else 0
        supabase.table("contacts").update({
            "unread_count": curr + 1,
            "last_message_at": "now()"
        }).eq("line_user_id", line_user_id).execute()


def fetch_contact_map() -> dict:
    try:
        rows = supabase.table("contacts").select("line_user_id, name").execute().data
        return {f"{c['name']} ({c['line_user_id']})": c["line_user_id"] for c in rows}
    except Exception:
        return {}


def fetch_designer_contacts(current_user: dict) -> list:
    # 改用 last_message_at 降冪排序，最新傳訊的客戶永遠在最上面
    base = supabase.table("v_designer_contacts").select("*").order("last_message_at", desc=True)
    if current_user["role"] in ("admin", "developer"):
        return base.limit(30).execute().data
    return base.eq("assigned_designer_id", current_user["id"]).limit(30).execute().data

def push_line_text_message(line_user_id: str, text: str) -> tuple[bool, str]:
    """呼叫 LINE Messaging API Push 接口，將客服訊息真正送到客戶手機"""
    print(f"🚀 準備推播給 {line_user_id}: {text}", flush=True)
    if not line_user_id.startswith("U"):
        return True, "模擬測試帳號（僅寫入資料庫）"
    if not LINE_ACCESS_TOKEN:
        print("❌ 缺少 LINE_CHANNEL_ACCESS_TOKEN", flush=True)
        return False, "尚未在 Secrets 設定 LINE_CHANNEL_ACCESS_TOKEN"

    url = "https://" + "api.line.me" + "/v2/bot/message/push"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LINE_ACCESS_TOKEN}",
    }
    payload = json.dumps({
        "to": line_user_id,
        "messages": [{"type": "text", "text": text}],
    }).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            print(f"✅ LINE Push 成功: {resp.status}", flush=True)
            return (resp.status == 200), "已同步發送至客戶 LINE"
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        print(f"❌ LINE API 拒絕 ({e.code}): {err_body}", flush=True)
        return False, f"LINE API 錯誤 ({e.code}): {err_body}"
    except Exception as e:
        print(f"❌ LINE 推播連線異常: {e}", flush=True)
        return False, f"LINE 推播失敗: {e}"
def push_line_sticker_message(line_user_id: str, package_id: str, sticker_id: str) -> tuple[bool, str]:
    """呼叫 LINE Messaging API Push 接口，傳送真正的 LINE 官方貼圖給客戶"""
    if not line_user_id.startswith("U"):
        return True, "模擬測試帳號（貼圖已寫入資料庫）"
    if not LINE_ACCESS_TOKEN:
        return False, "尚未在 Secrets 設定 LINE_CHANNEL_ACCESS_TOKEN"

    url = "https://" + "api.line.me" + "/v2/bot/message/push"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LINE_ACCESS_TOKEN}",
    }
    payload = json.dumps({
        "to": line_user_id,
        "messages": [{
            "type": "sticker",
            "packageId": str(package_id),
            "stickerId": str(sticker_id)
        }],
    }).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return (resp.status == 200), "已發送 LINE 貼圖給客戶"
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return False, f"LINE 貼圖發送失敗 ({e.code}): {err_body}"
    except Exception as e:
        return False, f"LINE 推播連線異常: {e}"

import mimetypes

def upload_file_to_supabase(uploaded_file, line_user_id: str) -> tuple[bool, str]:
    """將 Streamlit 上傳的圖片或 PDF 存入 Supabase Storage，並回傳公開網址"""
    try:
        file_bytes = uploaded_file.getvalue()
        # 取得副檔名並產生純英數字安全檔名（避免中文檔名在 LINE API 發生編碼錯誤）
        ext = uploaded_file.name.split(".")[-1].lower() if "." in uploaded_file.name else "bin"
        safe_filename = f"{line_user_id}/{uuid.uuid4().hex}.{ext}"
        content_type = uploaded_file.type or mimetypes.guess_type(uploaded_file.name)[0] or "application/octet-stream"

        # 上傳至 Supabase Storage 的 crm_files 儲存桶
        supabase.storage.from_("crm_files").upload(
            path=safe_filename,
            file=file_bytes,
            file_options={"content-type": content_type}
        )

        # 取得公開讀取網址
        public_url = supabase.storage.from_("crm_files").get_public_url(safe_filename)
        return True, public_url
    except Exception as e:
        return False, f"雲端檔案上傳失敗: {e}"


def push_line_media_message(line_user_id: str, file_url: str, original_filename: str, is_image: bool) -> tuple[bool, str]:
    """透過 LINE Messaging API 發送真實圖片（image）或 PDF 報價單下載通知"""
    if not line_user_id.startswith("U"):
        return True, "模擬測試帳號（檔案已存入雲端並寫入對話）"
    if not LINE_ACCESS_TOKEN:
        return False, "尚未在 Secrets 設定 LINE_CHANNEL_ACCESS_TOKEN"

    url = "https://" + "api.line.me" + "/v2/bot/message/push"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LINE_ACCESS_TOKEN}",
    }

    if is_image:
        # 圖片類型：客戶手機會直接收到 LINE 原生高清大圖氣泡
        messages_payload = [{
            "type": "image",
            "originalContentUrl": file_url,
            "previewImageUrl": file_url
        }]
    else:
        # PDF 文件類型：發送專業文件下載通知訊息（附帶可直接點擊開啟的雲端連結）
        messages_payload = [{
            "type": "text",
            "text": f"📄 【愛沐家居】空間規劃與報價文件已送達\n檔案名稱：{original_filename}\n點擊檢視或下載：\n{file_url}"
        }]

    payload = json.dumps({
        "to": line_user_id,
        "messages": messages_payload,
    }).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            return (resp.status == 200), ("高清圖片已送達客戶 LINE" if is_image else "PDF 文件連結已送達客戶 LINE")
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return False, f"LINE 檔案推播失敗 ({e.code}): {err_body}"
    except Exception as e:
        return False, f"LINE 推播連線異常: {e}"

# 1. 快取員工名單 60 秒（員工帳號不會每秒變動，不用每次點擊都重抓）
@st.cache_data(ttl=60, show_spinner=False)
def fetch_users_cached() -> list:
    return supabase.table("users").select("*").execute().data

# 2. 快取設計師客戶列表 5 秒（切換客戶時秒開，有更新動作時主動清快取）
@st.cache_data(ttl=5, show_spinner=False)
def fetch_designer_contacts_cached(user_id: str, role: str) -> list:
    base = supabase.table("v_designer_contacts").select("*").order("last_message_at", desc=True)
    if role in ("admin", "developer"):
        return base.limit(200).execute().data
    return base.eq("assigned_designer_id", user_id).limit(200).execute().data

def clear_contacts_cache():
    """在更新狀態、標籤、已讀、發送訊息後呼叫，確保資料立刻最新"""
    fetch_designer_contacts_cached.clear()
# ==========================================
# 📥 3.5. 模擬Qr Code客源分流
# ==========================================
def _make_qr_bytes(url: str) -> bytes:
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#2C3E35", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def render_tab_qr_test():
    st.subheader("🔗 QR code測試分流（多渠道導流牆）")

    presets = [
        {
            "title": "📘 FB 廣告導流",
            "utm": "FB廣告",
            "tag": "線上廣告客",
            "msg": "您好！我從 Facebook 廣告看到愛沐家居，想了解最新優惠！",
        },
        {
            "title": "📸 IG 限動導流",
            "utm": "IG限動",
            "tag": "社群風格客",
            "msg": "哈囉！我在 IG 看到你們的北歐風設計，想諮詢預約！",
        },
        {
            "title": "🏠 實體門市立牌",
            "utm": "實體門市",
            "tag": "門市來店客",
            "msg": "您好！我人現在在愛沐門市現場，想領取專屬迎賓禮！",
        },
        {
            "title": "🎪 家具展場活動",
            "utm": "家具展場",
            "tag": "展場專案客",
            "msg": "您好！我在展場攤位掃碼，想預約設計師免費丈量！",
        },
    ]

    cols = st.columns(4)
    for idx, item in enumerate(presets):
        with cols[idx]:
            with st.container(border=True):
                st.markdown(f"#### {item['title']}")
                utm_val = st.text_input("進件來源", value=item["utm"], key=f"qr_utm_{idx}")
                tag_val = st.text_input("自動標籤", value=item["tag"], key=f"qr_tag_{idx}")
                msg_val = st.text_area("預帶訊息", value=item["msg"], height=80, key=f"qr_msg_{idx}")

                if utm_val.strip():
                    tag_part = f" #{tag_val.strip()}" if tag_val.strip() else ""
                    prefill_text = f"【來源：{utm_val.strip()}{tag_part}】{msg_val.strip()}"
                    encoded_text = urllib.parse.quote(prefill_text)
                    encoded_oa_id = urllib.parse.quote(LINE_OA_ID)  # 會自動將 @798pcbua 轉為 %40798pcbua
                    tracking_url = f"https://line.me/R/oaMessage/{encoded_oa_id}/?{encoded_text}"

                    qr_bytes = _make_qr_bytes(tracking_url)
                    st.image(qr_bytes, use_container_width=True)

                    st.download_button(
                        label=f"⬇️ 下載 {utm_val.strip()} QR",
                        data=qr_bytes,
                        file_name=f"AmourCRM_QR_{utm_val.strip()}.png",
                        mime="image/png",
                        use_container_width=True,
                        key=f"qr_dl_{idx}",
                    )
                    with st.expander("查看追蹤短網址"):
                        st.code(tracking_url, language="text")
# ==========================================
# 📥 4. 模擬 FastAPI 非同步去重中樞
# ==========================================
async def mock_fastapi_webhook_backend(payload: dict):
    """模擬後端 FastAPI 接收到 LINE Webhook 後的非同步背景任務"""
    await asyncio.sleep(0.1)
    webhook_payload = payload.get("webhook_payload", {})
    events_list = webhook_payload.get("events", [])

    line_message_id = "MOCK_ID"
    if isinstance(events_list, list) and len(events_list) > 0:
        first_event = events_list[0]
        if isinstance(first_event, dict):
            line_message_id = first_event.get("message", {}).get("id", "MOCK_ID")

    return f"【資安防線】訊息 {line_message_id} 成功通過 SQL UNIQUE 去重過濾，未造成重覆寫入。"


# ==========================================
# 👤 5. 側邊欄：租戶與身分切換
# ==========================================
def render_sidebar(user_options: dict):
    with st.sidebar:
        st.header("🏢 企業租戶")
        st.session_state.mock_tenant = st.selectbox("當前登入企業：", TENANTS)

        st.markdown("---")
        st.header("🔐 員工系統登入")

        if not user_options:
            st.warning("請先在 Supabase 寫入使用者資料")
            return None

        # 1. 未登入狀態：比對 Supabase users 資料表的 password 欄位
        if "authenticated_user" not in st.session_state or not st.session_state.authenticated_user:
            login_name = st.selectbox("選擇員工帳號：", list(user_options.keys()), key="login_user_select")
            login_pwd = st.text_input("請輸入通行密碼：", type="password", key="login_pwd_input")

            if st.button("🔑 登入系統", type="primary", use_container_width=True):
                target_user = user_options.get(login_name, {})
                expected_pwd = target_user.get("password", "")
                if login_pwd and login_pwd == expected_pwd:
                    st.session_state.authenticated_user = target_user
                    st.toast(f"歡迎回來，{login_name}！", icon="🎉")
                    st.rerun()
                else:
                    st.error("❌ 密碼錯誤，請重新輸入。")
            return None

        # 2. 已登入狀態
        current_user = st.session_state.authenticated_user
        st.success(
            f"✅ 已登入：{current_user['name']}\n\n"
            f"🛡️ 權限級別：{current_user['role'].upper()}"
        )

        # 👇 所有員工皆可自行修改密碼
        with st.expander("🔑 修改個人密碼", expanded=False):
            new_pwd = st.text_input("輸入新密碼", type="password", key="self_new_pwd")
            confirm_pwd = st.text_input("再次確認新密碼", type="password", key="self_confirm_pwd")
            if st.button("儲存新密碼", use_container_width=True, key="btn_save_self_pwd"):
                if len(new_pwd) < 4:
                    st.error("密碼長度至少需 4 碼")
                elif new_pwd != confirm_pwd:
                    st.error("兩次輸入的密碼不一致")
                else:
                    supabase.table("users").update({"password": new_pwd}).eq("id", current_user["id"]).execute()
                    st.session_state.authenticated_user["password"] = new_pwd
                    st.toast("✅ 密碼已更新！下次請使用新密碼登入", icon="🔐")

        # 👇 僅 BOSS (admin) 或開發者可直接在網頁新增員工或重置密碼
        if current_user.get("role") in ("admin", "developer"):
            with st.expander("👥 員工帳號管理 (BOSS專用)", expanded=False):
                tab_add, tab_reset = st.tabs(["➕ 新增員工", "🔄 重置密碼"])
                with tab_add:
                    emp_name = st.text_input("新員工姓名", key="adm_new_emp_name")
                    emp_role = st.selectbox("角色權限", ["designer", "admin"], key="adm_new_emp_role")
                    emp_pwd = st.text_input("初始密碼", value="1234", key="adm_new_emp_pwd")
                    if st.button("建立帳號", use_container_width=True, key="btn_adm_add_emp"):
                        if not emp_name.strip():
                            st.error("請輸入員工姓名")
                        elif emp_name.strip() in user_options:
                            st.error("此姓名已存在")
                        else:
                            supabase.table("users").insert({
                                "name": emp_name.strip(),
                                "role": emp_role,
                                "password": emp_pwd
                            }).execute()
                            st.toast(f"已建立員工帳號：{emp_name.strip()}", icon="🎉")
                            st.rerun()

                with tab_reset:
                    reset_target = st.selectbox("選擇員工", list(user_options.keys()), key="adm_reset_target")
                    reset_pwd = st.text_input("設定新密碼", value="1234", key="adm_reset_pwd")
                    if st.button("確認重置", use_container_width=True, key="btn_adm_reset_pwd"):
                        supabase.table("users").update({"password": reset_pwd}).eq("name", reset_target).execute()
                        st.toast(f"已將【{reset_target}】密碼重置為 {reset_pwd}", icon="🔄")
                        st.rerun()

        st.markdown("---")
        if st.button("🚪 登出 / 切換帳號", use_container_width=True):
            st.session_state.authenticated_user = None
            st.session_state.active_chat_line_id = None
            st.rerun()

        return current_user

# ==========================================
# 📋 6. 分頁 A：新客進件總表 + 主管指派 (限主管)
# ==========================================
if "intake_version" not in st.session_state:
    st.session_state.intake_version = 0  # 用來重置總表的選取狀態


def new_id(prefix: str) -> str:
    """產生不會重複的訊息／客戶 ID，避免隨機數撞號"""
    return f"{prefix}_{uuid.uuid4().hex}"


def fmt_time(ts) -> str:
    return (ts or "")[:16].replace("T", " ")


def fetch_unassigned_intakes() -> list:
    """
    撈取公海（尚未指派）的進件事件。
    事件 ID = line_user_id：同一位客戶不論傳了幾則訊息，都只會是「一筆」進件。
    """
    contacts_raw = (
        supabase.table("contacts")
        .select("*")
        .is_("assigned_designer_id", "null")
        .order("created_at", desc=True)
        .execute()
        .data
    )

    # 以 line_user_id 去重，確保同一事件只出現一次
    contacts, seen = [], set()
    for c in contacts_raw:
        if c["line_user_id"] in seen:
            continue
        seen.add(c["line_user_id"])
        contacts.append(c)

    if not contacts:
        return []

    ids = [c["line_user_id"] for c in contacts]
    msgs = (
        supabase.table("messages")
        .select("line_user_id, message_text, created_at, sender_type")
        .in_("line_user_id", ids)
        .order("created_at", desc=False)
        .execute()
        .data
    )

    history_map: dict = {}
    for m in msgs:
        history_map.setdefault(m["line_user_id"], []).append(m)

    for c in contacts:
        history = history_map.get(c["line_user_id"], [])
        clients = [m for m in history if m.get("sender_type") == "client"]
        c["history"] = history
        c["msg_count"] = len(clients)  # 客戶訊息則數
        c["first_message"] = clients[0]["message_text"] if clients else ""
        c["last_time"] = history[-1]["created_at"] if history else c.get("created_at")
    return contacts


def render_intake_simulator(intakes: list):
    """模擬客戶傳訊：全新客戶（新事件）或既有公海客戶（同一事件追加）"""
    with st.expander("🧪 模擬客戶傳訊（測試用）", expanded=False):
        mode = st.radio(
            "傳訊方式",
            ["全新客戶（新事件）", "既有公海客戶（同一事件追加訊息）"],
            horizontal=True,
            key="sim_mode",
        )

        if mode.startswith("既有"):
            if not intakes:
                st.info("目前沒有公海客戶可追加，請先建立全新客戶。")
                return

            options = {
                f"{c.get('name', '')} ｜ 事件ID {c['line_user_id']} ｜ 已有 {c['msg_count']} 則": c
                for c in intakes
            }
            picked = st.selectbox("選擇要追加訊息的客戶（事件）", list(options.keys()), key="sim_existing")
            target = options[picked]

            append_msg = st.text_area(
                "客戶追加的訊息",
                value="我想追加詢問，大約什麼時候可以約現場丈量？",
                key="sim_append_msg",
            )

            if st.button("➕ 追加到同一事件", type="primary", key="sim_append_btn"):
                try:
                    # 同一 LINE ID → 只新增訊息，不建立新的 contact
                    insert_message(new_id("msg_append"), target["line_user_id"], "client", append_msg)
                    st.toast(f"已追加到【{target.get('name', '')}】的同一事件", icon="➕")
                    st.session_state.intake_version += 1
                    st.rerun()
                except Exception as e:
                    st.error(f"追加訊息失敗: {e}")

        else:
            col1, col2 = st.columns(2)
            with col1:
                mock_name = st.text_input("輸入模擬屋主姓名", value="竹北小明", key="sim_name")
            with col2:
                mock_ad = st.selectbox("選擇模擬點擊的 QR Code / 廣告來源", AD_SOURCES, key="sim_ad")
            mock_msg = st.text_area(
                "模擬屋主在 LINE 傳送的【第一條】諮詢內容：",
                value="你好，我想諮詢新成屋室內設計，預算大約30萬！",
                key="sim_msg",
            )

            if st.button("📥 模擬全新進件（建立新事件）", type="primary", key="sim_submit"):
                fake_line_id = new_id("LINE_USER")
                try:
                    supabase.table("contacts").insert({
                        "line_user_id": fake_line_id,
                        "name": mock_name,
                        "assigned_designer_id": None,
                        "utm_source": mock_ad,
                        "status": "初次洽談",
                    }).execute()

                    insert_message(new_id("msg_first"), fake_line_id, "client", mock_msg)

                    st.toast(f"【{mock_name}】已建立新事件，請於總表點選指派。", icon="📥")
                    st.session_state.intake_version += 1
                    st.rerun()
                except Exception as e:
                    st.error(f"模擬進件寫入失敗: {e}")


def render_intake_table_and_assign(intakes: list, user_options: dict):
    """總表（一列 = 一個事件）+ 點選後的詳情與指派區"""
    def summary(text: str) -> str:
        if "stickershop.line-scdn.net" in text:
            return "[貼圖]"
        return text if len(text) <= 20 else text[:20] + "..."

    rows = [{
        "事件ID": c["line_user_id"],
        "進件時間": fmt_time(c.get("created_at")),
        "客戶姓名": c.get("name", ""),
        "廣告來源": c.get("utm_source") or "未知",
        "首次諮詢簡述": summary(c["first_message"]),
        "客戶訊息數": c["msg_count"],
        "最新訊息時間": fmt_time(c.get("last_time")),
    } for c in intakes]

    event = st.dataframe(
        pd.DataFrame(rows),
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key=f"intake_table_{st.session_state.intake_version}",
    )

    selected_rows = event.selection.rows
    if not selected_rows:
        st.info("👆 請點選上方總表中的一筆事件，即可查看完整內容並進行指派。")
        return

    contact = intakes[selected_rows[0]]
    line_id = contact["line_user_id"]

    st.markdown(f"#### 🔍 事件詳情：{contact.get('name', '')}")
    st.caption(
        f"🆔 事件ID：{line_id} ｜ 🎯 廣告來源：{contact.get('utm_source') or '未知'} ｜ "
        f"🕒 進件時間：{fmt_time(contact.get('created_at'))} ｜ "
        f"💬 客戶共 {contact['msg_count']} 則訊息"
    )
    st.info(f"**首次諮詢內容：**\n\n{contact['first_message'] or '（無諮詢內容）'}")

    with st.expander(f"💬 完整對話紀錄（共 {len(contact['history'])} 則）", expanded=False):
        if not contact["history"]:
            st.write("尚無對話紀錄。")
        for m in contact["history"]:
            role = "user" if m.get("sender_type") == "client" else "assistant"
            msg_txt = m.get("message_text", "")
            with st.chat_message(role):
                if "stickershop.line-scdn.net" in msg_txt:
                    st.image(msg_txt, width=120)
                else:
                    st.write(msg_txt)

    st.markdown("##### 👩‍🎨 指派設計師")
    designer_keys = [k for k, v in user_options.items() if v["role"] == "designer"]
    if not designer_keys:
        st.warning("目前沒有可指派的設計師帳號。")
        return

    col_a, col_b = st.columns([2, 1])
    with col_a:
        designer_name = st.selectbox(
            "選擇要分派的設計師",
            designer_keys,
            key=f"assign_designer_{line_id}",
        )
    with col_b:
        st.write("")  # 對齊按鈕高度
        if st.button("✅ 確認指派", type="primary", key=f"assign_btn_{line_id}", use_container_width=True):
            try:
                supabase.table("contacts").update({
                    "assigned_designer_id": user_options[designer_name]["id"],
                }).eq("line_user_id", line_id).execute()

                st.toast(f"【{contact.get('name', '')}】已指派給【{designer_name}】", icon="🎉")
                st.session_state.intake_version += 1
                st.rerun()
            except Exception as e:
                st.error(f"指派失敗: {e}")


def render_tab_assign(current_user, user_options: dict):
    if current_user and current_user["role"] not in ["admin", "developer"]:
        st.warning(
            f"🔒 權限攔截：當前身分【{current_user['name']}】為設計師。"
            "新客首期「派工與指定負責人」僅限【主管 / 行政 (Admin)】執行。"
        )
        st.info("💡 請在左側將身分切換為主管（BOSS），即可解鎖派工工具。")
        return

    st.write("💡 新客進件時為「公海狀態」，同一位客戶在指派前的所有訊息都歸為同一事件。")

    try:
        intakes = fetch_unassigned_intakes()
    except Exception as e:
        st.error(f"讀取進件總表失敗: {e}")
        return

    render_intake_simulator(intakes)

    st.markdown("#### 📋 新客進件總表（公海｜一列 = 一個事件）")
    if not intakes:
        st.info("🎉 目前沒有待指派的新客，公海已清空！")
        return

    render_intake_table_and_assign(intakes, user_options)

# ==========================================
# 💬 7. 分頁 B：熟客追加新對話 (自動分流測試)
# ==========================================
def render_tab_autoroute(contact_map: dict):
    st.write(
        "💡 **自動分流實證劇本**：此處模擬客戶後續自行傳送 LINE。"
        "後端 Webhook 僅會收到 LINE ID 與文字，系統將自證是否能自動歸流至原負責人！"
    )

    if not contact_map:
        st.warning("⚠️ 資料庫目前無客戶資料，請先前往分頁 A 建立新客並完成指派。")
        return

    selected_target_contact = st.selectbox("請選擇要模擬傳送新訊息的客戶：", list(contact_map.keys()))
    target_line_id = contact_map[selected_target_contact]

    append_msg = st.text_input(
        "模擬客戶在 LINE 追加傳送的【最新對話】：",
        value="我想追加詢問，大約什麼時候可以約現場丈量？",
    )

    if st.button("💬 模擬客戶追加傳送 LINE 訊息 (自證分流)", type="primary"):
        mock_append_event_id = f"msg_append_{random.randint(1000, 9999)}"
        try:
            insert_message(mock_append_event_id, target_line_id, "client", append_msg)

            mock_payload = {
                "tenant_id": "amour_furniture_tenant_id",
                "webhook_payload": {
                    "events": [{
                        "type": "message",
                        "message": {
                            "id": mock_append_event_id,
                            "type": "text",
                            "text": append_msg,
                        },
                        "source": {"userId": target_line_id},
                    }]
                },
            }

            asyncio.run(mock_fastapi_webhook_backend(mock_payload))
            st.toast("新對話已衝入 Webhook 中樞！", icon="💬")
            st.success("🔥 訊息已成功寫入 `messages` 表格歷史流，可至「📱 C 區」即時查看。")
            st.rerun()

        except Exception as e:
            st.error(f"追加訊息失敗: {e}")


# ==========================================
# 🔌 8. 分頁 Ragic：外部 CRM 唯讀連接器
# ==========================================
def render_tab_ragic(contact_map: dict):
    st.write("💡 **商用驗收點**：既有 Ragic CRM 連接測試。")
    st.info("🔌 當前安全狀態：【唯讀測試模式 (Read-Only)】。")

    if not contact_map:
        st.warning("⚠️ 目前尚無客戶資料，請先於分頁 A 完成新客派工後再行測試。")

    ragic_mock_data = pd.DataFrame([{
        "Ragic表單ID": "CID-2026-01",
        "客戶姓名": "竹北小明",
        "既有CRM狀態": "已指派設計師",
        "資料同步權限": "Read-Only (唯讀)",
    }])
    st.dataframe(ragic_mock_data, use_container_width=True, hide_index=True)

PRESET_TAGS = [
    "北歐風", "現代風", "侘寂風", "工業風",
    "老屋翻新", "新成屋裝潢", "預售屋客變", "商業空間",
    "系統櫃需求", "局部裝修", "高預算VIP", "急件"
]

def render_contact_tag_editor(contact: dict):
    """渲染於 C 區客戶詳情面板中"""
    current_tags = contact.get("tags") or []
    all_options = sorted(list(set(PRESET_TAGS + current_tags)))
    
    selected_tags = st.multiselect(
        "🏷️ 客戶標籤（點選或輸入按 Enter 新增）",
        options=all_options,
        default=current_tags,
        accept_new_options=True,
        key=f"tags_edit_{contact['line_user_id']}",
        placeholder="🏷️ 選擇或輸入客戶標籤（如：北歐風、老屋翻新）..."
    )
    
    if set(selected_tags) != set(current_tags):
        supabase.table("contacts").update({"tags": selected_tags}).eq("line_user_id", contact["line_user_id"]).execute()
        st.toast("✅ 客戶標籤已更新", icon="🏷️")
        st.rerun()
        
def render_internal_notes_editor(target_line_id: str, current_notes: str):
    """渲染於 C 區的內部丈量筆記（僅內部員工可見，不會傳給客戶）"""
    has_notes = bool(current_notes and current_notes.strip())
    # 若已有筆記，標題顯示預覽摘要；若無筆記則顯示提示
    preview_hint = f"：{current_notes.strip()[:22]}..." if has_notes and len(current_notes.strip()) > 22 else (f"：{current_notes.strip()}" if has_notes else "（點擊記錄坪數、預算、丈量重點）")

    with st.expander(f"📝 專案備忘錄 / 丈量筆記{preview_hint}", expanded=False):
        note_input = st.text_area(
            "備忘錄內容",
            value=current_notes or "",
            placeholder="例如：\n• 屋況：竹北預售屋 32 坪（3房2廳）\n• 預算：約 150 萬\n• 需求：喜歡淺木色北歐風、需要大量收納櫃、家有兩隻貓\n• 備註：預計下週三下午 14:00 現場丈量",
            height=110,
            key=f"notes_input_{target_line_id}",
            label_visibility="collapsed"
        )
        if st.button("💾 儲存備忘錄", key=f"save_notes_{target_line_id}", use_container_width=True):
            try:
                supabase.table("contacts").update({"internal_notes": note_input}).eq("line_user_id", target_line_id).execute()
                clear_contacts_cache()
                st.toast("✅ 丈量筆記已儲存", icon="📝")
                st.rerun()
            except Exception as e:
                st.error(f"儲存筆記失敗: {e}")


def filter_contacts_by_tags(contacts_list: list) -> list:
    """放置於名單列表上方，回傳篩選後的客戶資料"""
    existing_tags = sorted(list({tag for c in contacts_list for tag in (c.get("tags") or [])}))
    if not existing_tags:
        return contacts_list
        
    filter_tags = st.multiselect(
        "🔍 依標籤篩選",
        options=existing_tags,
        placeholder="依標籤篩選客戶...",
        label_visibility="collapsed"
    )
    if not filter_tags:
        return contacts_list
    return [c for c in contacts_list if any(t in (c.get("tags") or []) for t in filter_tags)]
# ==========================================
# 📱 9. 分頁 C：LINE 企業客服工作台
# ==========================================
def render_tabc_chat_stream(line_uid: str, client_name: str, staff_name: str):
    """渲染對話氣泡區"""
    with st.container(height=510, border=True):
        try:
            msgs = (
                supabase.table("messages")
                .select("*")
                .eq("line_user_id", line_uid)
                .order("created_at", desc=False)
                .execute()
                .data
            )
        except Exception as err:
            st.error(f"訊息載入異常: {err}")
            msgs = []

        if not msgs:
            st.info("💡 尚無歷史對話，請在下方輸入訊息開始與客戶互動。")
            return

        for m in msgs:
            time_str = fmt_taipei_time(m.get("created_at"), "%m/%d %H:%M")
            text_content = m.get("message_text", "")
            if m.get("sender_type") in ("client", "user"):
                with st.chat_message("user", avatar="👤"):
                    st.markdown(f"{client_name} {time_str}")
                    if "stickershop.line-scdn.net" in text_content:
                        st.image(text_content, width=120)
                    elif text_content.startswith("[IMG_URL]"):
                        st.image(text_content.replace("[IMG_URL]", ""), width=220)
                    elif text_content.startswith("[PDF_URL]"):
                        raw_pdf = text_content.replace("[PDF_URL]", "")
                        pdf_name, pdf_url = raw_pdf.split("|", 1) if "|" in raw_pdf else ("客戶上傳文件.pdf", raw_pdf)
                        st.markdown(f"📄 **客戶傳送文件**：[{pdf_name}]({pdf_url})")
                    else:
                        st.write(text_content)
            else:
                with st.chat_message("assistant", avatar="👩‍🎨"):
                    st.markdown(f"{staff_name} (愛沐客服) {time_str}")
                    if "stickershop.line-scdn.net" in text_content:
                        st.image(text_content, width=120)
                    elif text_content.startswith("[IMG_URL]"):
                        img_url = text_content.replace("[IMG_URL]", "")
                        st.image(img_url, width=220)
                    elif text_content.startswith("[PDF_URL]"):
                        raw_pdf = text_content.replace("[PDF_URL]", "")
                        pdf_name, pdf_url = raw_pdf.split("|", 1) if "|" in raw_pdf else ("報價文件.pdf", raw_pdf)
                        st.markdown(f"📄 **已傳送文件**：[{pdf_name}]({pdf_url})")
                    elif text_content.startswith("[圖片傳送] "):
                        st.info(f"🖼️ 已發送設計圖檔：{text_content.replace('[圖片傳送] ', '')}")
                    else:
                        st.write(text_content)

@st.fragment(run_every="3s")
def render_live_workspace_area(current_user: dict):
    base = supabase.table("v_designer_contacts").select("*").order("last_message_at", desc=True)
    if current_user["role"] in ("admin", "developer"):
        contacts_list = base.limit(200).execute().data
    else:
        contacts_list = base.eq("assigned_designer_id", current_user["id"]).limit(200).execute().data

    if not contacts_list:
        st.info("💡 目前您的名下沒有任何客戶名單，請先至分頁 A 進行新客派工。")
        return

    contact_ids = [c["line_user_id"] for c in contacts_list]
    if st.session_state.get("active_chat_line_id") not in contact_ids:
        st.session_state.active_chat_line_id = contacts_list[0]["line_user_id"]

    active_contact = next(
        (c for c in contacts_list if c["line_user_id"] == st.session_state.active_chat_line_id),
        contacts_list[0],
    )
    target_line_id = active_contact["line_user_id"]
    selected_chat_name = active_contact["contact_name"]

    col_list, col_chat = st.columns([1, 2.3], gap="medium")

    with col_list:
        c_mode = st.radio(
            "工作台模式",
            ["💬 即時客服", "📢 客戶群發"],
            horizontal=True,
            label_visibility="collapsed",
            key="tabc_workspace_mode"
        )
        if c_mode == "💬 即時客服":
            render_contact_list(contacts_list)

    # 👇 偵測到切換為「📢 客戶群發」時，確保同步隱藏下方的 Note 與單人輸入框
    if c_mode == "📢 客戶群發":
        render_broadcast_panel(contacts_list)
        # 若主畫面還沒同步隱藏下方元件，強制刷新一次主畫面
        if not st.session_state.get("_is_broadcast_view"):
            st.session_state["_is_broadcast_view"] = True
            st.rerun()
        return
    else:
        if st.session_state.get("_is_broadcast_view"):
            st.session_state["_is_broadcast_view"] = False
            st.rerun()


    with col_chat:
        header_c1, header_c2 = st.columns([2, 1])
        with header_c1:
            st.markdown(
                f"<div style='font-size: 20px; font-weight: 700; color: #1E293B; margin-bottom: 2px;'>📱 {selected_chat_name}</div>",
                unsafe_allow_html=True,
            )
            st.caption(
                f"🎯 來源：{active_contact.get('ad_source', '未知')} ｜ "
                f"👩‍🎨 負責：{active_contact.get('designer_name', '未指派')}"
            )
        with header_c2:
            render_status_selector(active_contact, target_line_id, selected_chat_name)

        render_contact_tag_editor(active_contact)
        render_tabc_chat_stream(target_line_id, selected_chat_name, current_user["name"])



def render_contact_list(contacts_list: list):
    # 👇 用 span 精準指定字體大小（例如 17px，想更大改 19px，想更小改 15px）
    st.markdown("<div style='font-size: 15px; font-weight: 700; color: #334155; margin-bottom: 6px;'>📇 客戶對話列表</div>", unsafe_allow_html=True)

    filtered_list = filter_contacts_by_tags(contacts_list)

    # 👇 強制把「有未讀紅點」的客戶排在最上方，其次才依最新訊息時間排序
    sorted_list = sorted(
        filtered_list,
        key=lambda x: ((x.get("unread_count") or 0) > 0, x.get("last_message_at") or ""),
        reverse=True
    )

    with st.container(height=525, border=True):
        if not sorted_list:
            st.info("沒有符合所選標籤的客戶。")
            return

        for c in sorted_list:
            is_active = c["line_user_id"] == st.session_state.active_chat_line_id
            preview = c.get("last_message") or "（尚無對話紀錄）"
            if "stickershop.line-scdn.net" in preview:
                preview = "[貼圖]"
            elif preview.startswith("[IMG_URL]"):
                preview = "[圖片]"
            elif preview.startswith("[PDF_URL]"):
                preview = "[文件]"
            elif len(preview) > 16:
                preview = preview[:16] + "..."

            unread = c.get("unread_count") or 0
            tags = c.get("tags") or []
            tags_str = f" ｜ 🏷️ {'・'.join(tags)}" if tags else ""

            if unread > 0:
                status_badge = f"🔴 未讀 ({unread}) ｜ "
            else:
                status_badge = "✓ 已讀 ｜ "

            btn_label = (
                f"{'🟢 ' if is_active else '👤 '}{c['contact_name']} ｜ {c['case_status']}{tags_str}\n"
                f"{status_badge}💬 {preview}"
            )
            if st.button(
                btn_label,
                key=f"tabc_select_{c['line_user_id']}",
                use_container_width=True,
                type="primary" if is_active else "secondary",
            ):
                # 👇 只有設計師「主動點擊」該客戶按鈕時，才把未讀歸零變成已讀！
                if unread > 0:
                    supabase.table("contacts").update({"unread_count": 0}).eq("line_user_id", c["line_user_id"]).execute()
                st.session_state.active_chat_line_id = c["line_user_id"]
                st.rerun()


def render_status_selector(active_contact: dict, target_line_id: str, selected_chat_name: str):
    current_status = (
        active_contact.get("case_status")
        if active_contact.get("case_status") in STATUS_OPTIONS
        else "初次洽談"
    )
    new_status = st.selectbox(
        "案件進度",
        STATUS_OPTIONS,
        index=STATUS_OPTIONS.index(current_status),
        key=f"tabc_status_{target_line_id}",
        label_visibility="collapsed",
    )
    if new_status != current_status:
        supabase.table("contacts").update({"status": new_status}).eq("line_user_id", target_line_id).execute()
        st.toast(f"已將【{selected_chat_name}】狀態更新為：{new_status}", icon="📈")
        st.rerun()


def render_quick_tools(target_line_id: str):
    with st.expander("⚡ 快捷金句、貼圖與傳送設計圖工具", expanded=False):
        # --- 區塊 1：快捷文字金句 ---
        st.caption("💬 快捷金句")
        q1, q2, q3 = st.columns(3)
        quick_msg = None
        with q1:
            if st.button("📍 傳送門市地址", key=f"tabc_addr_{target_line_id}", use_container_width=True):
                quick_msg = ADDR_MSG
        with q2:
            if st.button("💳 傳送匯款帳號", key=f"tabc_bank_{target_line_id}", use_container_width=True):
                quick_msg = BANK_MSG
        with q3:
            if st.button("📞 傳送門市電話", key=f"tabc_phone_{target_line_id}", use_container_width=True):
                quick_msg = PHONE_MSG

        if quick_msg:
            insert_message(f"msg_quick_{random.randint(10000, 99999)}", target_line_id, "staff", quick_msg)
            supabase.table("contacts").update({"unread_count": 0}).eq("line_user_id", target_line_id).execute()
            ok, info = push_line_text_message(target_line_id, quick_msg)
            if ok:
                st.toast(info, icon="📤")
            else:
                st.error(info)
            st.rerun()

        st.divider()

        # --- 區塊 2：常用 LINE 貼圖（直接點擊貼圖即可發送，2 排 × 6 顆） ---
        st.caption("🐻 常用客服貼圖（直接點擊貼圖發送）")
        
        # 注入專屬 CSS：將貼圖按鈕轉為純圖片方塊，隱藏文字並加入懸停放大效果
        sticker_css = ["<style>"]
        for stk in QUICK_STICKERS:
            sid = stk["sticker_id"]
            img_url = "https://" + "stickershop.line-scdn.net" + f"/stickershop/v1/sticker/{sid}/android/sticker.png"
            sticker_css.append(f"""
                div.st-key-stk_btn_{sid}_{target_line_id} button {{
                    background-image: url("{img_url}") !important;
                    background-size: contain !important;
                    background-repeat: no-repeat !important;
                    background-position: center !important;
                    background-color: transparent !important;
                    border: 1px solid transparent !important;
                    height: 68px !important;
                    min-height: 68px !important;
                    padding: 0 !important;
                    color: transparent !important;
                    box-shadow: none !important;
                    transition: transform 0.15s ease, background-color 0.15s ease !important;
                }}
                div.st-key-stk_btn_{sid}_{target_line_id} button:hover {{
                    transform: scale(1.12) !important;
                    background-color: #F8FAFC !important;
                    border-color: #E2E8F0 !important;
                }}
            """)
        sticker_css.append("</style>")
        st.markdown("".join(sticker_css), unsafe_allow_html=True)

        cols_per_row = 6
        for row_start in range(0, len(QUICK_STICKERS), cols_per_row):
            row_stickers = QUICK_STICKERS[row_start : row_start + cols_per_row]
            sticker_cols = st.columns(cols_per_row)
            for idx, stk in enumerate(row_stickers):
                sid = stk["sticker_id"]
                stk_img_url = "https://" + "stickershop.line-scdn.net" + f"/stickershop/v1/sticker/{sid}/android/sticker.png"
                with sticker_cols[idx]:
                    # 直接點擊貼圖按鈕即觸發發送
                    if st.button(" ", key=f"stk_btn_{sid}_{target_line_id}", use_container_width=True):
                        insert_message(f"msg_stk_{random.randint(10000, 99999)}", target_line_id, "staff", stk_img_url)
                        supabase.table("contacts").update({"unread_count": 0}).eq("line_user_id", target_line_id).execute()
                        ok, info = push_line_sticker_message(target_line_id, stk["package_id"], sid)
                        if ok:
                            st.toast(info, icon="🐻")
                        else:
                            st.error(info)
                        st.rerun()
        st.divider()

        # --- 區塊 3：真實上傳平面圖 / 3D 渲染圖 / PDF 報價單直傳 LINE ---
        uploaded_file = st.file_uploader(
            "📐 傳送平面圖 / 3D 渲染圖 / PDF 報價單給客戶",
            type=["png", "jpg", "jpeg", "pdf"],
            key=f"tabc_file_{target_line_id}",
        )
        if uploaded_file and st.button("📤 確認傳送檔案至客戶 LINE", key=f"tabc_sendfile_{target_line_id}", type="primary", use_container_width=True):
            with st.spinner("正在上傳至雲端並推播給客戶..."):
                ok_up, file_url_or_err = upload_file_to_supabase(uploaded_file, target_line_id)
                if not ok_up:
                    st.error(file_url_or_err)
                else:
                    is_img = uploaded_file.name.lower().endswith((".png", ".jpg", ".jpeg"))
                    # 儲存格式約定：[IMG_URL]網址 或 [PDF_URL]檔名|網址，方便前台聊天室漂亮渲染
                    db_record = f"[IMG_URL]{file_url_or_err}" if is_img else f"[PDF_URL]{uploaded_file.name}|{file_url_or_err}"
                    insert_message(f"msg_file_{uuid.uuid4().hex[:12]}", target_line_id, "staff", db_record)
                    supabase.table("contacts").update({"unread_count": 0}).eq("line_user_id", target_line_id).execute()

                    ok_push, info = push_line_media_message(target_line_id, file_url_or_err, uploaded_file.name, is_img)
                    if ok_push:
                        st.toast(info, icon="🖼️" if is_img else "📄")
                        st.rerun()
                    else:
                        st.error(info)

def render_chat_input(target_line_id: str, selected_chat_name: str):
    if staff_reply := st.chat_input(
        f"傳送訊息給 {selected_chat_name}（按 Enter 發送）...",
        key=f"tabc_input_{target_line_id}",
    ):
        try:
            insert_message(f"msg_reply_{random.randint(10000, 99999)}", target_line_id, "staff", staff_reply)
            # 👇 客服主動回覆時，同步將未讀數歸零
            supabase.table("contacts").update({"unread_count": 0}).eq("line_user_id", target_line_id).execute()
            ok, info = push_line_text_message(target_line_id, staff_reply)
            if not ok:
                st.error(info)
            else:
                st.toast(info, icon="📤")
                st.rerun()
        except Exception as e:
            st.error(f"發送失敗: {e}")

def render_chat_panel(active_contact: dict, current_user: dict):
    target_line_id = active_contact["line_user_id"]
    selected_chat_name = active_contact["contact_name"]

    header_c1, header_c2 = st.columns([2, 1])
    with header_c1:
        # 👇 調整這裡的 font-size（例如 20px，想更大改 22px，想小巧改 18px）
        st.markdown(
            f"<div style='font-size: 15px; font-weight: 700; color: #1E293B; margin-bottom: 2px;'>📱 {selected_chat_name}</div>",
            unsafe_allow_html=True,
        )
        st.caption(
            f"🎯 來源：{active_contact.get('ad_source', '未知')} ｜ "
            f"👩‍🎨 負責：{active_contact.get('designer_name', '未指派')}"
        )
    with header_c2:
        render_status_selector(active_contact, target_line_id, selected_chat_name)

    render_contact_tag_editor(active_contact)
    render_tabc_chat_stream(target_line_id, selected_chat_name, current_user["name"])
    render_quick_tools(target_line_id)
    # 🗑️ 已移除原本獨立的 render_upload_tool(target_line_id)
    render_chat_input(target_line_id, selected_chat_name)


def render_tab_workspace(current_user):
    if not current_user:
        st.warning("⚠️ 請先在左側邊欄選擇登入者身分。")
        return

    # 上半部：每 3 秒自動刷新（含左上角模式切換 + 左側列表 + 右側齊平抬高的對話視窗）
    render_live_workspace_area(current_user)

    # 只有在「💬 即時客服」模式下才顯示下方固定互動區（Note、快捷工具與輸入框）
    if st.session_state.get("tabc_workspace_mode", "💬 即時客服") == "💬 即時客服":
        target_line_id = st.session_state.get("active_chat_line_id")
        if target_line_id:
            cached_list = fetch_designer_contacts_cached(current_user["id"], current_user["role"])
            curr_contact = next((c for c in cached_list if c["line_user_id"] == target_line_id), {})
            curr_notes = curr_contact.get("internal_notes") or ""

            _, col_tools = st.columns([1, 2.3], gap="medium")
            with col_tools:
                render_internal_notes_editor(target_line_id, curr_notes)
                render_quick_tools(target_line_id)
                render_chat_input(target_line_id, curr_contact.get("contact_name", "客戶"))

# ==========================================
# 📢 9.5 C 區延伸：所屬客戶分眾群發面板
# ==========================================
def render_broadcast_panel(contacts_list: list):
    """渲染於 C 區切換至「客戶群發」模式時，不額外拉長單人聊天室版面"""
    col_pick, col_msg = st.columns([1.2, 1.5], gap="medium")

    with col_pick:
        st.markdown("#### 1️⃣ 勾選群發對象")
        # 支援先用標籤分眾過濾（例如：北歐風、老屋翻新），再勾選名單
        filtered_contacts = filter_contacts_by_tags(contacts_list)

        if not filtered_contacts:
            st.info("目前沒有符合條件的客戶。")
            return

        select_all = st.checkbox(
            f"✅ 全選目前清單（共 {len(filtered_contacts)} 人）",
            value=False,
            key="bc_select_all"
        )

        # 建立客戶顯示名稱與 line_user_id 對照表
        contact_options = {}
        for c in filtered_contacts:
            tags = c.get("tags") or []
            tag_hint = f" [{'・'.join(tags)}]" if tags else ""
            label = f"{c['contact_name']} ({c['case_status']}){tag_hint}"
            contact_options[label] = c

        default_selected = list(contact_options.keys()) if select_all else []
        selected_labels = st.multiselect(
            "手動增減接收客戶：",
            options=list(contact_options.keys()),
            default=default_selected,
            placeholder="勾選上方全選，或點擊此處挑選客戶...",
            key="bc_target_multiselect"
        )
        st.caption(f"🎯 已選取 **{len(selected_labels)}** 位客戶")

    with col_msg:
        st.markdown("#### 2️⃣ 編輯並發送群發訊息")
        bc_text = st.text_area(
            "群發訊息內容：",
            placeholder="例如：{name} 您好！愛沐家居本週末舉辦【北歐風居家健檢活動】，歡迎預約門市諮詢✨",
            height=180,
            key="bc_message_text"
        )

        if st.button("🚀 確認發送群發訊息", type="primary", use_container_width=True, key="btn_send_broadcast"):
            if not selected_labels:
                st.warning("⚠️ 請先在左側勾選至少一位接收客戶。")
                return
            if not bc_text.strip():
                st.warning("⚠️ 請輸入群發訊息內容。")
                return

            success_cnt = 0
            fail_cnt = 0
            progress = st.progress(0, text="正在發送群發訊息...")

            for idx, lbl in enumerate(selected_labels):
                target = contact_options[lbl]
                uid = target["line_user_id"]
                cname = target.get("contact_name", "貴賓")
                personalized_msg = bc_text.strip().replace("{name}", cname)

                # 1. 寫入各自對話紀錄（標記為群發方便設計師辨識）
                insert_message(
                    f"msg_bc_{uuid.uuid4().hex[:12]}",
                    uid,
                    "staff",
                    f"📢 {personalized_msg}"
                )
                # 2. 推播至客戶 LINE
                ok, _ = push_line_text_message(uid, personalized_msg)
                if ok:
                    success_cnt += 1
                else:
                    fail_cnt += 1

                progress.progress((idx + 1) / len(selected_labels))

            progress.empty()
            if fail_cnt == 0:
                st.toast(f"🎉 群發完成！已成功發送給 {success_cnt} 位客戶", icon="📢")
                st.success(f"✅ 已成功推播給 **{success_cnt}** 位客戶，並同步記錄於各自的對話視窗中。")
            else:
                st.warning(f"⚠️ 發送完成：成功 {success_cnt} 筆，失敗 {fail_cnt} 筆（請確認 LINE Token 或客戶是否封鎖）。")

# ==========================================
# 📊 10. 主管上帝視角營運圖表 (Admin 限定)
# ==========================================
def render_admin_dashboard():
    st.header("📊 廣告歸因與設計師 KPI 儀表板")

    try:
        raw_stats = (
            supabase.table("v_designer_contacts")
            .select("ad_source, case_status, designer_name")
            .execute()
            .data
        )
        df_stats = pd.DataFrame(raw_stats)
    except Exception:
        df_stats = pd.DataFrame()

    if df_stats.empty:
        df_stats = pd.DataFrame(SAMPLE_STATS)

    is_won = df_stats["case_status"].str.contains("成交|簽約", na=False)

    g_col1, g_col2 = st.columns(2)
    with g_col1:
        st.subheader("1. 廣告 / QR Code 引流進件分布")
        ad_counts = df_stats["ad_source"].value_counts().reset_index()
        ad_counts.columns = ["廣告來源", "進件數量(戶)"]
        st.bar_chart(ad_counts.set_index("廣告來源"), horizontal=True)

    with g_col2:
        st.subheader("2. 實際成交客戶之廣告來源分布")
        success_df = df_stats[is_won]
        if not success_df.empty:
            success_counts = success_df["ad_source"].value_counts().reset_index()
            success_counts.columns = ["廣告來源", "成交數量"]
            st.dataframe(success_counts, use_container_width=True, hide_index=True)
        else:
            st.info("💡 目前尚無已成交之客戶數據。")

    st.subheader("3. 設計師接案與成交 KPI 對比")
    kpi_data = []
    for designer in df_stats["designer_name"].unique():
        sub_df = df_stats[df_stats["designer_name"] == designer]
        total_assigned = len(sub_df)
        total_closed = len(sub_df[sub_df["case_status"].str.contains("成交|簽約", na=False)])
        kpi_data.append({"設計師": designer, "指標": "接案總數", "戶數": total_assigned})
        kpi_data.append({"設計師": designer, "指標": "實際成交", "戶數": total_closed})

    df_kpi = pd.DataFrame(kpi_data)
    st.bar_chart(df_kpi, x="設計師", y="戶數", color="指標", stack=False)
# ==========================================
# 🤖 10.5 自動化旅程管理介面 (Admin / Developer 限定)
# ==========================================
def render_tab_automation():
    st.subheader("🤖 客戶自動化旅程與預約提醒")
    st.caption("設定自動化跟進劇本與明日預約提醒，系統將定時掃描並推播訊息。")

    if st.button("⚡ 立即執行一次排程掃描（Demo 測試用）", type="secondary"):
        try:
            backend_base = os.getenv("BACKEND_URL", st.secrets.get("BACKEND_URL", "")).rstrip("/")
            cron_key = os.getenv("CRON_SECRET", st.secrets.get("CRON_SECRET", ""))

            if not backend_base or backend_base == "https://onrender.com":
                st.error("⚠️ 請先在 Streamlit Secrets 設定正確的 BACKEND_URL（您的 Render 專案網址）！")
            else:
                url = f"{backend_base}/cron/run-journeys?key={urllib.parse.quote(cron_key)}"
                req = urllib.request.urlopen(url, timeout=20)
                raw_body = req.read().decode("utf-8").strip()
                if not raw_body:
                    st.warning(f"⚠️ 後端回傳空白內容（HTTP {req.status}），請檢查 Render Logs。")
                else:
                    result = json.loads(raw_body)
                    st.success(f"✅ 掃描完成！本次共觸發發送 **{result.get('triggered_count', 0)}** 筆訊息。")
        except urllib.error.HTTPError as http_err:
            st.error(f"❌ HTTP 錯誤 {http_err.code}：{http_err.read().decode('utf-8', errors='ignore')}")
        except Exception as e:
            st.error(f"❌ 觸發掃描失敗：{e}")

    st.markdown("---")

    try:
        rules = supabase.table("automation_rules").select("*").order("created_at").execute().data
        logs = supabase.table("automation_logs").select("rule_id").execute().data
    except Exception as e:
        st.error(f"讀取自動化規則失敗：{e}")
        return

    sent_counts = {}
    for l in logs:
        sent_counts[l["rule_id"]] = sent_counts.get(l["rule_id"], 0) + 1

    for r in rules:
        rid = r["id"]
        is_appt_rule = (r.get("trigger_type") == "appointment_reminder") or (r.get("target_status") == "APPOINTMENT_REMINDER")

        with st.container(border=True):
            c1, c2, c3 = st.columns([2.5, 1, 1])
            with c1:
                st.markdown(f"##### 📜 {r['rule_name']}")
                if is_appt_rule:
                    st.caption(f"🎯 觸發條件：`明日預約行程（前一天自動推播）` ｜ 📤 累計已提醒：**{sent_counts.get(rid, 0)}** 人")
                else:
                    st.caption(f"🎯 目標狀態：`{r['target_status']}` ｜ 📤 累計已發送：**{sent_counts.get(rid, 0)}** 人")
            with c2:
                if is_appt_rule:
                    st.text_input("觸發時機", value="預約前 1 天", disabled=True, key=f"auto_hr_{rid}")
                    new_hours = int(r["delay_hours"])
                else:
                    new_hours = st.number_input(
                        "等待觸發（小時）",
                        min_value=1,
                        max_value=720,
                        value=int(r["delay_hours"]),
                        key=f"auto_hr_{rid}"
                    )
            with c3:
                new_active = st.toggle("啟用劇本", value=bool(r["is_active"]), key=f"auto_act_{rid}")

            helper_hint = "（可用 {name}、{time}、{item}、{designer}、{location} 自動帶入預約資訊）" if is_appt_rule else "（可用 {name} 代表客戶名稱）"
            new_msg = st.text_area(
                f"推播話術模板 {helper_hint}",
                value=r["message_template"],
                height=100 if is_appt_rule else 80,
                key=f"auto_msg_{rid}"
            )

            if st.button("💾 儲存劇本設定", key=f"auto_save_{rid}"):
                supabase.table("automation_rules").update({
                    "delay_hours": new_hours,
                    "is_active": new_active,
                    "message_template": new_msg
                }).eq("id", rid).execute()
                st.toast(f"已更新劇本：{r['rule_name']}", icon="✅")
                st.rerun()

#預約系統
def _is_valid_uuid(val: str) -> bool:
    return bool(re.match(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", str(val or "")))
def _render_monthly_calendar_grid(appts: list, year: int, month: int, id_to_designer_name: dict, is_boss_all_view: bool):
    """使用原生 HTML/CSS 渲染北歐風互動感月曆圖表，顯示每日預約時段與客戶"""
    tw_tz = timezone(timedelta(hours=8))
    today_tw = datetime.now(tw_tz).date()

    # 為不同設計師分配柔和的北歐風色塊（方便 BOSS 一眼區分）
    palette = [
        ("#E6F0EC", "#2E5A44"),  # 鼠尾草綠
        ("#E8EEF5", "#2C4D75"),  # 霧霾藍
        ("#F5EDE4", "#7A4E2D"),  # 暖陶土
        ("#EFEAF4", "#553C7B"),  # 薰衣草紫
        ("#F4EAEB", "#7A363D"),  # 乾燥玫瑰
    ]
    designer_ids = sorted(list({str(a.get("designer_id")) for a in appts if a.get("designer_id")}))
    color_map = {did: palette[i % len(palette)] for i, did in enumerate(designer_ids)}

    # 依日期分組該月預約
    events_by_day = {}
    for appt in appts:
        s_dt = datetime.fromisoformat(appt["start_time"]).astimezone(tw_tz)
        if s_dt.year == year and s_dt.month == month:
            events_by_day.setdefault(s_dt.day, []).append((s_dt, appt))

    # 週日為一週第一天，生成月曆矩陣
    cal = calendar.Calendar(firstweekday=6)
    month_days = cal.monthdayscalendar(year, month)
    weekdays = ["週日", "週一", "週二", "週三", "週四", "週五", "週六"]

    html = [
        """
        <style>
        .amour-cal-table { width: 100%; border-collapse: collapse; table-layout: fixed; background: #FFFFFF; border-radius: 10px; overflow: hidden; border: 1px solid #E2DDD5; margin-bottom: 16px; }
        .amour-cal-table th { background: #F2EFE9; color: #3A4D39; font-size: 13px; font-weight: 600; padding: 8px 4px; text-align: center; border-bottom: 1px solid #E2DDD5; }
        .amour-cal-table td { height: 96px; vertical-align: top; border: 1px solid #ECE8E0; padding: 5px; background: #FAF9F6; }
        .amour-cal-table td.empty-day { background: #F4F2ED; }
        .amour-cal-table td.today-cell { background: #F0F7F4; border: 1.5px solid #6B8E78; }
        .day-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
        .day-num { font-size: 13px; font-weight: 700; color: #4A4A4A; }
        .today-badge { background: #6B8E78; color: #FFF; font-size: 10px; padding: 1px 5px; border-radius: 8px; }
        .count-pill { font-size: 10px; color: #5C7A67; font-weight: 600; }
        .appt-chip { font-size: 11px; line-height: 1.25; padding: 2px 5px; border-radius: 4px; margin-bottom: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-weight: 500; }
        </style>
        <table class="amour-cal-table">
        <thead><tr>
        """
    ]
    for wd in weekdays:
        html.append(f"<th>{wd}</th>")
    html.append("</tr></thead><tbody>")

    for week in month_days:
        html.append("<tr>")
        for day_num in week:
            if day_num == 0:
                html.append('<td class="empty-day"></td>')
                continue

            cell_date = date(year, month, day_num)
            is_today = (cell_date == today_tw)
            td_class = ' class="today-cell"' if is_today else ""
            day_events = sorted(events_by_day.get(day_num, []), key=lambda x: x[0])

            today_tag = '<span class="today-badge">今天</span>' if is_today else ""
            count_tag = f'<span class="count-pill">{len(day_events)}場</span>' if day_events else ""

            chips_html = []
            # 格子內最多顯示 3 筆，超過顯示 "+N 筆"
            for s_dt, appt in day_events[:3]:
                bg_c, txt_c = color_map.get(str(appt.get("designer_id")), ("#E6F0EC", "#2E5A44"))
                t_str = s_dt.strftime("%H:%M")
                d_prefix = f"[{id_to_designer_name.get(str(appt.get('designer_id')), '')[:2]}] " if is_boss_all_view else ""
                label = f"{t_str} {d_prefix}{appt['client_name']}"
                chips_html.append(
                    f'<div class="appt-chip" style="background:{bg_c}; color:{txt_c};" title="{label} - {appt["service_item"]}">{label}</div>'
                )
            if len(day_events) > 3:
                chips_html.append(f'<div style="font-size:10px; color:#777; text-align:right;">+{len(day_events)-3} 筆...</div>')

            html.append(
                f"<td{td_class}>"
                f'<div class="day-header"><span class="day-num">{day_num}</span>{today_tag}{count_tag}</div>'
                f"{''.join(chips_html)}"
                f"</td>"
            )
        html.append("</tr>")

    html.append("</tbody></table>")
    st.markdown("".join(html), unsafe_allow_html=True)


def render_tab_calendar(current_user: dict, user_options: dict):
    """
    預約行事曆模組（含月曆視覺圖表 + 行程明細卡片）：
    - designer: 僅能查看與建立個人預約行程，客戶下拉選單僅顯示「指派給該設計師」的客戶
    - admin / developer: 可查看全公司行程總覽，代為排程時客戶清單會隨所選設計師動態過濾
    """
    st.subheader("📅 預約行事曆與排程提醒")
    tw_tz = timezone(timedelta(hours=8))
    role = current_user.get("role", "designer")
    my_id = str(current_user.get("id") or "")
    my_name = current_user.get("name", "我")

    # 直接從 users 表讀取所有人員（確保名稱與 UUID 100% 精準對應）
    users_res = supabase.table("users").select("id, name, role").execute()
    all_users = users_res.data or []
    designer_name_to_id = {u["name"]: str(u["id"]) for u in all_users if _is_valid_uuid(u.get("id"))}
    if _is_valid_uuid(my_id) and my_name not in designer_name_to_id:
        designer_name_to_id[my_name] = my_id
    id_to_designer_name = {v: k for k, v in designer_name_to_id.items()}

    col_form, col_board = st.columns([1, 2.1], gap="large")

    # ================= 左側：新增預約表單 =================
    with col_form:
        with st.container(border=True):
            st.markdown("#### ➕ 新增預約時段")

            if role in ("admin", "developer") and designer_name_to_id:
                names_list = list(designer_name_to_id.keys())
                default_idx = names_list.index(my_name) if my_name in names_list else 0
                selected_designer_name = st.selectbox("負責設計師", options=names_list, index=default_idx)
                target_designer_id = designer_name_to_id[selected_designer_name]
            else:
                st.text_input("負責設計師", value=my_name, disabled=True)
                target_designer_id = my_id

            contact_list = []
            if role in ("admin", "developer"):
                contacts_res = (
                    supabase.table("contacts")
                    .select("line_user_id, name, assigned_designer_id")
                    .order("last_message_at", desc=True)
                    .execute()
                )
                contact_list = contacts_res.data or []
            elif _is_valid_uuid(target_designer_id):
                contacts_res = (
                    supabase.table("contacts")
                    .select("line_user_id, name, assigned_designer_id")
                    .eq("assigned_designer_id", target_designer_id)
                    .order("last_message_at", desc=True)
                    .execute()
                )
                contact_list = contacts_res.data or []

            contact_choices = {"（手動輸入新客戶 / 無 LINE 綁定）": None}
            for c in contact_list:
                c_name = c.get("name") or "未命名客戶"
                owner_id = str(c.get("assigned_designer_id") or "")
                owner_tag = f"負責:{id_to_designer_name[owner_id]}" if owner_id in id_to_designer_name else "公海未指派"
                label = f"{c_name} [{owner_tag}] ({c['line_user_id'][:8]}...)"
                contact_choices[label] = {"line_user_id": c["line_user_id"], "name": c_name}

            selected_contact_label = st.selectbox(
                f"選擇 LINE 客戶（共 {len(contact_list)} 位，選取即啟用前一天提醒）",
                options=list(contact_choices.keys()),
            )
            picked_contact = contact_choices[selected_contact_label]

            default_client_name = picked_contact["name"] if picked_contact else ""
            client_name = st.text_input("預約人名 *", value=default_client_name, placeholder="請輸入客戶姓名")

            service_item = st.selectbox(
                "預約項目 *",
                options=["現場丈量", "門市初步諮詢", "平面配置圖討論", "3D 渲染與材質確認", "工程報價與簽約", "完工驗收 / 其他"],
            )

            appt_date = st.date_input("預約日期 *", value=date.today() + timedelta(days=1))
            t_col1, t_col2 = st.columns(2)
            with t_col1:
                start_t = st.time_input("開始時間 *", value=time(14, 0), step=1800)
            with t_col2:
                end_t = st.time_input("結束時間 *", value=time(15, 30), step=1800)

            location_note = st.text_input("地點 / 備註", placeholder="例如：台中西屯門市 / 客戶新家現場")

            if st.button("確認建立預約", type="primary", use_container_width=True):
                if not client_name.strip():
                    st.error("請輸入預約客戶姓名！")
                elif end_t <= start_t:
                    st.error("結束時間必須晚於開始時間！")
                else:
                    start_dt = datetime.combine(appt_date, start_t, tzinfo=tw_tz)
                    end_dt = datetime.combine(appt_date, end_t, tzinfo=tw_tz)

                    conflict_res = (
                        supabase.table("appointments")
                        .select("id, client_name, service_item, start_time, end_time")
                        .eq("designer_id", target_designer_id)
                        .eq("status", "已預約")
                        .lt("start_time", end_dt.isoformat())
                        .gt("end_time", start_dt.isoformat())
                        .execute()
                    )
                    if conflict_res.data:
                        c_item = conflict_res.data[0]
                        st.error(f"⚠️ 時段衝突！該設計師此時段已有「{c_item['client_name']} - {c_item['service_item']}」預約。")
                    else:
                        insert_data = {
                            "designer_id": target_designer_id,
                            "line_user_id": picked_contact["line_user_id"] if picked_contact else None,
                            "client_name": client_name.strip(),
                            "service_item": service_item,
                            "start_time": start_dt.isoformat(),
                            "end_time": end_dt.isoformat(),
                            "location_note": location_note.strip(),
                            "status": "已預約",
                            "reminder_sent": False,
                        }
                        supabase.table("appointments").insert(insert_data).execute()
                        st.success("✅ 預約建立成功！系統將於前一天自動發送 LINE 提醒。")
                        st.rerun()

    # ================= 右側：互動月曆圖表 ＋ 行程明細 =================
    with col_board:
        now_tw = datetime.now(tw_tz)
        if "cal_year" not in st.session_state:
            st.session_state.cal_year = now_tw.year
        if "cal_month" not in st.session_state:
            st.session_state.cal_month = now_tw.month

        # 頂部控制列：月份切換 ＋ 人員權限篩選
        nav_c1, nav_c2, nav_c3, nav_c4 = st.columns([0.6, 1.1, 0.6, 1.5])
        with nav_c1:
            if st.button("◀ 上月", use_container_width=True):
                if st.session_state.cal_month == 1:
                    st.session_state.cal_month = 12
                    st.session_state.cal_year -= 1
                else:
                    st.session_state.cal_month -= 1
                st.rerun()
        with nav_c2:
            st.markdown(f"{st.session_state.cal_year} 年 {st.session_state.cal_month} 月", unsafe_allow_html=True)
        with nav_c3:
            if st.button("下月 ▶", use_container_width=True):
                if st.session_state.cal_month == 12:
                    st.session_state.cal_month = 1
                    st.session_state.cal_year += 1
                else:
                    st.session_state.cal_month += 1
                st.rerun()
        with nav_c4:
            if role in ("admin", "developer"):
                filter_options = ["全部人員（BOSS 全覽）"] + list(designer_name_to_id.keys())
                selected_filter = st.selectbox("篩選人員", options=filter_options, index=0, label_visibility="collapsed")
            else:
                st.text_input("檢視權限", value=f"個人行事曆（{my_name}）", disabled=True, label_visibility="collapsed")
                selected_filter = my_name

        # 查詢當月全部有效預約（用於繪製月曆圖表）
        month_start = datetime(st.session_state.cal_year, st.session_state.cal_month, 1, tzinfo=tw_tz)
        if st.session_state.cal_month == 12:
            next_month_start = datetime(st.session_state.cal_year + 1, 1, 1, tzinfo=tw_tz)
        else:
            next_month_start = datetime(st.session_state.cal_year, st.session_state.cal_month + 1, 1, tzinfo=tw_tz)

        cal_query = (
            supabase.table("appointments")
            .select("*")
            .neq("status", "已取消")
            .gte("start_time", month_start.isoformat())
            .lt("start_time", next_month_start.isoformat())
            .order("start_time", desc=False)
        )

        is_boss_all_view = False
        if role not in ("admin", "developer"):
            cal_query = cal_query.eq("designer_id", my_id)
        elif selected_filter != "全部人員（BOSS 全覽）":
            cal_query = cal_query.eq("designer_id", designer_name_to_id[selected_filter])
        else:
            is_boss_all_view = True

        month_appts = cal_query.execute().data or []

        # 1. 渲染月曆視覺圖表
        _render_monthly_calendar_grid(
            month_appts,
            st.session_state.cal_year,
            st.session_state.cal_month,
            id_to_designer_name,
            is_boss_all_view,
        )

        # 2. 下方緊接該月行程明細與操作卡片
        st.markdown(f"##### 📋 {st.session_state.cal_month} 月預約明細（共 {len(month_appts)} 筆）")
        if not month_appts:
            st.info("📭 本月目前尚無預約行程。")
        else:
            for appt in month_appts:
                s_dt = datetime.fromisoformat(appt["start_time"]).astimezone(tw_tz)
                e_dt = datetime.fromisoformat(appt["end_time"]).astimezone(tw_tz)
                date_label = s_dt.strftime("%m/%d (%a)")
                time_span = f"{s_dt.strftime('%H:%M')} - {e_dt.strftime('%H:%M')}"
                d_name = id_to_designer_name.get(str(appt.get("designer_id")), "設計師")

                if not appt.get("line_user_id"):
                    remind_badge = "⚪ 未綁定 LINE（無自動提醒）"
                elif appt.get("reminder_sent"):
                    remind_badge = "🟢 明日 LINE 提醒已發送"
                else:
                    remind_badge = "🔔 排程中（前一天自動提醒）"

                with st.container(border=True):
                    top_c1, top_c2 = st.columns([3.2, 1])
                    with top_c1:
                        st.markdown(f"🗓 {date_label} ｜ ⏰ {time_span}　{appt['service_item']}")
                        loc_txt = f"　｜　📍 {appt['location_note']}" if appt.get("location_note") else ""
                        st.markdown(f"👤 客戶：{appt['client_name']}　｜　🧑‍🎨 負責：{d_name}{loc_txt}")
                        st.caption(f"狀態：{appt['status']}　•　{remind_badge}")
                    with top_c2:
                        if appt["status"] == "已預約":
                            if st.button("✅ 完成", key=f"done_{appt['id']}", use_container_width=True):
                                supabase.table("appointments").update({"status": "已完成"}).eq("id", appt["id"]).execute()
                                st.rerun()
                            if st.button("❌ 取消", key=f"cancel_{appt['id']}", use_container_width=True):
                                supabase.table("appointments").update({"status": "已取消"}).eq("id", appt["id"]).execute()
                                st.rerun()
# ==========================================
# 🚀 11. 主流程（三層權限動態分頁控制）
# ==========================================
if "mock_tenant" not in st.session_state:
    st.session_state.mock_tenant = "愛沐家居"

st.title("👑 Amour CRM")

try:
    users_data = fetch_users_cached()
    user_options = {u["name"]: u for u in users_data}
except Exception as e:
    st.error(f"資料庫連線失敗，請檢查 Supabase 設定: {e}")
    user_options = {}

current_user = render_sidebar(user_options)

if st.session_state.mock_tenant == "詩肯柚木":
    st.warning(
        "⚠️ 跨企業隔離生效中：此處為「詩肯柚木」獨立租戶空間，"
        "其他客戶與對話資料已受底層保護將不顯示。"
        "請於左側切換以操作貴公司內部系統。"
    )
elif not current_user:
    st.info("🔒 **系統已啟用存取保護**：請於左側邊欄選擇您的員工姓名並輸入通行密碼後進入工作台。")
else:
    contact_map = fetch_contact_map()
    role = current_user.get("role", "designer")

    if role == "developer":
        nav_map = {
            "📥 A 區：公海派工": lambda: render_tab_assign(current_user, user_options),
            "💬 B 區：分流測試": lambda: render_tab_autoroute(fetch_contact_map()),
            "📱 C 區：客服工作台": lambda: render_tab_workspace(current_user),
            "📅 預約行事曆": lambda: render_tab_calendar(current_user, user_options),
            "🔌 Ragic 連接器": lambda: render_tab_ragic(fetch_contact_map()),
            "📊 D 區：KPI 儀表板": render_admin_dashboard,
            "🤖 自動化旅程": render_tab_automation,
            "🔗 QR code測試分流": render_tab_qr_test,
        }
    elif role == "admin":
        nav_map = {
            "📥 A 區：公海派工": lambda: render_tab_assign(current_user, user_options),
            "📱 C 區：客服工作台": lambda: render_tab_workspace(current_user),
            "📅 預約行事曆": lambda: render_tab_calendar(current_user, user_options),
            "📊 D 區：KPI 儀表板": render_admin_dashboard,
            "🤖 自動化旅程": render_tab_automation,
            "🔗 QR code測試分流": render_tab_qr_test,
        }
    else:
        # 設計師開放「C 區工作台」與「個人預約行事曆」雙分頁切換
        nav_map = {
            "📱 C 區：客服工作台": lambda: render_tab_workspace(current_user),
            "📅 預約行事曆": lambda: render_tab_calendar(current_user, user_options),
        }

    if nav_map:
        selected_nav = st.segmented_control(
            "功能導覽",
            options=list(nav_map.keys()),
            default="📱 C 區：客服工作台",
            label_visibility="collapsed",
        )
        if selected_nav:
            nav_map[selected_nav]()


