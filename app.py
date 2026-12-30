# -*- coding: utf-8 -*-
import os
import streamlit as st
import pymysql
import pandas as pd
from datetime import date


def get_db_config():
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
                "connect_timeout": 10,
                "autocommit": True,
            }
    except Exception:
        pass

    if os.environ.get("DB_HOST"):
        return {
            "host": os.environ["DB_HOST"],
            "port": int(os.environ.get("DB_PORT", 3306)),
            "user": os.environ["DB_USER"],
            "password": os.environ["DB_PASSWORD"],
            "database": os.environ.get("DB_NAME", "pet_adoption"),
            "charset": "utf8mb4",
            "cursorclass": pymysql.cursors.DictCursor,
            "connect_timeout": 10,
            "autocommit": True,
        }

    return {
        "host": "localhost",
        "port": 3306,
        "user": "root",
        "password": "036227",
        "database": "pet_adoption",
        "charset": "utf8mb4",
        "cursorclass": pymysql.cursors.DictCursor,
        "connect_timeout": 10,
        "autocommit": True,
    }


def query(sql, params=None):
    conn = pymysql.connect(**get_db_config())
    try:
        with conn.cursor() as cur:
            if params:
                cur.execute(sql, params)
            else:
                cur.execute(sql)
            rows = cur.fetchall()
        return pd.DataFrame(rows) if rows else pd.DataFrame()
    finally:
        conn.close()


def execute(sql, params=None):
    try:
        conn = pymysql.connect(**get_db_config())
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
    if df.empty:
        return
    st.download_button(
        "📥 导出 CSV",
        data=df.to_csv(index=False).encode("utf-8-sig"),
        file_name=filename,
        mime="text/csv",
        key=key,
    )


def safe_text(v):
    if v is None:
        return ""
    if isinstance(v, float) and pd.isna(v):
        return ""
    return str(v)


def login_page():
    st.title("🐾 宠物领养管理系统")
    st.caption("管理员：admin / 123456    普通用户：user1 / 123456")
    with st.form("login_form"):
        u = st.text_input("用户名")
        p = st.text_input("密码", type="password")
        if st.form_submit_button("登录"):
            df = query(
                "SELECT user_id, username, password, role, adopter_id "
                "FROM sys_user WHERE username=%s AND password=%s",
                (u, p)
            )
            if df.empty:
                st.error("用户名或密码错误")
            else:
                row = df.iloc[0]
                aid = row.get("adopter_id")
                if aid is not None and pd.isna(aid):
                    aid = None
                elif aid is not None:
                    aid = int(aid)

                st.session_state["logged_in"] = True
                st.session_state["user"] = row["username"]
                st.session_state["role"] = row["role"] or "管理员"
                st.session_state["adopter_id"] = aid
                st.rerun()


def page_home():
    st.title("🐾 宠物领养管理系统")
    role = st.session_state.get("role", "管理员")

    if role == "管理员":
        st.markdown("欢迎使用宠物领养管理系统，请在左侧选择功能模块。")

        total = int(query("SELECT COUNT(*) AS c FROM pet").iloc[0, 0])
        waiting = int(query("SELECT COUNT(*) AS c FROM pet WHERE status='待领养'").iloc[0, 0])
        adopted = int(query("SELECT COUNT(*) AS c FROM pet WHERE status='已领养'").iloc[0, 0])
        fostering = int(query("SELECT COUNT(*) AS c FROM pet WHERE status='寄养'").iloc[0, 0])
        pending = int(query("SELECT COUNT(*) AS c FROM application WHERE status='待审核'").iloc[0, 0])

        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("宠物总数", total)
        c2.metric("待领养", waiting)
        c3.metric("已领养", adopted)
        c4.metric("寄养", fostering)
        c5.metric("待审核申请", pending)
    else:
        aid = st.session_state.get("adopter_id")
        st.markdown(f"欢迎，{st.session_state.get('user')}。你可以在左侧维护本人资料并提交领养申请。")
        waiting = int(query("SELECT COUNT(*) AS c FROM pet WHERE status='待领养'").iloc[0, 0])
        my_count = int(query("SELECT COUNT(*) AS c FROM application WHERE adopter_id=%s", (aid,)).iloc[0, 0]) if aid else 0
        my_pass = int(query("SELECT COUNT(*) AS c FROM application WHERE adopter_id=%s AND status='通过'", (aid,)).iloc[0, 0]) if aid else 0
        c1, c2, c3 = st.columns(3)
        c1.metric("待领养宠物", waiting)
        c2.metric("我的申请数", my_count)
        c3.metric("我的已通过申请", my_pass)


