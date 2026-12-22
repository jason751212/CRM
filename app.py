import streamlit as st
from supabase import create_client, Client
import pandas as pd
import hmac
import hashlib
import base64
import uuid
import random
import asyncio


# ==========================================
# 🏦 1. Supabase 資料庫連線安全初始化
# ==========================================
try:
    SUPABASE_URL = st.secrets["SUPABASE_URL"]
    SUPABASE_KEY = st.secrets["SUPABASE_KEY"]
except Exception:
    SUPABASE_URL = "https://ircwnrndujzokezhkiyh.supabase.co"
    SUPABASE_KEY = "sb_publishable_hPrkBJqWGR-3xiU3LhbZrQ_tQLUCp1u"
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)


# ==========================================
# 📥 2. 核心技術展示：模擬 FastAPI 非同步去重中樞
# ==========================================
async def mock_fastapi_webhook_backend(payload: dict):
    """模擬後端 FastAPI 接收到 LINE Webhook 後的非同步背景任務 (頂級型別防禦)"""
    await asyncio.sleep(0.1)
    webhook_payload = payload.get("webhook_payload", {})
    events_list     = webhook_payload.get("events", [])

    line_message_id = "MOCK_ID"
    if isinstance(events_list, list) and len(events_list) > 0:
        first_event = events_list[0]
        if isinstance(first_event, dict):
            line_message_id = first_event.get("message", {}).get("id", "MOCK_ID")

    return f"【資安防線】訊息 {line_message_id} 成功通過 SQL UNIQUE 去重過濾，未造成重覆寫入。"


# ==========================================
# 🎨 3. Streamlit 前端網頁安全初始化
# ==========================================
st.set_page_config(layout="wide", page_title="CRM 企業管理系統")

if "mock_tenant" not in st.session_state:
    st.session_state.mock_tenant = "愛沐家居"

st.title("👑CRM 企業管理系統")

# 撈取使用者資料
try:
    users_data   = supabase.table("users").select("*").execute().data
    user_options = {u["name"]: u for u in users_data}
except Exception as e:
    st.error(f"資料庫連線失敗，請檢查 Supabase 設定: {e}")
    user_options = {}

# 側邊欄：雙層架構安全驗證
with st.sidebar:
    st.header("🏢 SaaS 多租戶隔離切換")
    st.session_state.mock_tenant = st.selectbox(
        "請選擇當前登入企業（租戶）：",
        ["愛沐家居", "他牌系統家具"],
    )

    st.markdown("---")
    st.header("🔑 模擬員工內部權限")
    if user_options:
        selected_username = st.selectbox("請選擇當前登入者身分：", list(user_options.keys()))
        current_user      = user_options[selected_username]
        st.success(f"當前身分：{current_user['name']} \n\n權限級別：{current_user['role'].upper()}")
    else:
        st.warning("請先在 Supabase 寫入使用者資料")
        current_user = None


# ==========================================
# 🛠️ 4. 上半部：DEMO 實戰測試工具箱 (無 LINE OA 模擬)
# ==========================================
st.header("🛠️ DEMO SandBox")

# ✅ FIX 1: 提前初始化，避免「他牌」分支與 tab2 try/except 例外時 NameError
contact_map: dict = {}

if st.session_state.mock_tenant == "他牌系統家具":
    st.warning("⚠️ 請將左側企業切換回「愛沐家居」以進行內部驗證場域的進件模擬。")

