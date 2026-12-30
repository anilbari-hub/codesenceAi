"""CodeSense AI — Streamlit entrypoint."""

from __future__ import annotations

import streamlit as st

from src.ai.reviewer import AIReviewError, run_ai_review
from src.analyzers.language import detect_language, validate_input
from src.analyzers.syntax import check_syntax
from src.auth import AuthUser
from src.config import (
    LANGUAGE_LABELS,
    MAX_CODE_CHARS,
    MAX_CODE_LINES,
    REVIEW_DEPTHS,
    SUPPORTED_LANGUAGES,
    get_settings,
)
from src.db import init_db, log_activity
from src.models import FullReviewResult
from src.samples import SAMPLE_BUGGY_CODE
from src.scoring.calculator import calculate_quality_scores
from src.ui.components import (
    render_activity_tab,
    render_explanation_tab,
    render_header,
    render_issues_tab,
    render_optimized_code_tab,
    render_score_dashboard,
    render_unit_tests_tab,
)
from src.ui.login import render_login_page
from src.ui.mock_data import get_mock_review
from src.ui.styles import CUSTOM_CSS

st.set_page_config(
    page_title="CodeSense AI — Code Review & Bug Detection",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def _init_state() -> None:
    if "auth_user" not in st.session_state:
        st.session_state.auth_user = None
    if "code_input" not in st.session_state:
        st.session_state.code_input = SAMPLE_BUGGY_CODE["python"]
    if "uploaded_filename" not in st.session_state:
        st.session_state.uploaded_filename = None
    if "review_result" not in st.session_state:
        st.session_state.review_result = None


_init_state()
init_db()

if st.session_state.auth_user is None:
    authenticated_user = render_login_page()
    if authenticated_user is not None:
        st.session_state.auth_user = authenticated_user
        st.rerun()
    st.stop()

current_user: AuthUser = st.session_state.auth_user

# Sidebar controls
with st.sidebar:
    role_tag = "Guest Session" if current_user.is_guest else "Signed In"
    st.markdown(
        f"""
        <div class="cs-user-card">
            <div style="font-size:0.72rem; text-transform:uppercase; letter-spacing:0.05em; color:#67E8F9; font-weight:700;">{role_tag}</div>
            <div style="font-size:0.98rem; font-weight:700; color:#F1F5F9; margin-top:0.15rem;">{current_user.username}</div>
            <div style="font-size:0.78rem; color:#94A3B8;">{current_user.email}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Sign Out", use_container_width=True):
        log_activity(current_user.email, current_user.username, "sign_out", details="Signed out")
        st.session_state.auth_user = None
        st.session_state.review_result = None
        st.rerun()

    st.divider()
    st.markdown("### Review Settings")
    language_choice = st.selectbox(
        "Language",
        options=["Auto-detect", *SUPPORTED_LANGUAGES],
        format_func=lambda x: x if x == "Auto-detect" else LANGUAGE_LABELS[x],
    )
    review_depth = st.radio("Review Depth", options=REVIEW_DEPTHS, index=1)

    st.divider()
    st.markdown("### API & Mode")
    default_settings = get_settings()
    use_mock_mode = st.toggle(
        "Demo Mode (Mock Data)",
        value=not bool(default_settings.api_key),
        help="Uses built-in realistic mock reviews when no OpenAI API key is set.",
    )
    api_key_override = st.text_input(
        "OpenAI API Key (optional override)",
        type="password",
        placeholder="Uses OPENAI_API_KEY env / secrets",
    )
    model_override = st.text_input(
        "Model Name (optional override)",
        placeholder="e.g. gpt-4o-mini",
    )

    settings = get_settings(api_key_override, model_override)
    st.caption(f"Model: `{settings.model}` · Max: {MAX_CODE_CHARS:,} chars / {MAX_CODE_LINES} lines")

mode_badge = "Demo Mode (Mock)" if use_mock_mode else f"Live AI · {settings.model}"
render_header(mode_badge)

# Input section
col_upload, col_samples = st.columns([1.2, 1.8], gap="medium")

with col_upload:
    uploaded_file = st.file_uploader(
        "Upload a .py, .js, or .ts file",
        type=["py", "js", "ts"],
        help=f"Maximum {MAX_CODE_CHARS:,} characters and {MAX_CODE_LINES} lines.",
    )
    if uploaded_file is not None:
        raw_bytes = uploaded_file.getvalue()
        try:
            decoded = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            st.error("Unsupported file encoding. Please upload a UTF-8 text file.")
        else:
            st.session_state.code_input = decoded
            st.session_state.uploaded_filename = uploaded_file.name

with col_samples:
    st.markdown("**Load sample buggy code**")
    s_py, s_js, s_ts = st.columns(3)
    if s_py.button("Sample Python", use_container_width=True):
        st.session_state.code_input = SAMPLE_BUGGY_CODE["python"]
        st.session_state.uploaded_filename = "sample.py"
        st.session_state.review_result = None
    if s_js.button("Sample JavaScript", use_container_width=True):
        st.session_state.code_input = SAMPLE_BUGGY_CODE["javascript"]
        st.session_state.uploaded_filename = "sample.js"
        st.session_state.review_result = None
    if s_ts.button("Sample TypeScript", use_container_width=True):
        st.session_state.code_input = SAMPLE_BUGGY_CODE["typescript"]
        st.session_state.uploaded_filename = "sample.ts"
        st.session_state.review_result = None

code_text = st.text_area(
    "Code Editor",
    key="code_input",
    height=290,
    placeholder="Paste Python, JavaScript, or TypeScript code here...",
    label_visibility="collapsed",
)

detected_lang = (
    detect_language(code_text, st.session_state.uploaded_filename)
    if language_choice == "Auto-detect"
    else language_choice
)

with st.expander("Highlighted Preview (with line numbers)", expanded=False):
    if code_text.strip():
        st.code(code_text, language=detected_lang, line_numbers=True)
    else:
        st.info("Paste or upload code above to preview syntax highlighting.")

act_col, info_col = st.columns([1, 2.5], vertical_alignment="center")
with act_col:
    review_clicked = st.button("Review Code", type="primary", use_container_width=True)
with info_col:
    line_count = len(code_text.splitlines()) if code_text else 0
    st.caption(
        f"Detected language: **{LANGUAGE_LABELS[detected_lang]}** · "
        f"Depth: **{review_depth}** · {len(code_text):,} chars · {line_count} lines"
    )

if review_clicked:
    is_valid, validation_error = validate_input(code_text, st.session_state.uploaded_filename)
    if not is_valid:
        st.error(validation_error)
    else:
        with st.status("Running CodeSense review...", expanded=True) as status:
            st.write("1. Checking syntax with tree-sitter...")
            syntax_issues = check_syntax(code_text, detected_lang)

            if use_mock_mode:
                st.write("2. Generating demo review (Mock Mode)...")
                mock_res = get_mock_review(detected_lang)
                overall, cat_scores = calculate_quality_scores(syntax_issues, mock_res.issues)
                final_result = mock_res.model_copy(
                    update={
                        "syntax_issues": syntax_issues,
                        "overall_score": overall,
                        "category_scores": cat_scores,
                    }
                )
                st.session_state.review_result = final_result
                log_activity(
                    current_user.email,
                    current_user.username,
                    "review_code",
                    language=detected_lang,
                    review_depth=review_depth,
                    overall_score=overall,
                    syntax_error_count=len(syntax_issues),
                    issue_count=len(final_result.issues),
                    used_mock=True,
                    code_chars=len(code_text),
                    details=f"Demo review ({detected_lang})",
                )
                status.update(label="Demo review complete", state="complete", expanded=False)
            else:
                st.write(f"2. Calling OpenAI ({settings.model}) for {review_depth} review...")
                try:
                    ai_payload = run_ai_review(
                        code=code_text,
                        language=detected_lang,
                        review_depth=review_depth,
                        syntax_issues=syntax_issues,
                        settings=settings,
                    )
                except AIReviewError as exc:
                    status.update(label="Review failed", state="error", expanded=True)
                    st.error(str(exc))
                else:
                    st.write("3. Calculating deterministic quality score...")
                    overall, cat_scores = calculate_quality_scores(syntax_issues, ai_payload.issues)
                    final_result = FullReviewResult(
                        language=detected_lang,
                        syntax_issues=syntax_issues,
                        issues=ai_payload.issues,
                        optimized_code=ai_payload.optimized_code,
                        improvements=ai_payload.improvements,
                        explanation=ai_payload.explanation,
                        unit_tests=ai_payload.unit_tests,
                        test_framework=ai_payload.test_framework,
                        overall_score=overall,
                        category_scores=cat_scores,
                        used_mock=False,
                    )
                    st.session_state.review_result = final_result
                    log_activity(
                        current_user.email,
                        current_user.username,
                        "review_code",
                        language=detected_lang,
                        review_depth=review_depth,
                        overall_score=overall,
                        syntax_error_count=len(syntax_issues),
                        issue_count=len(final_result.issues),
                        used_mock=False,
                        code_chars=len(code_text),
                        details=f"Live AI review ({settings.model})",
                    )
                    status.update(label="AI review complete", state="complete", expanded=False)

st.divider()

result = st.session_state.review_result
if result is None:
    st.markdown(
        """
        <div class="cs-empty">
            <h3 style="margin:0 0 0.4rem 0; color:#E2E8F0;">Ready to analyze your code</h3>
            <p style="margin:0;">Paste a snippet, upload a <code>.py</code>/<code>.js</code>/<code>.ts</code> file, or load a buggy sample, then click <strong>Review Code</strong>.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.expander("Activity History", expanded=False):
        render_activity_tab(current_user.email)
else:
    render_score_dashboard(result)
    st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)

    tab_issues, tab_opt, tab_exp, tab_tests, tab_activity = st.tabs(
        ["Issues", "Optimized Code", "Explanation", "Unit Tests", "Activity History"]
    )
    with tab_issues:
        render_issues_tab(result)
    with tab_opt:
        render_optimized_code_tab(code_text, result)
    with tab_exp:
        render_explanation_tab(result)
    with tab_tests:
        render_unit_tests_tab(result)
    with tab_activity:
        render_activity_tab(current_user.email)
