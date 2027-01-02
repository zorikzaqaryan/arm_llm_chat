"""Streamlit UI: login, chat with sources, documents, users/access, account.

UI visibility is not a security boundary: every action is enforced again by the API.
Per-session state holds only the API client (with its token) and transient UI state.
No st.cache_data is used for private data.
"""

from __future__ import annotations

import os
import re
import time
import uuid
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import streamlit as st

from contracts.v1 import MessageOut, RunTimingsOut
from ui.client import ApiClient, ApiError

API_BASE_URL = os.environ.get("API_BASE_URL", "http://api:8000")
MIME = {"pdf": "application/pdf", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
STAGE_LABELS = {
    "accepted": "Հարցումն ընդունված է",
    "queued": "Սպասում է հերթում…",
    "retrieving": "Որոնում է փաստաթղթերում…",
    "generating": "Պատասխան է կազմում…",
    "validating": "Ստուգում է աղբյուրները…",
}
STATUS_LABELS = {
    "queued": "Հերթում",
    "processing": "Մշակվում է",
    "review": "Վերանայում է պահանջվում",
    "ready": "Պատրաստ է",
    "duplicate": "Կրկնօրինակ (ինդեքսավորված է բնօրինակը)",
    "failed": "Ձախողվեց",
}
ERROR_LABELS = {
    "service_unavailable": "Ծառայությունը ժամանակավորապես անհասանելի է։",
    "inference_unavailable": "Լեզվական մոդելը ժամանակավորապես անհասանելի է։",
    "embedding_unavailable": "Որոնման ծառայությունը ժամանակավորապես անհասանելի է։",
    "search_unavailable": "Որոնման ծառայությունը ժամանակավորապես անհասանելի է։",
    "busy": "Համակարգը զբաղված է։ Փորձեք մի փոքր ուշ։",
    "scope_changed": "Ձեր մուտքի իրավունքները կամ աղբյուրները փոխվեցին պատասխանի ընթացքում։ Կրկնեք հարցը։",
    "conversation_scope_unavailable": "Այս զրույցի գիտելիքների բազաներն այլևս հասանելի չեն։ Ընտրեք հասանելի բազա։",
    "knowledge_base_not_found": "Գիտելիքների բազան չի գտնվել։",
}
TIMING_LABELS = {
    "prepare": "Նախապատրաստում",
    "queue_wait": "Սպասում հերթում",
    "query_rewrite": "Հարցի վերաձևակերպում (LLM)",
    "embed_query": "Հարցի embedding",
    "vector_search": "Վեկտորային որոնում (Qdrant)",
    "lexical_search": "Բառային որոնում",
    "acl_check": "Մուտքի ստուգում և բեռնում",
    "rerank": "Վերադասակարգում",
    "context_expand": "Համատեքստի ընդլայնում",
    "prompt_pack": "Հուշման կազմում",
    "llm_generate": "Պատասխանի գեներացում (LLM)",
    "llm_repair": "Պատասխանի ուղղում (LLM)",
    "persist": "Ստուգում և պահպանում",
    "other": "Այլ (չչափված)",
    "total": "Ընդամենը",
}

st.set_page_config(page_title="Հայերեն փաստաթղթային զրույց", page_icon=None, layout="wide")

_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+\-!|<>~])")


def safe_md(text: str) -> str:
    """Escape Markdown so model/source text cannot inject links, images or HTML."""
    return _MD_SPECIAL.sub(r"\\\1", text).replace("\n", "  \n")


# ============================================================================ session


def api() -> ApiClient:
    if "api" not in st.session_state:
        st.session_state.api = ApiClient(API_BASE_URL)
    return st.session_state.api  # type: ignore[no-any-return]


def reset_session() -> None:
    client = st.session_state.get("api")
    if client is not None:
        client.close()
    for key in list(st.session_state.keys()):
        del st.session_state[key]