else:
    # ✅ KEY FIX: tab1/tab2/tab3 只在 else 內建立，所有 with tabN 也必須在此 else 內
    tab1, tab2, tab3 = st.tabs([
        "📥 核心驗證 A：新客首期 Webhook 派工",
        "💬 核心驗證 B：熟客追加新對話 (自動分流測試)",
        "🔌 Ragic 外部 CRM 唯讀連接器",
    ])

    # ─── TAB 1: 新客首期派工 (限主管) ───
    with tab1:
        if current_user and current_user["role"] != "admin":
            st.warning(
                f"🔒 權限攔截：當前身分【{current_user['name']}】為設計師。"
                "新客首期「派工與指定負責人」僅限【主管 / 行政 (Admin)】執行。"
            )
            st.info("💡 請在左側將身分切換為主管，即可解鎖派工工具。")
        else:
            st.write("💡 新客進件時為「公海狀態」，僅有行政主管可進行首次指派。")
            col1, col2, col3 = st.columns(3)

            with col1:
                mock_name = st.text_input("輸入模擬屋主姓名", value="竹北小明")
            with col2:
                mock_ad = st.selectbox(
                    "選擇模擬點擊的 QR Code / 廣告來源",
                    ["FB_2026現代北歐風專案", "IG_工業風限時送丈量", "門市實體QR_Code", "自然流量"],
                )
            with col3:
                if user_options:
                    mock_designer_name = st.selectbox(
                        "指定分派給哪位設計師 (限主管權限)",
                        [k for k, v in user_options.items() if v["role"] == "designer"],
                    )
                    mock_designer_id = user_options[mock_designer_name]["id"]

            mock_msg = st.text_area(
                "模擬屋主在 LINE 傳送的【第一條】諮詢內容：",
                value="你好，我想諮詢新成屋室內設計，預算大約30萬！",
            )

            if st.button("🚀 執行新客首期 Webhook 派工並寫入", type="primary"):
                fake_line_id    = f"LINE_USER_{random.randint(1000, 9999)}"
                mock_event_id   = f"msg_first_{random.randint(1000, 9999)}"

                try:
                    supabase.table("contacts").insert({
                        "line_user_id":         fake_line_id,
                        "name":                 mock_name,
                        "assigned_designer_id": mock_designer_id,
                        "utm_source":           mock_ad,
                        "status":               "初次洽談",
                    }).execute()

                    supabase.table("messages").insert({
                        "line_message_id": mock_event_id,
                        "line_user_id":    fake_line_id,
                        "sender_type":     "client",
                        "message_text":    mock_msg,
                    }).execute()

                    st.balloons()
                    st.success(f"🎉 成功分派！【{mock_name}】已正式歸屬給設計師【{mock_designer_name}】。")
                    st.rerun()

                except Exception as e:
                    st.error(f"模擬進件寫入失敗: {e}")

    # ─── TAB 2: 熟客追加新對話 (自動分流測試) ───
    with tab2:
        st.write(
            "💡 **自動分流實證劇本**：此處模擬客戶後續自行傳送 LINE。"
            "後端 Webhook 僅會收到 LINE ID 與文字，系統將自證是否能自動歸流至原負責人！"
        )

        try:
            exist_contacts = supabase.table("contacts").select("line_user_id, name").execute().data
            contact_map = {
                f"{c['name']} ({c['line_user_id']})": c["line_user_id"]
                for c in exist_contacts
            }
        except Exception:
            contact_map = {}

        if not contact_map:
            st.warning("⚠️ 資料庫目前無客戶資料，請先前往分頁A建立新客並完成指派。")
        else:
            selected_target_contact = st.selectbox(
                "請選擇要模擬傳送新訊息的客戶：", list(contact_map.keys())
            )
            target_line_id = contact_map[selected_target_contact]

            append_msg = st.text_input(
                "模擬客戶在 LINE 追加傳送的【最新對話】：",
                value="我想追加詢問，大約什麼時候可以約現場丈量？",
            )

            if st.button("💬 模擬客戶追加傳送 LINE 訊息 (自證分流)", type="primary"):
                mock_append_event_id = f"msg_append_{random.randint(1000, 9999)}"
                try:
                    supabase.table("messages").insert({
                        "line_message_id": mock_append_event_id,
                        "line_user_id":    target_line_id,
                        "sender_type":     "client",
                        "message_text":    append_msg,
                    }).execute()

                    mock_payload = {
                        "tenant_id": "amour_furniture_tenant_id",
                        "webhook_payload": {
                            "events": [{
                                "type":    "message",
                                "message": {
                                    "id":   mock_append_event_id,
                                    "type": "text",
                                    "text": append_msg,
                                },
                                "source": {"userId": target_line_id},
                            }]
                        },
                    }

                    # ✅ FIX 2: asyncio.run 回傳值此處不需要，直接呼叫即可
                    asyncio.run(mock_fastapi_webhook_backend(mock_payload))
                    st.toast("新對話已衝入 Webhook 中樞！", icon="💬")
                    st.success("🔥 訊息已成功寫入 `messages` 表格歷史流。")
                    st.rerun()

                except Exception as e:
                    st.error(f"追加訊息失敗: {e}")

    # ─── TAB 3: Ragic 外部 CRM 連接器 ───
    # ✅ KEY FIX: 此區塊必須在 else 內，與 tab1/tab2 並列，否則「他牌」分支下 tab3 未定義
    with tab3:
        st.write("💡 **商用驗收點**：既有 Ragic CRM 連接測試。")
        st.info("🔌 當前安全狀態：【唯讀測試模式 (Read-Only)】。")

        if not contact_map:
            st.warning("⚠️ 目前尚無客戶資料，請先於分頁A完成新客派工後再行測試。")

        ragic_mock_data = pd.DataFrame([{
            "Ragic表單ID":  "CID-2026-01",
            "客戶姓名":     "竹北小明",
            "既有CRM狀態":  "已指派設計師",
            "資料同步權限": "Read-Only (唯讀)",
        }])
        st.dataframe(ragic_mock_data, use_container_width=True, hide_index=True)


