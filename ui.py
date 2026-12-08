"""Shared Streamlit helpers that keep large files out of server memory."""
import streamlit as st

from acquisition import LOCAL, save_content

INLINE_VIDEO_MB = 25


def show_video(path, key):
    """Embed small videos directly; load large ones only when the viewer asks.

    st.video copies the whole file into server memory for as long as the page shows it.
    """
    size = path.stat().st_size / 1e6
    if size <= INLINE_VIDEO_MB or st.toggle(f"Play recording here ({size:.0f} MB)", key=key):
        st.video(str(path))


def download_file(label, path, mime, file_name=None):
    """Read the file only when clicked, without rerunning the page."""
    st.download_button(label, path.read_bytes, file_name=file_name or path.name, mime=mime, on_click="ignore")


def saved_upload(upload):
    """Write each uploaded MP4 to disk once instead of re-hashing it on every rerun."""
    saved = st.session_state.setdefault("saved_uploads", {})
    if upload.file_id not in saved:
        saved[upload.file_id] = save_content(LOCAL/"clips", upload.getbuffer(), ".mp4")
    return saved[upload.file_id]