def show_error(exc: ApiError) -> None:
    message = ERROR_LABELS.get(exc.code, exc.message)
    ref = f" (հարցման համար՝ {exc.request_id})" if exc.request_id else ""
    st.error(f"{message}{ref}")


def handle_auth_loss(exc: ApiError) -> None:
    if exc.status == 401:
        reset_session()
        st.warning("Նիստն ավարտվել է։ Մուտք գործեք կրկին։")
        st.rerun()


# ============================================================================ login / password


def login_screen() -> None:
    st.title("Մուտք")
    with st.form("login", clear_on_submit=False):
        username = st.text_input("Օգտանուն")
        password = st.text_input("Գաղտնաբառ", type="password")
        submitted = st.form_submit_button("Մուտք գործել")
    if submitted:
        try:
            api().login(username, password)
            st.session_state.me = api().me()
            st.rerun()
        except ApiError as exc:
            show_error(exc)


def password_change_screen(forced: bool) -> None:
    st.subheader("Գաղտնաբառի փոփոխություն")
    if forced:
        st.info("Ձեր գաղտնաբառը ժամանակավոր է։ Շարունակելու համար սահմանեք նորը (առնվազն 12 նիշ)։")
    with st.form("pwd"):
        current = st.text_input("Ընթացիկ գաղտնաբառ", type="password")
        new = st.text_input("Նոր գաղտնաբառ", type="password")
        repeat = st.text_input("Կրկնեք նոր գաղտնաբառը", type="password")
        ok = st.form_submit_button("Պահպանել")
    if ok:
        if new != repeat:
            st.error("Գաղտնաբառերը չեն համընկնում։")
            return
        try:
            username = st.session_state.me.username
            api().change_password(current, new)
            api().login(username, new)
            st.session_state.me = api().me()
            st.success("Գաղտնաբառը փոխված է։")
            st.rerun()
        except ApiError as exc:
            show_error(exc)


# ============================================================================ sidebar


def sidebar() -> list[Any]:
    me = st.session_state.me
    with st.sidebar:
        st.markdown(f"**{safe_md(me.username)}** · {'մենեջեր' if me.role == 'manager' else 'հաճախորդ'}")
        expires = me.session_expires_at
        st.caption(f"Նիստն ավարտվում է՝ {expires.astimezone().strftime('%H:%M')}")
        if st.button("Ելք", use_container_width=True):
            api().logout()
            reset_session()
            st.rerun()
        st.divider()
        try:
            kbs = [k for k in api().knowledge_bases() if k.status == "active"]
        except ApiError as exc:
            handle_auth_loss(exc)
            show_error(exc)
            kbs = []
        if not kbs:
            st.info("Ձեզ հասանելի գիտելիքների բազաներ չկան։")
        selected = st.multiselect(
            "Գիտելիքների բազաներ", options=kbs, format_func=lambda k: k.title, default=list(kbs), key="kb_select"
        )
        if st.session_state.get("pending"):
            st.info("Պատասխանը պատրաստվում է… Կարող եք անցնել այլ ներդիր, գործընթացը կշարունակվի։")
        if st.button("Նոր զրույց", use_container_width=True, disabled=not selected):
            st.session_state.conversation_id = None
            st.session_state.pending = None
            st.session_state.open_chat = True
            st.rerun()
        st.caption("Իմ զրույցները")
        try:
            for conv in api().conversations()[:30]:
                label = conv.title or conv.created_at.astimezone().strftime("%Y-%m-%d %H:%M")
                open_col, delete_col = st.columns([5, 1])
                if open_col.button(label[:40], key=f"conv-{conv.id}", use_container_width=True):
                    st.session_state.conversation_id = conv.id
                    st.session_state.pending = None
                    st.session_state.confirm_delete_id = None
                    st.session_state.open_chat = True
                    st.rerun()
                if delete_col.button("✕", key=f"del-{conv.id}", help="Ջնջել զրույցը"):
                    st.session_state.confirm_delete_id = conv.id
                    st.rerun()
            pending_delete = st.session_state.get("confirm_delete_id")
            if pending_delete is not None:
                st.warning("Ջնջե՞լ այս զրույցը։ Այն կհեռացվի նաև տվյալների բազայից։")
                yes, no = st.columns(2)
                if yes.button("Ջնջել", key="confirm-del", type="primary", use_container_width=True):
                    try:
                        api().delete_conversation(pending_delete)
                    except ApiError as exc:
                        handle_auth_loss(exc)
                        show_error(exc)
                    else:
                        if st.session_state.get("conversation_id") == pending_delete:
                            st.session_state.conversation_id = None
                            st.session_state.pending = None
                        st.session_state.confirm_delete_id = None
                        st.rerun()
                if no.button("Չեղարկել", key="cancel-del", use_container_width=True):
                    st.session_state.confirm_delete_id = None
                    st.rerun()
        except ApiError as exc:
            show_error(exc)
    return selected


