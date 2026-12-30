# -*- coding: utf-8 -*-
"""
宠物领养管理系统  ——  Streamlit + pymysql + pandas
运行：python -m streamlit run app.py
依赖：pip install streamlit pymysql pandas cryptography
"""

import streamlit as st
import pymysql
import pandas as pd
import os

# ==================== 数据库配置 ====================
def get_db_config():
    # 1. Streamlit Cloud Secrets
    try:
        if "db_host" in st.secrets:
            return {
                "host": st.secrets["db_host"],
                "port": int(st.secrets.get("db_port", 3306)),
                "user": st.secrets["db_user"],
                "password": st.secrets["db_password"],
                "database": st.secrets.get("db_name", "pet_adoption"),
                "charset": "utf8mb4",
                "cursorclass": pymysql.cursors.DictCursor,
            }
    except Exception:
        pass

    # 2. 环境变量
    if os.environ.get("DB_HOST"):
        return {
            "host": os.environ["DB_HOST"],
            "port": int(os.environ.get("DB_PORT", 3306)),
            "user": os.environ["DB_USER"],
            "password": os.environ["DB_PASSWORD"],
            "database": os.environ.get("DB_NAME", "pet_adoption"),
            "charset": "utf8mb4",
            "cursorclass": pymysql.cursors.DictCursor,
        }

    # 3. 本地默认
    return {
        "host": "localhost",
        "port": 3306,
        "user": "root",
        "password": "036227",
        "database": "pet_adoption",
        "charset": "utf8mb4",
        "cursorclass": pymysql.cursors.DictCursor,
    }


DB_CONFIG = get_db_config()

# ==================== 数据库工具函数 ====================
def get_conn():
    """获取数据库连接（缓存到 session，掉线自动重连）"""
    conn = st.session_state.get("_conn")
    if conn is not None:
        try:
            conn.ping()
            return conn
        except Exception:
            pass
    conn = pymysql.connect(**get_db_config(), autocommit=True)
    st.session_state["_conn"] = conn
    return conn


def query(sql, params=None):
    """执行 SELECT，返回 DataFrame；params 为空时不走参数化，避免 % 转义问题"""
    conn = get_conn()
    with conn.cursor() as cur:
        if params:
            cur.execute(sql, params)
        else:
            cur.execute(sql)
        rows = cur.fetchall()
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def execute(sql, params=None):
    """执行 INSERT / UPDATE / DELETE，返回最后插入的 id 或 None"""
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            if params:
                cur.execute(sql, params)
            else:
                cur.execute(sql)
            return cur.lastrowid
    except Exception as e:
        st.error(f"操作失败：{e}")
        return None


def export_csv(df, filename, key):
    """CSV 导出按钮（utf-8-sig 保证 Excel 打开不乱码）"""
    if df.empty:
        return
    st.download_button(
        "📥 导出 CSV",
        data=df.to_csv(index=False).encode("utf-8-sig"),
        file_name=filename,
        mime="text/csv",
        key=key,
    )


def safe_text(value):
    """把 None / NaN 转成空字符串，避免输入框显示 nan"""
    if value is None:
        return ""
    if isinstance(value, float) and pd.isna(value):
        return ""
    return str(value)


# ==================== 登录页 ====================
def login_page():
    st.title("🐾 宠物领养管理系统")
    st.caption("默认账号：admin / 123456")
    with st.form("login_form"):
        u = st.text_input("用户名")
        p = st.text_input("密码", type="password")
        if st.form_submit_button("登录"):
            if u == "admin" and p == "123456":
                st.session_state["logged_in"] = True
                st.session_state["user"] = u
                st.rerun()
            else:
                st.error("用户名或密码错误")


# ==================== 首页 ====================
def page_home():
    st.title("🐾 宠物领养管理系统")
    st.markdown("欢迎使用宠物领养管理系统，请在左侧选择功能模块。")

    total = int(query("SELECT COUNT(*) AS c FROM pet").iloc[0, 0])
    waiting = int(query("SELECT COUNT(*) AS c FROM pet WHERE status='待领养'").iloc[0, 0])
    adopted = int(query("SELECT COUNT(*) AS c FROM pet WHERE status='已领养'").iloc[0, 0])
    pending = int(query("SELECT COUNT(*) AS c FROM application WHERE status='待审核'").iloc[0, 0])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("宠物总数", total)
    c2.metric("待领养", waiting)
    c3.metric("已领养", adopted)
    c4.metric("待审核申请", pending)


