"""Streamlit interface for synthetic examples only."""
import os
import streamlit as st

from backend import MAX_TEXT, analyze, generate
from rag.indexer import fingerprint, load_store
from utils.pdf_utils import extract_text_from_pdf


@st.cache_resource(max_entries=2)
def references(version):
    return load_store(version)


def display(result):
    if result.status == "no_match":
        st.warning("No close reference found. Try a specific term. No explanation was generated.")
        return
    if result.status == "local":
        st.info("Local search only. These are matching excerpts, not conclusions about your case.")
    elif result.status == "provider_error":
        st.warning("Gemini was unavailable. Showing local matches only.")
    elif result.status == "invalid":
        st.warning("The draft failed format or citation checks. Showing local matches only.")
    elif result.status == "abstained":
        st.warning("Insufficient support for an explanation. Review the matches below.")
    else:
        st.subheader("Draft for review")
        for note in result.notes:
            st.text(f"{note.explanation} [{note.source_id}]")
            st.caption("Supporting text")
            st.text(note.quote)
        st.caption("Citation checks verify the quote and source ID. Review the interpretation yourself.")
    st.subheader("Retrieved references")
    for i, hit in enumerate(result.hits, 1):
        doc = hit.passage
        st.text(f"[{i}] {doc.source}")
        st.text(doc.text)
        if doc.url:
            st.link_button("Read original on MedlinePlus", doc.url)
    st.caption("The demo handbook is an unverified project sample.")


st.set_page_config(page_title="DiagnoSense")
st.title("DiagnoSense")
st.write("Explore report terms and symptoms before a fictional appointment.")
st.warning("Use synthetic data only. This demo cannot diagnose, recommend treatment or assess emergencies.")
has_key = bool(os.getenv("GOOGLE_API_KEY"))
cloud = st.checkbox("Use Gemini for a cited explanation and image transcription",
                    value=False, disabled=not has_key)
if not has_key:
    st.caption("Local search is available. Configure GOOGLE_API_KEY in .env for Gemini.")
elif cloud:
    st.info("Submitting sends your input and matching references to Google. Images are also sent for transcription.")
else:
    st.caption("Local search only. No submission goes to Gemini.")
mode = st.radio("Input", ["Symptoms", "Report"], horizontal=True)
with st.form("case"):
    if mode == "Symptoms":
        symptoms = st.text_area("Symptoms or question", max_chars=2000,
                                placeholder="For example, fatigue and headache")
        meds = st.text_input("Medication context (optional, no interaction check)", max_chars=250)
    else:
        upload = st.file_uploader("Sample report, up to 5 MB. Images require Gemini.",
                                  type=["pdf", "jpg", "jpeg", "png"])
        pasted = st.text_area("Or paste report text", max_chars=MAX_TEXT,
                              placeholder="For example, CBC, hemoglobin and TSH")
    submit = st.form_submit_button("Explain with references" if cloud else "Search references")

if submit:
    if mode == "Symptoms":
        if not symptoms.strip():
            st.error("Enter a question or symptoms.")
            st.stop()
        text = symptoms.strip()
        if meds.strip():
            text += "\nMedication context: " + meds.strip()
    else:
        if bool(upload) == bool(pasted.strip()):
            st.error("Provide exactly one report, either a file or pasted text.")
            st.stop()
        text = pasted
        if upload:
            if upload.size > 5 * 1024 * 1024:
                st.error("Choose a file up to 5 MB.")
                st.stop()
            try:
                if upload.name.lower().endswith(".pdf"):
                    text = extract_text_from_pdf(upload.getvalue())
                elif cloud:
                    from utils.ocr import extract_text_from_image
                    text = extract_text_from_image(upload.getvalue())
                else:
                    st.error("Images require Gemini. Paste text for local search.")
                    st.stop()
            except Exception:
                st.error("Could not read this report. Use a text PDF of up to 20 pages or paste the text.")
                st.stop()
    if not text.strip() or len(text) > MAX_TEXT:
        st.error(f"Enter readable text up to {MAX_TEXT:,} characters.")
        st.stop()
    with st.spinner("Searching the reference library…"):
        try:
            store = references(fingerprint())
            answer = analyze(store, text, mode.lower(), generate if cloud else None)
        except Exception:
            st.error("Search unavailable. Check the reference files and run python -m rag.indexer.")
            st.stop()
    display(answer)