# ============================================================================ chat


def render_sources(msg: MessageOut) -> None:
    if not msg.sources:
        return
    with st.expander(f"Աղբյուրներ ({len(msg.sources)})"):
        for src in msg.sources:
            st.markdown(
                f"**[{src.marker}] {safe_md(src.title)}** — {safe_md(src.location)}"
                + ("" if src.is_current_version else " *(նախորդ տարբերակ)*")
            )
            st.text(src.excerpt)
            cols = st.columns(3)
            key = f"{msg.id}-{src.marker}"
            if src.pages and cols[0].button("Էջի նախադիտում", key=f"pv-{key}"):
                try:
                    png = api().page_png(src.document_id, src.version_id, src.pages[0])
                    st.image(png, caption=f"էջ {src.pages[0]}")
                except ApiError as exc:
                    show_error(exc)
            if cols[1].button("Պատրաստել ներբեռնումը", key=f"dlp-{key}"):
                try:
                    st.session_state[f"dl-{key}"] = api().source_bytes(src.document_id, src.version_id)
                except ApiError as exc:
                    show_error(exc)
            data = st.session_state.get(f"dl-{key}")
            if data:
                cols[2].download_button("Ներբեռնել", data=data, file_name=src.title, key=f"dl-btn-{key}")
            st.divider()


def render_message(msg: MessageOut) -> None:
    with st.chat_message("user" if msg.role == "user" else "assistant"):
        if msg.redacted:
            st.warning(msg.text)
            return
        if msg.role == "user" or not msg.paragraphs:
            st.markdown(safe_md(msg.text or "Պատասխանը դատարկ է։ Խնդրում եմ վերաձևակերպեք հարցը։"))
        else:
            for p in msg.paragraphs:
                markers = " ".join(f"[{s}]" for s in p.source_ids)
                st.markdown(safe_md(p.text) + (f" **{markers}**" if markers else ""))
        if msg.answer_status == "insufficient_evidence":
            st.caption("Բավարար ապացույց չի գտնվել ընտրված փաստաթղթերում։")
        for lim in msg.limitations:
            st.caption(f"Սահմանափակում՝ {lim}")
        render_sources(msg)
        if msg.timings and "metrics:read" in st.session_state.me.permissions:
            render_timings(msg.timings)
        if msg.role == "assistant":
            c1, c2, _ = st.columns([1, 1, 6])
            if c1.button("Օգտակար է", key=f"up-{msg.id}"):
                _feedback(msg.id, 1)
            if c2.button("Սխալ է", key=f"down-{msg.id}"):
                _feedback(msg.id, -1, "wrong")


def _secs(ms: int | None) -> str:
    return "—" if ms is None else f"{ms / 1000:.2f} վ"