# ==================== 宠物管理 ====================
def page_pet():
    st.header("🐶 宠物管理")
    tab_q, tab_add, tab_edit = st.tabs(["查询", "录入", "修改状态 / 删除"])

    # ---------- 多条件查询 ----------
    with tab_q:
        c1, c2, c3 = st.columns(3)
        name = c1.text_input("名称（模糊）", key="pq_name")
        species = c2.text_input("品种（模糊）", key="pq_species")
        status = c3.selectbox("状态", ["全部", "待领养", "已领养", "寄养"], key="pq_status")

        sql = "SELECT * FROM pet WHERE 1=1"
        params = []
        if name:
            sql += " AND name LIKE %s"
            params.append(f"%{name}%")
        if species:
            sql += " AND species LIKE %s"
            params.append(f"%{species}%")
        if status != "全部":
            sql += " AND status=%s"
            params.append(status)
        sql += " ORDER BY pet_id DESC"

        df = query(sql, params)
        st.dataframe(df, width="stretch")
        st.caption(f"共 {len(df)} 条记录")
        export_csv(df, "pet_list.csv", "exp_pet")

    # ---------- 录入 ----------
    with tab_add:
        with st.form("pet_add_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            name = c1.text_input("名称 *")
            species = c2.text_input("品种 *")
            sex = c3.selectbox("性别", ["公", "母"])

            c4, c5, c6 = st.columns(3)
            age = c4.number_input("年龄（岁）", min_value=0, step=1)
            health = c5.text_input("健康状况", value="健康")
            status = c6.selectbox("状态", ["待领养", "已领养", "寄养"])

            intake = st.date_input("入托日期")

            if st.form_submit_button("保存"):
                if not name or not species:
                    st.error("名称和品种不能为空")
                else:
                    execute(
                        "INSERT INTO pet(name,species,sex,age,health_status,status,intake_date) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        (name, species, sex, int(age), health, status, intake),
                    )
                    st.success("录入成功")
                    st.rerun()

    # ---------- 修改状态 / 删除 ----------
    with tab_edit:
        pets = query("SELECT pet_id, name, status FROM pet ORDER BY pet_id")
        if pets.empty:
            st.info("暂无宠物数据")
            return

        opts = {
            f"{r['pet_id']} | {r['name']} ({r['status']})": r["pet_id"]
            for _, r in pets.iterrows()
        }
        sel = st.selectbox("选择宠物", list(opts.keys()), key="pe_sel")
        pid = opts[sel]

        new_status = st.selectbox("修改状态为", ["待领养", "已领养", "寄养"], key="pe_status")

        c1, c2 = st.columns(2)
        if c1.button("✅ 更新状态", key="pet_update_btn"):
            execute("UPDATE pet SET status=%s WHERE pet_id=%s", (new_status, pid))
            st.success("状态已更新")
            st.rerun()

        if c2.button("🗑 删除该宠物", key="pet_delete_btn"):
            execute("DELETE FROM pet WHERE pet_id=%s", (pid,))
            st.success("已删除")
            st.rerun()


# ==================== 领养人管理 ====================
def page_adopter():
    st.header("🙋 领养人管理")
    tab_q, tab_add, tab_edit = st.tabs(["查询", "录入", "修改 / 删除"])

    with tab_q:
        c1, c2 = st.columns(2)
        name = c1.text_input("姓名（模糊）", key="aq_name")
        phone = c2.text_input("手机号（模糊）", key="aq_phone")

        sql = "SELECT * FROM adopter WHERE 1=1"
        params = []
        if name:
            sql += " AND name LIKE %s"
            params.append(f"%{name}%")
        if phone:
            sql += " AND phone LIKE %s"
            params.append(f"%{phone}%")
        sql += " ORDER BY adopter_id DESC"

        df = query(sql, params)
        st.dataframe(df, width="stretch")
        export_csv(df, "adopter_list.csv", "exp_adopter")

    with tab_add:
        with st.form("adopter_add_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            name = c1.text_input("姓名 *")
            phone = c2.text_input("手机号 *")
            id_card = st.text_input("身份证号")
            address = st.text_input("住址")
            family = st.text_area("家庭情况")

            if st.form_submit_button("保存"):
                if not name or not phone:
                    st.error("姓名和手机号不能为空")
                else:
                    execute(
                        "INSERT INTO adopter(name,phone,id_card,address,family_info) "
                        "VALUES (%s,%s,%s,%s,%s)",
                        (name, phone, id_card, address, family),
                    )
                    st.success("录入成功")
                    st.rerun()

    with tab_edit:
        ads = query("SELECT adopter_id, name, phone FROM adopter ORDER BY adopter_id")
        if ads.empty:
            st.info("暂无领养人数据")
            return

        opts = {
            f"{r['adopter_id']} | {r['name']} ({r['phone']})": r["adopter_id"]
            for _, r in ads.iterrows()
        }
        sel = st.selectbox("选择领养人", list(opts.keys()), key="ae_sel")
        aid = opts[sel]

        old = query("SELECT * FROM adopter WHERE adopter_id=%s", (aid,)).iloc[0]

        c1, c2 = st.columns(2)
        name = c1.text_input("姓名", safe_text(old.get("name")))
        phone = c2.text_input("手机号", safe_text(old.get("phone")))
        id_card = st.text_input("身份证号", safe_text(old.get("id_card")))
        address = st.text_input("住址", safe_text(old.get("address")))
        family = st.text_area("家庭情况", safe_text(old.get("family_info")))

        c1, c2 = st.columns(2)
        if c1.button("✅ 保存修改", key="adopter_update_btn"):
            execute(
                "UPDATE adopter SET name=%s,phone=%s,id_card=%s,address=%s,family_info=%s "
                "WHERE adopter_id=%s",
                (name, phone, id_card, address, family, aid),
            )
            st.success("已修改")
            st.rerun()

        if c2.button("🗑 删除该领养人", key="adopter_delete_btn"):
            execute("DELETE FROM adopter WHERE adopter_id=%s", (aid,))
            st.success("已删除")
            st.rerun()


# ==================== 健康记录 ====================
def page_health():
    st.header("💉 健康记录")
    tab_q, tab_add = st.tabs(["查询 / 删除", "录入"])

    pets = query("SELECT pet_id, name FROM pet ORDER BY pet_id")

    with tab_q:
        opts = ["全部"] + [f"{r['pet_id']} | {r['name']}" for _, r in pets.iterrows()]
        sel = st.selectbox("按宠物查询", opts, key="hq_pet")

        base = (
            "SELECT h.*, p.name AS pet_name FROM health_record h "
            "LEFT JOIN pet p ON h.pet_id=p.pet_id "
        )
        if sel == "全部":
            df = query(base + "ORDER BY h.health_id DESC")
        else:
            pid = int(sel.split("|")[0].strip())
            df = query(base + "WHERE h.pet_id=%s ORDER BY h.health_id DESC", (pid,))

        st.dataframe(df, width="stretch")
        export_csv(df, "health_record.csv", "exp_health")

        if not df.empty:
            hid = st.selectbox("选择要删除的记录", df["health_id"].tolist(), key="hd_id")
            if st.button("🗑 删除该记录", key="health_delete_btn"):
                execute("DELETE FROM health_record WHERE health_id=%s", (hid,))
                st.success("已删除")
                st.rerun()

    with tab_add:
        if pets.empty:
            st.warning("请先录入宠物")
            return

        pmap = {f"{r['pet_id']} | {r['name']}": r["pet_id"] for _, r in pets.iterrows()}
        with st.form("health_add_form", clear_on_submit=True):
            psel = st.selectbox("宠物 *", list(pmap.keys()))
            c1, c2 = st.columns(2)
            vaccine = c1.text_input("疫苗名称")
            vdate = c2.date_input("接种日期")
            c3, c4 = st.columns(2)
            hstatus = c3.text_input("健康状况", value="健康")
            remark = c4.text_input("备注")

            if st.form_submit_button("保存"):
                execute(
                    "INSERT INTO health_record(pet_id,vaccine_name,vaccine_date,health_status,remark) "
                    "VALUES (%s,%s,%s,%s,%s)",
                    (pmap[psel], vaccine, vdate, hstatus, remark),
                )
                st.success("录入成功")
                st.rerun()


# ==================== 领养申请 ====================
def page_application():
    st.header("📝 领养申请")
    tab_q, tab_add = st.tabs(["查询 / 审核 / 删除", "新增申请"])

    with tab_q:
        status = st.selectbox(
            "按状态查询",
            ["全部", "待审核", "通过", "拒绝"],
            key="ap_status"
        )

        sql = (
            "SELECT ap.*, p.name AS pet_name, a.name AS adopter_name "
            "FROM application ap "
            "LEFT JOIN pet p ON ap.pet_id=p.pet_id "
            "LEFT JOIN adopter a ON ap.adopter_id=a.adopter_id "
        )
        params = []
        if status != "全部":
            sql += "WHERE ap.status=%s "
            params.append(status)
        sql += "ORDER BY ap.app_id DESC"

        df = query(sql, params)
        st.dataframe(df, width="stretch")
        export_csv(df, "application_list.csv", "exp_app")

        # ===== 审核申请 =====
        if not df.empty:
            st.divider()
            st.subheader("审核申请")

            app_id = st.selectbox(
                "选择要审核的申请编号",
                df["app_id"].tolist(),
                format_func=lambda x: (
                    f"申请{x} - "
                    f"{df[df['app_id']==x]['pet_name'].values[0]} / "
                    f"{df[df['app_id']==x]['adopter_name'].values[0]}"
                ),
                key="ap_review_id"
            )

            new_status = st.selectbox(
                "审核结果",
                ["待审核", "通过", "拒绝"],
                key="ap_review_status"
            )
            note = st.text_input("审核备注", key="ap_review_note")

            if st.button("✅ 提交审核", key="ap_review_btn"):
                execute(
                    "UPDATE application SET status=%s, review_note=%s WHERE app_id=%s",
                    (new_status, note, app_id)
                )
                # 审核通过时同步把宠物状态改为已领养
                if new_status == "通过":
                    pet_row = query(
                        "SELECT pet_id FROM application WHERE app_id=%s",
                        (app_id,)
                    )
                    if not pet_row.empty:
                        pid = int(pet_row.iloc[0]["pet_id"])
                        execute(
                            "UPDATE pet SET status='已领养' WHERE pet_id=%s",
                            (pid,)
                        )
                st.success("审核状态已更新")
                st.rerun()

            # ===== 删除申请 =====
            st.divider()
            st.subheader("删除申请")
            del_id = st.selectbox(
                "选择要删除的申请编号",
                df["app_id"].tolist(),
                key="ap_del_id"
            )
            if st.button("🗑 确认删除申请", key="ap_del_btn"):
                execute("DELETE FROM application WHERE app_id=%s", (del_id,))
                st.success("申请已删除")
                st.rerun()

    with tab_add:
        pets = query("SELECT pet_id, name FROM pet WHERE status='待领养' ORDER BY pet_id")
        ads = query("SELECT adopter_id, name FROM adopter ORDER BY adopter_id")

        if pets.empty or ads.empty:
            st.warning("请先准备【待领养宠物】和【领养人】数据")
            return

        pmap = {f"{r['pet_id']} | {r['name']}": r["pet_id"] for _, r in pets.iterrows()}
        amap = {f"{r['adopter_id']} | {r['name']}": r["adopter_id"] for _, r in ads.iterrows()}

        with st.form("app_add_form", clear_on_submit=True):
            psel = st.selectbox("宠物 *", list(pmap.keys()))
            asel = st.selectbox("领养人 *", list(amap.keys()))
            adate = st.date_input("申请日期")
            reason = st.text_area("申请理由")

            if st.form_submit_button("提交申请"):
                execute(
                    "INSERT INTO application(pet_id,adopter_id,apply_date,reason,status) "
                    "VALUES (%s,%s,%s,%s,%s)",
                    (pmap[psel], amap[asel], adate, reason, "待审核"),
                )
                st.success("申请已提交")
                st.rerun()


# ==================== 领养记录 ====================
def page_record():
    st.header("📄 领养记录")
    tab_q, tab_add = st.tabs(["展示 / 查询", "新增记录"])

    with tab_q:
        c1, c2 = st.columns(2)
        handler = c1.text_input("经办人（模糊）", key="rq_handler")
        agr = c2.text_input("协议编号（模糊）", key="rq_agr")

        sql = (
            "SELECT r.record_id, r.adopt_date, r.agreement_no, r.handler, "
            "       p.name AS pet_name, a.name AS adopter_name, r.app_id "
            "FROM adoption_record r "
            "LEFT JOIN application ap ON r.app_id=ap.app_id "
            "LEFT JOIN pet p ON ap.pet_id=p.pet_id "
            "LEFT JOIN adopter a ON ap.adopter_id=a.adopter_id "
            "WHERE 1=1 "
        )
        params = []
        if handler:
            sql += "AND r.handler LIKE %s "
            params.append(f"%{handler}%")
        if agr:
            sql += "AND r.agreement_no LIKE %s "
            params.append(f"%{agr}%")
        sql += "ORDER BY r.record_id DESC"

        df = query(sql, params)
        st.dataframe(df, width="stretch")
        export_csv(df, "adoption_record.csv", "exp_record")

    with tab_add:
        apps = query(
            "SELECT ap.app_id, p.name AS pet_name, a.name AS adopter_name "
            "FROM application ap "
            "LEFT JOIN pet p ON ap.pet_id=p.pet_id "
            "LEFT JOIN adopter a ON ap.adopter_id=a.adopter_id "
            "WHERE ap.status='通过' "
            "AND NOT EXISTS (SELECT 1 FROM adoption_record r WHERE r.app_id=ap.app_id) "
            "ORDER BY ap.app_id DESC"
        )
        if apps.empty:
            st.warning("暂无【通过且未生成记录】的领养申请，请先审核申请")
            return

        amap = {
            f"{r['app_id']} | {r['pet_name']} → {r['adopter_name']}": r["app_id"]
            for _, r in apps.iterrows()
        }

        with st.form("record_add_form", clear_on_submit=True):
            asel = st.selectbox("关联申请 *", list(amap.keys()))
            c1, c2 = st.columns(2)
            adate = c1.date_input("领养日期")
            agreement = c2.text_input("协议编号 *")
            handler = st.text_input("经办人")

            if st.form_submit_button("保存"):
                if not agreement:
                    st.error("协议编号不能为空")
                else:
                    execute(
                        "INSERT INTO adoption_record(app_id,adopt_date,agreement_no,handler) "
                        "VALUES (%s,%s,%s,%s)",
                        (amap[asel], adate, agreement, handler),
                    )
                    st.success("保存成功")
                    st.rerun()


# ==================== 回访记录 ====================
def page_follow():
    st.header("🔍 回访记录")
    tab_q, tab_add = st.tabs(["按领养记录查询", "录入回访"])

    def _rec_list():
        """公共：查询领养记录（带宠物名/领养人名）"""
        return query(
            "SELECT r.record_id, p.name AS pet_name, a.name AS adopter_name "
            "FROM adoption_record r "
            "LEFT JOIN application ap ON r.app_id=ap.app_id "
            "LEFT JOIN pet p ON ap.pet_id=p.pet_id "
            "LEFT JOIN adopter a ON ap.adopter_id=a.adopter_id "
            "ORDER BY r.record_id DESC"
        )

    with tab_q:
        recs = _rec_list()
        if recs.empty:
            st.info("暂无领养记录")
            return

        opts = ["全部"] + [
            f"{r['record_id']} | {r['pet_name']} → {r['adopter_name']}"
            for _, r in recs.iterrows()
        ]
        sel = st.selectbox("选择领养记录", opts, key="fq_rec")

        sql = "SELECT f.* FROM follow_up f WHERE 1=1 "
        params = []
        if sel != "全部":
            rid = int(sel.split("|")[0].strip())
            sql += "AND f.record_id=%s "
            params.append(rid)
        sql += "ORDER BY f.follow_id DESC"

        df = query(sql, params)
        st.dataframe(df, width="stretch")
        export_csv(df, "follow_up.csv", "exp_follow")

    with tab_add:
        recs = _rec_list()
        if recs.empty:
            st.warning("暂无领养记录，无法录入回访")
            return

        rmap = {
            f"{r['record_id']} | {r['pet_name']} → {r['adopter_name']}": r["record_id"]
            for _, r in recs.iterrows()
        }

        with st.form("follow_add_form", clear_on_submit=True):
            rsel = st.selectbox("领养记录 *", list(rmap.keys()))
            c1, c2 = st.columns(2)
            fdate = c1.date_input("回访日期")
            person = c2.text_input("回访人")
            c3, c4 = st.columns(2)
            pstatus = c3.text_input("宠物状态", value="良好")
            conclusion = c4.text_input("回访结论")

            if st.form_submit_button("保存"):
                execute(
                    "INSERT INTO follow_up(record_id,follow_date,follow_person,pet_status,conclusion) "
                    "VALUES (%s,%s,%s,%s,%s)",
                    (rmap[rsel], fdate, person, pstatus, conclusion),
                )
                st.success("录入成功")
                st.rerun()


# ==================== 统计展示 ====================
def page_stats():
    st.header("📊 统计展示")

    total = int(query("SELECT COUNT(*) AS c FROM pet").iloc[0, 0])
    waiting = int(query("SELECT COUNT(*) AS c FROM pet WHERE status='待领养'").iloc[0, 0])
    adopted = int(query("SELECT COUNT(*) AS c FROM pet WHERE status='已领养'").iloc[0, 0])
    adopter_cnt = int(query("SELECT COUNT(*) AS c FROM adopter").iloc[0, 0])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("宠物总数", total)
    c2.metric("待领养", waiting)
    c3.metric("已领养", adopted)
    c4.metric("领养人总数", adopter_cnt)

    st.markdown("---")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("宠物品种分布")
        df_species = query("SELECT species, COUNT(*) AS 数量 FROM pet GROUP BY species ORDER BY 数量 DESC")
        st.dataframe(df_species, width="stretch")
        if not df_species.empty:
            st.bar_chart(df_species.set_index("species")["数量"])

    with col2:
        st.subheader("宠物状态分布")
        df_status = query("SELECT status, COUNT(*) AS 数量 FROM pet GROUP BY status")
        st.dataframe(df_status, width="stretch")
        if not df_status.empty:
            st.bar_chart(df_status.set_index("status")["数量"])

    st.markdown("---")

    col3, col4 = st.columns(2)
    with col3:
        st.subheader("领养申请状态统计")
        df_app = query("SELECT status, COUNT(*) AS 数量 FROM application GROUP BY status")
        st.dataframe(df_app, width="stretch")
        if not df_app.empty:
            st.bar_chart(df_app.set_index("status")["数量"])

    with col4:
        st.subheader("月度领养数量")
        df_month = query(
            "SELECT DATE_FORMAT(adopt_date, '%Y-%m') AS 月份, COUNT(*) AS 数量 "
            "FROM adoption_record GROUP BY 月份 ORDER BY 月份"
        )
        st.dataframe(df_month, width="stretch")
        if not df_month.empty:
            st.line_chart(df_month.set_index("月份")["数量"])


# ==================== 主程序 ====================
def main():
    st.set_page_config(page_title="宠物领养管理系统", page_icon="🐾", layout="wide")

    if not st.session_state.get("logged_in"):
        login_page()
        return

    st.sidebar.title("🐾 宠物领养管理")
    st.sidebar.caption(f"当前用户：{st.session_state.get('user', 'admin')}")

    menu = st.sidebar.radio(
        "导航菜单",
        ["首页", "宠物管理", "领养人管理", "健康记录",
         "领养申请", "领养记录", "回访记录", "统计展示"],
    )

    if st.sidebar.button("退出登录", width="stretch"):
        st.session_state["logged_in"] = False
        st.session_state.pop("_conn", None)
        st.rerun()

    pages = {
        "首页": page_home,
        "宠物管理": page_pet,
        "领养人管理": page_adopter,
        "健康记录": page_health,
        "领养申请": page_application,
        "领养记录": page_record,
        "回访记录": page_follow,
        "统计展示": page_stats,
    }
    pages[menu]()


if __name__ == "__main__":
    main()