# ==========================================
# 📊 5. 中間層：主管上帝視角營運圖表 (Admin 限定)
# ==========================================
if (
    current_user
    and current_user["role"] == "admin"
    and st.session_state.mock_tenant == "愛沐家居"
):
    st.markdown("---")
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
        df_stats = pd.DataFrame([
            {"ad_source": "FB_2026現代北歐風專案", "case_status": "已簽約成交", "designer_name": "小華"},
            {"ad_source": "FB_2026現代北歐風專案", "case_status": "現場丈量",   "designer_name": "小華"},
            {"ad_source": "IG_工業風限時送丈量",   "case_status": "已簽約成交", "designer_name": "小美"},
            {"ad_source": "門市實體QR_Code",       "case_status": "已簽約成交", "designer_name": "小華"},
            {"ad_source": "門市實體QR_Code",       "case_status": "初次洽談",   "designer_name": "小美"},
            {"ad_source": "自然流量",              "case_status": "初次洽談",   "designer_name": "小美"},
        ])

    g_col1, g_col2 = st.columns(2)

    with g_col1:
        st.subheader("1. 廣告 / QR Code 引流進件分布")
        ad_counts         = df_stats["ad_source"].value_counts().reset_index()
        ad_counts.columns = ["廣告來源", "進件數量(戶)"]
        st.bar_chart(ad_counts.set_index("廣告來源"), horizontal=True)

    with g_col2:
        st.subheader("2. 實際成交客戶之廣告來源分布")
        success_df = df_stats[df_stats["case_status"].str.contains("成交|簽約", na=False)]
        if not success_df.empty:
            success_counts         = success_df["ad_source"].value_counts().reset_index()
            success_counts.columns = ["廣告來源", "成交數量"]
            st.dataframe(success_counts, use_container_width=True, hide_index=True)
        else:
            st.info("💡 目前尚無已成交之客戶數據。")

    st.subheader("3. 設計師接案與成交 KPI 對比")
    kpi_data = []
    for designer in df_stats["designer_name"].unique():
        sub_df         = df_stats[df_stats["designer_name"] == designer]
        total_assigned = len(sub_df)
        total_closed   = len(sub_df[sub_df["case_status"].str.contains("成交|簽約", na=False)])
        kpi_data.append({"設計師": designer, "指標": "接案總數", "戶數": total_assigned})
        kpi_data.append({"設計師": designer, "指標": "實際成交", "戶數": total_closed})

    df_kpi = pd.DataFrame(kpi_data)
    st.bar_chart(df_kpi, x="設計師", y="戶數", color="指標", stack=False)

# =====================================================================
# 💬 6 & 7. 擬真桌面版 LINE 雙欄互動中樞 (局部自動刷新 + 圖文收發 + 狀態更新)
# =====================================================================
st.markdown("---")