def render_timings(t: RunTimingsOut) -> None:
    with st.expander(f"Ժամանակներ · {_secs(t.total_ms)}"):
        total = t.total_ms or 1
        rows = [
            {
                "Քայլ": TIMING_LABELS.get(s.stage, s.stage),
                "Ժամանակ": _secs(s.ms),
                "%": round(100 * s.ms / total, 1),
                "Կանչեր": s.calls,
            }
            for s in t.stages
        ]
        other = t.total_ms - sum(s.ms for s in t.stages)
        if other > 0:
            rows.append({"Քայլ": TIMING_LABELS["other"], "Ժամանակ": _secs(other), "%": round(100 * other / total, 1)})
        st.dataframe(rows, hide_index=True, use_container_width=True)
        for call in t.llm_calls:
            parts = [f"**{call.purpose}** · {safe_md(call.model)} · {_secs(call.duration_ms)}"]
            if call.load_ms is not None:
                parts.append(f"բեռնում {_secs(call.load_ms)}")
            if call.prompt_eval_ms is not None:
                parts.append(f"հուշում {call.prompt_tokens or 0} թոքեն / {_secs(call.prompt_eval_ms)}")
            if call.eval_ms is not None:
                parts.append(f"գեներացում {call.completion_tokens or 0} թոքեն / {_secs(call.eval_ms)}")
            if call.tokens_per_second is not None:
                parts.append(f"{call.tokens_per_second} թոքեն/վ")
            st.caption(" · ".join(parts))


def _feedback(message_id: UUID, rating: int, category: str | None = None) -> None:
    try:
        api().feedback(message_id, rating, category)
        st.toast("Շնորհակալություն արձագանքի համար։")
    except ApiError as exc:
        show_error(exc)


def run_question(conversation_id: UUID, question: str, key: UUID, kb_ids: list[UUID] | None = None) -> None:
    """Stream progress, show one validated answer. Interrupted streams recover via run ID."""
    run_id: UUID | None = None
    with st.chat_message("user"):
        st.markdown(safe_md(question))
    st.caption("Պատասխանի ձևավորումը կարող է տևել մեկ րոպեից (GPU) մինչև 10 րոպե (միայն CPU)։ Մի՛ փակեք էջը։")
    with st.spinner("Պատասխանը պատրաստվում է…"), st.status(STAGE_LABELS["accepted"], expanded=True) as status:
        try:
            for event in api().ask_stream(conversation_id, question, key, knowledge_base_ids=kb_ids):
                if event.run_id:
                    run_id = event.run_id
                    st.session_state.pending["run_id"] = event.run_id
                if event.type in STAGE_LABELS:
                    status.update(label=STAGE_LABELS[event.type])
                elif event.type == "answer":
                    status.update(label="Պատրաստ է", state="complete")
                elif event.type == "error":
                    status.update(label="Սխալ", state="error")
                    code = event.data.get("code", "error")
                    st.session_state.last_error = ApiError(
                        0, code, event.data.get("message", ""), event.data.get("request_id", "")
                    )
        except ApiError as exc:
            if exc.code == "stream_interrupted" and run_id is not None:
                status.update(label="Կապը վերականգնվում է…")
                _recover(run_id)
            else:
                st.session_state.last_error = exc
                status.update(label="Սխալ", state="error")
    st.session_state.pending = None


def _recover(run_id: UUID) -> None:
    for _ in range(120):
        try:
            run = api().run(run_id)
        except ApiError as exc:
            st.session_state.last_error = exc
            return
        if run.status != "running":
            return
        time.sleep(2)


