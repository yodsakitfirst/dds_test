from threading import Thread
from time import monotonic
from urllib.parse import urlsplit
from uuid import uuid4

import pyorc
import streamlit as st

from acquisition import LOCAL, ROOT, SAMPLE
from analysis import STABILIZE
from live import LiveRun
from line_editor import draw_lines
from ui import download_file, saved_upload, show_video

st.set_page_config(page_title="Live heatmap",layout="wide")
st.title("Live heatmap")
st.caption("Arrows show surface motion supported across recent frame pairs. Bold arrows show velocity across the selected section lines. Keep the camera fixed.")
job = st.session_state.get("live_run")
busy = job is not None and not job.done

# A timed fragment instead of a long-running loop: each short run ends, so Streamlit
# frees the previous frame rather than holding every frame until the capture stops.
@st.fragment(run_every=.2)
def monitor():
    job = st.session_state.get("live_run")
    if job is None or job.done:
        st.rerun()
    job.seen = monotonic()
    st.button("Stop and save MP4", on_click=job.stop.set)
    snapshot = job.snapshot
    if snapshot is None:
        st.caption("Waiting for a timed frame pair…")
        return
    image,t,coverage,dt = snapshot
    st.image(image)
    st.caption(f"{t:.1f} s elapsed · {coverage:.0%} of visible grid cells tracked · frame-pair interval {dt*1000:.1f} ms")
if busy:
    monitor()
else:
    if job:
        if job.error:
            st.error(job.error)
        if job.export:
            st.success("Recording saved")
            show_video(job.export, "play"+job.export.parent.name)
            download_file("Download live heatmap MP4",job.export,"video/mp4")
    mode = st.radio("Source",["Ngwerere sample","Upload MP4","RTSP camera"],horizontal=True)
    network = mode=="RTSP camera"
    source = None
    sites = {"Ngwerere":SAMPLE/"ngwerere.json"}
    sites.update({p.parent.name:p for p in (LOCAL/"sites").glob("*/camera.json")})
    pixel_mode = False
    if mode=="Ngwerere sample":
        site = "Ngwerere"
        source = SAMPLE/"ngwerere_20191103.mp4"
    else:
        pixel_mode = not network and st.radio("Measurement mode", ["Image motion (px/s)", "Calibrated speed (m/s)"],
                                               horizontal=True) == "Image motion (px/s)"
        site = None if pixel_mode else st.selectbox("Saved calibration", list(sites), index=None)
        if network:
            address = st.text_input("RTSP camera URL",type="password",placeholder="rtsp://camera/stream")
            if address and urlsplit(address).scheme in {"rtsp","rtsps"}:
                source = address
        else:
            upload = st.file_uploader("River MP4",type="mp4")
            if upload:
                source = saved_upload(upload)
    if (site or pixel_mode) and source:
        cfg = None if pixel_mode else pyorc.load_camera_config(str(sites[site]))
        if pixel_mode:
            st.caption("Tracks visible motion across the camera image in original video pixels per second.")
        stage = None if pixel_mode else st.number_input("Recording-time gauge stage (m)",value=0.0 if mode=="Ngwerere sample" else None)
        maximum = st.number_input("Colour scale maximum (px/s)", 1., 5000., 100.) if pixel_mode else st.number_input("Colour scale maximum (m/s)",.1,20.,0.6)
        duration = st.number_input("Capture duration (seconds)",1,900,10)
        custom = st.checkbox("Draw my own section lines")
        drawn_lines = draw_lines(source, network, cfg, site) if custom else None
        confirmed = pixel_mode or st.checkbox("The camera view matches this calibration")
        if st.button("Start live heatmap",disabled=not confirmed or (not pixel_mode and stage is None) or (custom and not drawn_lines)):
            folder = ROOT/"runs"/uuid4().hex
            folder.mkdir(parents=True)
            job = LiveRun()
            st.session_state.live_run = job
            polygon = STABILIZE if site=="Ngwerere" else getattr(cfg, "stabilize", None)
            Thread(target=job.process,args=(source,network,cfg,stage,maximum,duration,
                   folder/("image-motion.mp4" if pixel_mode else "live-heatmap.mp4"),polygon,drawn_lines),daemon=True).start()
            st.rerun()