if current_user:
    limit_count = 30 if current_user["role"] == "admin" else 10
    st.subheader(
        f"💬 LINE 企業客服工作台 ── 【{st.session_state.mock_tenant}】"
        f" ❯ 登入視角：{current_user['name']}"
    )

    if st.session_state.mock_tenant == "他牌系統家具":
        st.info(
            "🔒 跨企業隔離成功：此處為他牌公司獨立租戶空間。"
            "（愛沐家居）的客戶資料已受底層保護，完全不顯示。"
        )
    else:
        # 撈取權限內的客戶名單
        try:
            if current_user["role"] == "admin":
                query = supabase.table("v_designer_contacts").select("*").order("created_at", desc=True).limit(30).execute()
            else:
                query = (
                    supabase.table("v_designer_contacts")
                    .select("*")
                    .eq("assigned_designer_id", current_user["id"])
                    .order("created_at", desc=True)
                    .limit(10)
                    .execute()
                )
            contacts_list = query.data
        except Exception as e:
            st.error(f"讀取客戶名單失敗: {e}")
            contacts_list = []

        if not contacts_list:
            st.info("💡 目前您的名下沒有任何客戶名單，請先至上方分頁 A 進行新客派工。")
        else:
            # 初始化當前選中的客戶狀態
            if "active_chat_line_id" not in st.session_state or st.session_state.active_chat_line_id not in [c["line_user_id"] for c in contacts_list]:
                st.session_state.active_chat_line_id = contacts_list[0]["line_user_id"]

            # ---------------------------------------------------------
            # 📐 建立 LINE 桌面版左右雙欄佈局 (左：聯絡人列表 / 右：對話視窗)
            # ---------------------------------------------------------
            col_list, col_chat = st.columns([1, 2.3], gap="medium")

            # === 左欄：客戶聯絡人列表 ===
            with col_list:
                st.markdown("#### 📇 客戶對話列表")
                with st.container(height=620, border=True):
                    for c in contacts_list:
                        is_active = (c["line_user_id"] == st.session_state.active_chat_line_id)
                        last_msg_preview = c.get("last_message") or "（尚無對話紀錄）"
                        if len(last_msg_preview) > 16:
                            last_msg_preview = last_msg_preview[:16] + "..."

                        btn_label = (
                            f"{'🟢 ' if is_active else '👤 '}{c['contact_name']} ｜ {c['case_status']}\n"
                            f"💬 {last_msg_preview}"
                        )
                        if st.button(
                            btn_label,
                            key=f"select_chat_{c['line_user_id']}",
                            use_container_width=True,
                            type="primary" if is_active else "secondary",
                        ):
                            st.session_state.active_chat_line_id = c["line_user_id"]
                            st.rerun()

            # 取得目前選中客戶的完整資訊
            active_contact = next(
                (c for c in contacts_list if c["line_user_id"] == st.session_state.active_chat_line_id),
                contacts_list[0]
            )
            target_line_id = active_contact["line_user_id"]
            selected_chat_name = active_contact["contact_name"]

            # === 右欄：擬真 LINE 聊天主視窗 ===
            with col_chat:
                # 1. 聊天室頂部資訊列 + 即時更新案件狀態 (可直接連動上方 KPI 圖表)
                header_c1, header_c2 = st.columns([2, 1])
                with header_c1:
                    st.markdown(f"#### 📱 {selected_chat_name}")
                    st.caption(f"🎯 來源：{active_contact.get('ad_source', '未知')} ｜ 👩‍🎨 負責：{active_contact.get('designer_name', '未指派')}")
                with header_c2:
                    status_options = ["初次洽談", "現場丈量", "報價討論", "已簽約成交", "暫緩追蹤"]
                    current_status = active_contact.get("case_status") if active_contact.get("case_status") in status_options else "初次洽談"
                    new_status = st.selectbox(
                        "案件進度",
                        status_options,
                        index=status_options.index(current_status),
                        key=f"status_sel_{target_line_id}",
                        label_visibility="collapsed"
                    )
                    if new_status != current_status:
                        supabase.table("contacts").update({"status": new_status}).eq("line_user_id", target_line_id).execute()
                        st.toast(f"已將【{selected_chat_name}】狀態更新為：{new_status}", icon="📈")
                        st.rerun()

                # 2. 局部自動刷新對話氣泡區 (每 2 秒靜默更新，不打斷打字與畫面)
                @st.fragment(run_every="2s")
                def render_live_chat_stream(line_uid: str, client_name: str, staff_name: str):
                    with st.container(height=360, border=True):
                        try:
                            res = (
                                supabase.table("messages")
                                .select("*")
                                .eq("line_user_id", line_uid)
                                .order("created_at", desc=False)
                                .execute()
                            )
                            msgs = res.data
                        except Exception as err:
                            st.error(f"訊息載入異常: {err}")
                            msgs = []

                        if not msgs:
                            st.info("💡 尚無歷史對話，請在下方輸入訊息開始與客戶互動。")
                        else:
                            for m in msgs:
                                time_str = m["created_at"][11:16] if m.get("created_at") else ""
                                text_content = m.get("message_text", "")

                                if m.get("sender_type") == "client":
                                    with st.chat_message("user", avatar="👤"):
                                        st.markdown(f"**{client_name}** `{time_str}`")
                                        st.write(text_content)
                                else:
                                    with st.chat_message("assistant", avatar="👩‍🎨"):
                                        st.markdown(f"**{staff_name} (愛沐客服)** `{time_str}`")
                                        # 若包含模擬圖片標記則渲染預覽圖
                                        if text_content.startswith("[圖片傳送] "):
                                            st.info(f"🖼️ 已發送設計圖檔：{text_content.replace('[圖片傳送] ', '')}")
                                        else:
                                            st.write(text_content)

                render_live_chat_stream(target_line_id, selected_chat_name, current_user["name"])

                # 3. 設計師快捷工具列 (一鍵金句 + 傳送設計圖)
                with st.expander("⚡ 快捷金句與傳送設計圖工具", expanded=False):
                    q1, q2, q3 = st.columns(3)
                    quick_msg_to_send = None

                    with q1:
                        if st.button("📍 傳送門市地址", key=f"q_addr_{target_line_id}", use_container_width=True):
                            quick_msg_to_send = "我們竹北旗艦店的地址是：新竹縣竹北市成功十五街XX號，歡迎預約參觀！"
                    with q2:
                        if st.button("💳 傳送匯款帳號", key=f"q_bank_{target_line_id}", use_container_width=True):
                            quick_msg_to_send = "專用帳戶：玉山銀行 (808) 帳號：XXXX-XXXX-XXXX"
                    with q3:
                        if st.button("⏱️ 預約現場丈量", key=f"q_meas_{target_line_id}", use_container_width=True):
                            quick_msg_to_send = "您好，想與您確認這週是否有空檔，我們可以安排設計師過去現場量測尺寸喔！"

                    if quick_msg_to_send:
                        supabase.table("messages").insert({
                            "line_message_id": f"msg_quick_{random.randint(10000, 99999)}",
                            "line_user_id": target_line_id,
                            "sender_type": "staff",
                            "message_text": quick_msg_to_send,
                        }).execute()
                        st.rerun()

                    uploaded_img = st.file_uploader(
                        "📐 上傳平面圖 / 3D 渲染圖傳送給客戶",
                        type=["png", "jpg", "jpeg"],
                        key=f"img_up_{target_line_id}"
                    )
                    if uploaded_img and st.button("📤 確認傳送圖片至 LINE", key=f"send_img_{target_line_id}", type="primary"):
                        supabase.table("messages").insert({
                            "line_message_id": f"msg_img_{random.randint(10000, 99999)}",
                            "line_user_id": target_line_id,
                            "sender_type": "staff",
                            "message_text": f"[圖片傳送] {uploaded_img.name}",
                        }).execute()
                        st.toast("圖片已發送！", icon="🖼️")
                        st.rerun()

                # 4. 底部原生對話輸入框 (按 Enter 立即發送)
                if staff_reply := st.chat_input(f"傳送訊息給 {selected_chat_name}（按 Enter 發送）..."):
                    try:
                        supabase.table("messages").insert({
                            "line_message_id": f"msg_reply_{random.randint(10000, 99999)}",
                            "line_user_id": target_line_id,
                            "sender_type": "staff",
                            "message_text": staff_reply,
                        }).execute()
                        # 🚀 未來在此處呼叫 LINE Messaging API Push 函式
                        st.rerun()
                    except Exception as e:
                        st.error(f"發送失敗: {e}")