def chat_page() -> None:
    selected = st.session_state.get("kb_select") or []
    conv_id: UUID | None = st.session_state.get("conversation_id")
    pending = st.session_state.get("pending")
    stale_scope = False
    st.title("Զրույց փաստաթղթերի հետ")
    if conv_id:
        try:
            detail = api().conversation(conv_id)
            active_ids = {k.id for k in api().knowledge_bases() if k.status == "active"}
            stale_scope = not (set(detail.conversation.knowledge_base_ids) & active_ids)
            if stale_scope:
                st.info(
                    "Այս զրույցի գիտելիքների բազաներն այլևս հասանելի չեն։ "
                    "Նախկին պատասխանները թաքցված են, եթե աղբյուրները ջնջվել են։ "
                    "Նոր հարցերը կորոնվեն ընտրված բազաներում։"
                )
            messages = list(detail.messages)
            if pending and pending.get("conversation_id") == conv_id:
                for i in range(len(messages) - 1, -1, -1):
                    if messages[i].role == "user" and messages[i].text == pending.get("question"):
                        del messages[i]
                        break
            for m in messages:
                render_message(m)
        except ApiError as exc:
            handle_auth_loss(exc)
            show_error(exc)
            st.session_state.conversation_id = None
            conv_id = None
    elif not selected:
        st.info("Ընտրեք գիտելիքների բազա ձախ վահանակում։")
    limit = st.session_state.me.limits.get("max_question_characters", 2000)
    can_ask = bool(selected) if (conv_id is None or stale_scope) else True
    question = st.chat_input(
        "Գրեք ձեր հարցը հայերենով…", max_chars=limit, disabled=not can_ask or bool(pending)
    )
    if question:
        try:
            kb_ids: list[UUID] | None = None
            if conv_id is None:
                conv = api().create_conversation([k.id for k in selected], title=question[:80])
                st.session_state.conversation_id = conv.id
                conv_id = conv.id
            elif stale_scope:
                kb_ids = [k.id for k in selected]
            # The idempotency key is created once per question and survives Streamlit reruns.
            st.session_state.pending = {
                "conversation_id": conv_id,
                "question": question,
                "key": uuid.uuid4(),
                "kb_ids": kb_ids,
            }
            st.rerun()
        except ApiError as exc:
            show_error(exc)


# ============================================================================ documents (manager)