def page_pet():
    st.header("🐶 宠物管理")
    tab_q, tab_add, tab_edit = st.tabs(["查询", "录入", "修改状态 / 删除"])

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

    with tab_edit:
        pets = query("SELECT pet_id, name, status FROM pet ORDER BY pet_id")
        if pets.empty:
            st.info("暂无宠物数据")
            return
        opts = {f"{r['pet_id']} | {r['name']} ({r['status']})": r["pet_id"] for _, r in pets.iterrows()}
        sel = st.selectbox("选择宠物", list(opts.keys()), key="pe_sel")
        pid = opts[sel]
        new_status = st.selectbox("修改状态为", ["待领养", "已领养", "寄养"], key="pe_status")
        c1, c2 = st.columns(2)
        if c1.button("✅ 更新状态"):
            execute("UPDATE pet SET status=%s WHERE pet_id=%s", (new_status, pid))
            st.success("状态已更新")
            st.rerun()
        if c2.button("🗑 删除该宠物"):
            execute("DELETE FROM pet WHERE pet_id=%s", (pid,))
            st.success("已删除")
            st.rerun()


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
        opts = {f"{r['adopter_id']} | {r['name']} ({r['phone']})": r["adopter_id"] for _, r in ads.iterrows()}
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
        if c1.button("✅ 保存修改"):
            execute(
                "UPDATE adopter SET name=%s,phone=%s,id_card=%s,address=%s,family_info=%s "
                "WHERE adopter_id=%s",
                (name, phone, id_card, address, family, aid),
            )
            st.success("已修改")
            st.rerun()
        if c2.button("🗑 删除该领养人"):
            execute("DELETE FROM adopter WHERE adopter_id=%s", (aid,))
            st.success("已删除")
            st.rerun()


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
            if st.button("🗑 删除该记录"):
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


def page_application():
    st.header("📝 领养申请")
    tab_q, tab_add = st.tabs(["查询 / 审核 / 删除", "新增申请"])

    with tab_q:
        status = st.selectbox("按状态查询", ["全部", "待审核", "通过", "拒绝"], key="ap_status")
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

        if not df.empty:
            st.divider()
            st.subheader("审核申请")
            app_id = st.selectbox(
                "选择要审核的申请编号",
                df["app_id"].tolist(),
                format_func=lambda x: f"申请{x} - {df[df['app_id']==x]['pet_name'].values[0]} / {df[df['app_id']==x]['adopter_name'].values[0]}",
                key="ap_review_id"
            )
            new_status = st.selectbox("审核结果", ["待审核", "通过", "拒绝"], key="ap_review_status")
            note = st.text_input("审核备注", key="ap_review_note")
            if st.button("✅ 提交审核", key="ap_review_btn"):
                execute(
                    "UPDATE application SET status=%s, review_note=%s WHERE app_id=%s",
                    (new_status, note, app_id)
                )
                if new_status == "通过":
                    pet_row = query("SELECT pet_id FROM application WHERE app_id=%s", (app_id,))
                    if not pet_row.empty:
                        pid = int(pet_row.iloc[0]["pet_id"])
                        execute("UPDATE pet SET status='已领养' WHERE pet_id=%s", (pid,))
                st.success("审核状态已更新")
                st.rerun()

            st.divider()
            st.subheader("删除申请")
            del_id = st.selectbox("选择要删除的申请编号", df["app_id"].tolist(), key="ap_del_id")
            if st.button("🗑 确认删除申请", key="ap_del_btn"):
                execute("DELETE FROM application WHERE app_id=%s", (del_id,))
                st.success("申请已删除")
                st.rerun()

    with tab_add:
        pets = query("SELECT pet_id, name FROM pet WHERE status='待领养' ORDER BY pet_id")
        ads = query("SELECT adopter_id, name FROM adopter ORDER BY adopter_id")
        if pets.empty or ads.empty:
            st.warning("请先准备待领养宠物和领养人数据")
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
                    "VALUES (%s,%s,%s,%s,'待审核')",
                    (pmap[psel], amap[asel], adate, reason),
                )
                st.success("申请已提交")
                st.rerun()