def documents_page() -> None:
    me = st.session_state.me
    st.title("Փաստաթղթեր")
    try:
        kbs = api().knowledge_bases()
    except ApiError as exc:
        show_error(exc)
        return
    with st.expander("Նոր գիտելիքների բազա"):
        with st.form("new-kb"):
            title = st.text_input("Անվանում")
            desc = st.text_area("Նկարագրություն")
            if st.form_submit_button("Ստեղծել") and title.strip():
                try:
                    api().create_kb(title, desc)
                    st.rerun()
                except ApiError as exc:
                    show_error(exc)
    if not kbs:
        st.info("Դեռ գիտելիքների բազա չկա։")
        return
    kb = st.selectbox("Գիտելիքների բազա", kbs, format_func=lambda k: f"{k.title} ({k.status})")
    lim = me.limits
    st.caption(
        f"Սահմանաչափեր՝ մինչև {lim['max_upload_mib']} ՄԲ ֆայլ, {lim['max_document_pages']} էջ, "
        f"{lim['max_upload_batch_files']} ֆայլ մեկ անգամից։ Ձևաչափեր՝ PDF, DOCX։"
    )
    files = st.file_uploader(
        "Վերբեռնել փաստաթղթեր",
        type=["pdf", "docx"],
        accept_multiple_files=True,
        key=f"upl-{st.session_state.get('upload_nonce', 0)}",
    )
    if files and st.button("Վերբեռնել", type="primary"):
        if len(files) > lim["max_upload_batch_files"]:
            st.error("Չափազանց շատ ֆայլեր մեկ անգամից։")
        else:
            for f in files:
                if f.size > lim["max_upload_mib"] * 1024 * 1024:
                    st.error(f"{f.name}՝ չափազանց մեծ է։")
                    continue
                ext = f.name.rsplit(".", 1)[-1].lower()
                try:
                    res = api().upload(kb.id, f.name, f, MIME.get(ext, "application/octet-stream"))
                    st.success(f"{f.name}՝ {'արդեն վերբեռնված է' if res.duplicate else 'ընդունված է մշակման'}")
                except ApiError as exc:
                    st.error(f"{f.name}՝ {ERROR_LABELS.get(exc.code, exc.message)}")
            st.session_state.upload_nonce = st.session_state.get("upload_nonce", 0) + 1
    if st.button("Թարմացնել"):
        st.rerun()
    try:
        docs = api().documents(kb.id).items
    except ApiError as exc:
        show_error(exc)
        return
    if not docs:
        st.info("Այս բազայում փաստաթղթեր չկան։")
    for d in docs:
        latest = d.latest_version or d.current_version
        with st.container(border=True):
            cols = st.columns([4, 2, 1, 3])
            cols[0].markdown(f"**{safe_md(d.display_name)}**")
            cols[1].write(STATUS_LABELS.get(d.status, d.status))
            cols[2].write(f"{latest.page_count or '—'} էջ" if latest else "")
            if latest and latest.error_code:
                cols[3].caption(f"{latest.error_code}: {latest.error_message or ''}"[:200])
            if d.active_job_id:
                try:
                    job = api().job(d.active_job_id)
                    cols[3].caption(f"Փուլ՝ {job.stage} {job.progress.get('done', '')}/{job.progress.get('total', '')}")
                except ApiError:
                    pass
            a1, a2, a3, a4 = st.columns(4)
            if a1.button("Վերաինդեքսավորել", key=f"ri-{d.id}"):
                _action(api().reindex, d.id)
            confirm = a2.checkbox("Հաստատել ջնջումը", key=f"cd-{d.id}")
            if a2.button("Ջնջել", key=f"del-{d.id}", disabled=not confirm):
                _action(api().delete_document, d.id)
            new = a3.file_uploader("Նոր տարբերակ", type=["pdf", "docx"], key=f"nv-{d.id}", label_visibility="collapsed")
            if new is not None and a3.button("Վերբեռնել տարբերակը", key=f"nvb-{d.id}"):
                ext = new.name.rsplit(".", 1)[-1].lower()
                _action(api().upload_version, d.id, new.name, new, MIME.get(ext, "application/octet-stream"))
            if d.status == "review" and latest is not None:
                if a4.button("Վերանայել", key=f"rv-{d.id}"):
                    st.session_state.review = (d.id, latest.id)
    review = st.session_state.get("review")
    if review:
        review_panel(*review)


def _action(fn: Any, *args: Any, **kwargs: Any) -> None:
    try:
        fn(*args, **kwargs)
        st.success("Կատարված է։")
        st.rerun()
    except ApiError as exc:
        show_error(exc)


def review_panel(document_id: UUID, version_id: UUID) -> None:
    st.subheader("Դուրս բերված տեքստի վերանայում")
    try:
        pages = api().pages_text(document_id, version_id)
    except ApiError as exc:
        show_error(exc)
        return
    flagged = [p for p in pages if p.needs_review] or pages[:3]
    for p in flagged:
        with st.container(border=True):
            st.markdown(
                f"**Էջ {p.page_number}** · մեթոդ՝ {p.method} · "
                f"վստահություն՝ {p.quality.get('ocr_mean_confidence', '—')} · {', '.join(p.warnings)}"
            )
            left, right = st.columns(2)
            try:
                left.image(api().page_png(document_id, version_id, p.page_number))
            except ApiError as exc:
                left.warning(exc.message)
            right.text_area("Դուրս բերված տեքստ", p.text, height=400, key=f"txt-{p.page_number}", disabled=True)
            c1, c2, c3 = st.columns(3)
            dpi = c1.selectbox("DPI", [300, 400, 200], key=f"dpi-{p.page_number}")
            langs = c2.selectbox("Լեզուներ", ["hye", "hye+eng", "hye+rus", "hye+eng+rus"], key=f"lg-{p.page_number}")
            if c3.button("Կրկնել OCR-ը", key=f"ocr-{p.page_number}"):
                _action(api().retry_ocr, document_id, version_id, p.page_number, dpi, langs)
    if st.checkbox("Ստուգել եմ և ընդունում եմ դուրս բերված տեքստը ինդեքսավորման համար"):
        if st.button("Հաստատել և ինդեքսավորել", type="primary"):
            st.session_state.review = None
            _action(api().acknowledge_review, document_id, version_id)
    if st.button("Փակել"):
        st.session_state.review = None
        st.rerun()


# ============================================================================ users & access (manager)


def users_page() -> None:
    st.title("Օգտատերեր և մուտքի իրավունքներ")
    with st.expander("Նոր օգտատեր"):
        with st.form("new-user"):
            username = st.text_input("Օգտանուն (լատինատառ)")
            role = st.selectbox(
                "Դեր", ["client", "manager"], format_func=lambda r: {"client": "Հաճախորդ", "manager": "Մենեջեր"}[r]
            )
            if st.form_submit_button("Ստեղծել"):
                try:
                    created = api().create_user(username, role)
                    st.session_state.temp_password = (created.user.username, created.temporary_password)
                    st.rerun()
                except ApiError as exc:
                    show_error(exc)
    temp = st.session_state.pop("temp_password", None)
    if temp:
        st.warning(f"Ժամանակավոր գաղտնաբառ «{temp[0]}»-ի համար (ցուցադրվում է միայն մեկ անգամ). ")
        st.code(temp[1], language=None)
    try:
        users = api().users()
        kbs = api().knowledge_bases()
    except ApiError as exc:
        show_error(exc)
        return
    me = st.session_state.me
    for u in users:
        with st.container(border=True):
            cols = st.columns([3, 2, 2, 2, 2])
            cols[0].markdown(f"**{safe_md(u.username)}** · {u.role}" + ("" if u.is_active else " · *անջատված*"))
            if u.id == me.user_id:
                cols[1].caption("դուք")
                continue
            if cols[1].button("Անջատել" if u.is_active else "Միացնել", key=f"act-{u.id}"):
                _action(api().update_user, u.id, is_active=not u.is_active)
            if cols[2].button("Վերականգնել գաղտնաբառը", key=f"rp-{u.id}"):
                try:
                    res = api().update_user(u.id, reset_password=True)
                    st.session_state.temp_password = (u.username, res.temporary_password)
                    st.rerun()
                except ApiError as exc:
                    show_error(exc)
    st.subheader("Գիտելիքների բազաների հասանելիություն")
    if not kbs:
        return
    kb = st.selectbox("Բազա", kbs, format_func=lambda k: k.title, key="grant-kb")
    clients = [u for u in users if u.role == "client"]
    try:
        grants = {g.user_id for g in api().grants(kb.id)}
    except ApiError as exc:
        show_error(exc)
        return
    st.caption("Մենեջերները տեսնում են իրենց աշխատատարածքի բոլոր ակտիվ բազաները։ Հաճախորդները՝ միայն տրամադրվածները։")
    for u in clients:
        cols = st.columns([3, 2, 2])
        cols[0].write(u.username)
        if u.id in grants:
            confirm = cols[1].checkbox("Հաստատել հետկանչը", key=f"cr-{kb.id}-{u.id}")
            if cols[2].button("Հետ կանչել", key=f"rv-{kb.id}-{u.id}", disabled=not confirm):
                _action(api().revoke, kb.id, u.id)
        elif cols[2].button("Տրամադրել", key=f"gr-{kb.id}-{u.id}"):
            _action(api().grant, kb.id, u.id)


# ============================================================================ performance (manager)