def page_record():
    st.header("📄 领养记录")
    tab_q, tab_add = st.tabs(["展示 / 查询", "新增记录"])

    with tab_q:
        c1, c2 = st.columns(2)
        handler = c1.text_input("经办人（模糊）", key="rq_handler")
        agr = c2.text_input("协议编号（模糊）", key="rq_agr")
        sql = (
            "SELECT r.record_id, r.adopt_date, r.agreement_no, r.handler, "
            "p.name AS pet_name, a.name AS adopter_name, r.app_id "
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
            st.warning("暂无【通过且未生成记录】的领养申请")
            return
        amap = {f"{r['app_id']} | {r['pet_name']} → {r['adopter_name']}": r["app_id"] for _, r in apps.iterrows()}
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


def page_follow():
    st.header("🔍 回访记录")
    tab_q, tab_add = st.tabs(["按领养记录查询", "录入回访"])

    def _rec_list():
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
        opts = ["全部"] + [f"{r['record_id']} | {r['pet_name']} → {r['adopter_name']}" for _, r in recs.iterrows()]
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
        rmap = {f"{r['record_id']} | {r['pet_name']} → {r['adopter_name']}": r["record_id"] for _, r in recs.iterrows()}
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


def page_stats():
    st.header("📊 统计展示")
    total = int(query("SELECT COUNT(*) AS c FROM pet").iloc[0, 0])
    waiting = int(query("SELECT COUNT(*) AS c FROM pet WHERE status='待领养'").iloc[0, 0])
    adopted = int(query("SELECT COUNT(*) AS c FROM pet WHERE status='已领养'").iloc[0, 0])
    fostering = int(query("SELECT COUNT(*) AS c FROM pet WHERE status='寄养'").iloc[0, 0])
    adopter_cnt = int(query("SELECT COUNT(*) AS c FROM adopter").iloc[0, 0])

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("宠物总数", total)
    c2.metric("待领养", waiting)
    c3.metric("已领养", adopted)
    c4.metric("寄养", fostering)
    c5.metric("领养人总数", adopter_cnt)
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


def page_user_pets():
    st.header("🐶 待领养宠物")
    c1, c2 = st.columns(2)
    name = c1.text_input("名称（模糊）", key="up_name")
    species = c2.text_input("品种（模糊）", key="up_species")
    sql = "SELECT pet_id, name, species, sex, age, health_status, status, intake_date FROM pet WHERE status='待领养'"
    params = []
    if name:
        sql += " AND name LIKE %s"
        params.append(f"%{name}%")
    if species:
        sql += " AND species LIKE %s"
        params.append(f"%{species}%")
    sql += " ORDER BY pet_id DESC"
    df = query(sql, params)
    st.dataframe(df, width="stretch")
    export_csv(df, "waiting_pets.csv", "exp_waiting")


def page_my_profile():
    st.header("🙋 我的资料")
    aid = st.session_state.get("adopter_id")
    if not aid:
        st.warning("当前账号未绑定领养人资料，请联系管理员。")
        return
    df = query("SELECT * FROM adopter WHERE adopter_id=%s", (aid,))
    if df.empty:
        st.warning("未找到对应领养人资料")
        return
    old = df.iloc[0]
    c1, c2 = st.columns(2)
    name = c1.text_input("姓名", safe_text(old.get("name")))
    phone = c2.text_input("手机号", safe_text(old.get("phone")))
    id_card = st.text_input("身份证号", safe_text(old.get("id_card")))
    address = st.text_input("住址", safe_text(old.get("address")))
    family = st.text_area("家庭情况", safe_text(old.get("family_info")))
    if st.button("✅ 保存我的资料"):
        execute(
            "UPDATE adopter SET name=%s,phone=%s,id_card=%s,address=%s,family_info=%s "
            "WHERE adopter_id=%s",
            (name, phone, id_card, address, family, aid),
        )
        st.success("资料已更新")
        st.rerun()


def page_my_applications():
    st.header("📝 我的申请")
    aid = st.session_state.get("adopter_id")
    if not aid:
        st.warning("当前账号未绑定领养人资料，请联系管理员。")
        return
    df = query(
        "SELECT ap.app_id, p.name AS pet_name, ap.apply_date, ap.reason, ap.status, ap.review_note "
        "FROM application ap "
        "LEFT JOIN pet p ON ap.pet_id=p.pet_id "
        "WHERE ap.adopter_id=%s ORDER BY ap.app_id DESC",
        (aid,)
    )
    st.dataframe(df, width="stretch")
    export_csv(df, "my_applications.csv", "exp_my_app")


def page_submit_application():
    st.header("➕ 提交领养申请")
    aid = st.session_state.get("adopter_id")
    if not aid:
        st.warning("当前账号未绑定领养人资料，请联系管理员。")
        return
    pets = query("SELECT pet_id, name, species FROM pet WHERE status='待领养' ORDER BY pet_id")
    if pets.empty:
        st.info("暂无待领养宠物")
        return
    pmap = {f"{r['pet_id']} | {r['name']} ({r['species']})": r["pet_id"] for _, r in pets.iterrows()}
    with st.form("user_app_form", clear_on_submit=True):
        psel = st.selectbox("选择待领养宠物 *", list(pmap.keys()))
        adate = st.date_input("申请日期", value=date.today())
        reason = st.text_area("申请理由")
        if st.form_submit_button("提交申请"):
            execute(
                "INSERT INTO application(pet_id,adopter_id,apply_date,reason,status) "
                "VALUES (%s,%s,%s,%s,'待审核')",
                (pmap[psel], aid, adate, reason),
            )
            st.success("申请已提交，等待管理员审核")
            st.rerun()


def main():
    st.set_page_config(page_title="宠物领养管理系统", page_icon="🐾", layout="wide")

    if not st.session_state.get("logged_in"):
        login_page()
        return

    role = st.session_state.get("role", "管理员")
    st.sidebar.title("🐾 宠物领养管理")
    st.sidebar.caption(f"当前用户：{st.session_state.get('user')}（{role}）")

    if role == "管理员":
        menu = st.sidebar.radio(
            "导航菜单",
            ["首页", "宠物管理", "领养人管理", "健康记录", "领养申请", "领养记录", "回访记录", "统计展示"],
        )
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
    else:
        menu = st.sidebar.radio(
            "导航菜单",
            ["首页", "待领养宠物", "我的资料", "我的申请", "提交申请"],
        )
        pages = {
            "首页": page_home,
            "待领养宠物": page_user_pets,
            "我的资料": page_my_profile,
            "我的申请": page_my_applications,
            "提交申请": page_submit_application,
        }

    if st.sidebar.button("退出登录", width="stretch"):
        st.session_state.clear()
        st.rerun()

    pages[menu]()


if __name__ == "__main__":
    main()