def performance_page() -> None:
    st.title("Արագագործություն")
    st.caption("Հարցումների ժամանակների բաշխումն ըստ քայլերի։ Ցուցադրվում են միայն տևողություններ, ոչ բովանդակություն։")
    hours = st.selectbox("Ժամանակահատված", [1, 24, 24 * 7, 24 * 30], index=1, format_func=lambda h: f"{h} ժամ")
    try:
        data = api().chat_latency(hours)
    except ApiError as exc:
        show_error(exc)
        return
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Հարցումներ", data.runs)
    c2.metric("Հաջողված", data.by_status.get("succeeded", 0))
    c3.metric("Մեդիան (p50)", _secs(data.total.p50_ms))
    c4.metric("p95", _secs(data.total.p95_ms))
    if not data.stages:
        st.info("Այս ժամանակահատվածում չափված հարցումներ չկան։")
        return
    st.subheader("Ըստ քայլերի (հաջողված հարցումներ)")
    st.dataframe(
        [
            {
                "Քայլ": TIMING_LABELS.get(s.stage, s.stage),
                "p50": _secs(s.p50_ms),
                "p95": _secs(s.p95_ms),
                "max": _secs(s.max_ms),
                "Ընդհանուր ժամանակի %": round(100 * s.share, 1),
                "n": s.n,
            }
            for s in data.stages
        ],
        hide_index=True,
        use_container_width=True,
    )
    st.bar_chart(
        {TIMING_LABELS.get(s.stage, s.stage): (s.p50_ms or 0) / 1000 for s in data.stages},
        horizontal=True,
        x_label="p50, վայրկյան",
    )
    st.subheader("Վերջին հարցումները")
    for r in data.recent:
        slowest = max(r.timings.stages, key=lambda s: s.ms, default=None)
        label = (
            f"{r.created_at.astimezone():%m-%d %H:%M:%S} · {r.status}"
            + (f" ({r.error_code})" if r.error_code else "")
            + f" · {_secs(r.timings.total_ms)}"
            + (f" · ամենադանդաղը՝ {TIMING_LABELS.get(slowest.stage, slowest.stage)}" if slowest else "")
        )
        st.caption(label)
        render_timings(r.timings)


# ============================================================================ account


def account_page() -> None:
    st.title("Հաշիվ")
    password_change_screen(forced=False)
    st.subheader("Իմ արձագանքները")
    try:
        rows = api().my_feedback()
    except ApiError as exc:
        show_error(exc)
        return
    if not rows:
        st.caption("Արձագանքներ դեռ չկան։")
    for r in rows:
        st.write(
            f"{'+' if r['rating'] > 0 else '−'} {r.get('category') or ''} {r.get('comment') or ''}"
            f" · {datetime.fromisoformat(r['created_at']).astimezone(UTC):%Y-%m-%d}"
        )


# ============================================================================ main


def main() -> None:
    if not api().authenticated or "me" not in st.session_state:
        login_screen()
        return
    try:
        st.session_state.me = api().me()
    except ApiError as exc:
        reset_session()
        if exc.status == 401:
            st.warning("Նիստն ավարտվել է։ Մուտք գործեք կրկին։")
        else:
            show_error(exc)
        login_screen()
        return
    me = st.session_state.me
    if me.must_change_password:
        password_change_screen(forced=True)
        return
    sidebar()
    chat = st.Page(chat_page, title="Զրույց", url_path="chat", default=True)
    pages = [chat]
    if "document:write" in me.permissions:
        pages.append(st.Page(documents_page, title="Փաստաթղթեր", url_path="documents"))
    if "user:manage" in me.permissions:
        pages.append(st.Page(users_page, title="Օգտատերեր", url_path="users"))
    if "metrics:read" in me.permissions:
        pages.append(st.Page(performance_page, title="Արագագործություն", url_path="performance"))
    pages.append(st.Page(account_page, title="Հաշիվ", url_path="account"))
    nav = st.navigation(pages)
    if st.session_state.pop("open_chat", False):
        st.switch_page(chat)
    nav.run()
    err = st.session_state.pop("last_error", None)
    if err is not None:
        show_error(err)
    pending = st.session_state.get("pending")
    if pending and pending.get("conversation_id"):
        run_question(
            pending["conversation_id"],
            pending["question"],
            pending["key"],
            pending.get("kb_ids"),
        )
        st.rerun()


main()
