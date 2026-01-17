# PDF2Audiobook_Automation/app.py

import streamlit as st
import os
import sys
import time
import asyncio

# --- PATH FIX: Ensure we can see the 'src' folder ---
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from src.pdf_processor import PDFProcessor
from src.ai_summarizer import AISummarizer
from src.audio_generator import AudioGenerator
from src.navidrome_sender import NavidromeSender

# --- Page Config ---
st.set_page_config(
    page_title="PDF to Audiobook Studio",
    page_icon="🎧",
    layout="centered"
)

# --- Header ---
st.title("🎧 PDF to Audiobook Studio")
st.markdown("Turn any PDF into a professional audiobook on your Navidrome server.")

# --- Sidebar Settings ---
with st.sidebar:
    st.header("⚙️ Settings")
    
    # OpenAI Key (Optional if in .env, but good for UI)
    api_key_input = st.text_input("OpenAI API Key (Optional if in .env)", type="password")
    if api_key_input:
        os.environ["OPENAI_API_KEY"] = api_key_input
        
    st.divider()
    
    # Audio Settings
    voice_option = st.selectbox(
        "Narrator Voice",
        options=["en-US-AndrewNeural", "en-US-AvaNeural", "en-US-BrianNeural", "en-GB-RyanNeural"],
        index=0
    )
    
    speed_option = st.select_slider(
        "Narrator Speed",
        options=["-10%", "+0%", "+10%", "+20%", "+30%"],
        value="+0%"
    )
    
    st.divider()
    
    # Connection Check
    if st.button("Test Server Connection"):
        try:
            sender = NavidromeSender()
            with st.spinner(f"Pinging {sender.host}..."):
                if sender.host and sender.password:
                    st.success(f"Config loaded for {sender.host}")
                else:
                    st.error("Missing SSH details in .env file")
        except Exception as e:
            st.error(f"Connection Config Error: {e}")

# --- Main Interface ---

uploaded_file = st.file_uploader("📂 Drop your PDF here", type="pdf")

if uploaded_file:
    # 1. Save uploaded file temporarily
    temp_input_dir = "input_pdfs" 
    temp_data_dir = "temp_data"
    temp_audio_dir = "temp_audio"
    
    os.makedirs(temp_input_dir, exist_ok=True)
    os.makedirs(temp_data_dir, exist_ok=True)
    os.makedirs(temp_audio_dir, exist_ok=True)

    temp_pdf_path = os.path.join(temp_input_dir, uploaded_file.name)
    
    with open(temp_pdf_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    
    st.success(f"Loaded: **{uploaded_file.name}**")
    
    # Start Button
    if st.button("🚀 Start Production", type="primary"):
        
        # --- PHASE 1: Reading PDF ---
        with st.status("📖 Phase 1: Reading PDF...", expanded=True) as status:
            try:
                processor = PDFProcessor(temp_pdf_path)
                
                # --- CHANGE: We removed the manual 'book_data' injection ---
                # The processor now auto-detects if the title is empty and 
                # uses the filename automatically inside .process()
                parsed_json_path = processor.process(temp_data_dir)
                
                st.write(f"✅ Structure extracted to: `{os.path.basename(parsed_json_path)}`")
                status.update(label="✅ PDF Processed", state="complete", expanded=False)
            except Exception as e:
                st.error(f"Error in Phase 1: {e}")
                st.stop()

        # --- PHASE 2: AI Summarization ---
        with st.status("🧠 Phase 2: Writing Script (AI)...", expanded=True) as status:
            try:
                summarizer = AISummarizer() 
                st.write("Sending chunks to Ollama (Llama 3)...")
                final_json_path = summarizer.process_json(parsed_json_path)
                st.write(f"✅ Script saved to: `{os.path.basename(final_json_path)}`")
                status.update(label="✅ Script Written", state="complete", expanded=False)
            except Exception as e:
                st.error(f"Error in Phase 2: {e}")
                st.info("Make sure 'ollama run llama3' is running in a separate terminal!")
                st.stop()

        # --- PHASE 3: Audio Generation ---
        with st.status("🎙️ Phase 3: Recording Audio...", expanded=True) as status:
            try:
                audio_gen = AudioGenerator(voice=voice_option, rate=speed_option)
                st.write("Spinning up Neural Engine...")
                
                output_audio_dir = audio_gen.process_json(final_json_path, temp_audio_dir)
                
                # --- NEW: Extract Cover Art ---
                st.write("🖼️ Extracting Cover Art...")
                # We need to re-open the processor briefly or pass the doc, 
                # but it's easier to just re-open the PDF quickly for this image task.
                processor_for_cover = PDFProcessor(temp_pdf_path)
                processor_for_cover.extract_cover(output_audio_dir)
                # ------------------------------

                st.write(f"✅ Audio files generated in: `{output_audio_dir}`")
                
                full_book_path = os.path.join(output_audio_dir, "Full_Audiobook.mp3")
                
                if os.path.exists(full_book_path):
                    st.success("✨ Full Audiobook Ready!")
                    st.audio(full_book_path)
                
                status.update(label="✅ Audio Recorded", state="complete", expanded=False)
            except Exception as e:
                st.error(f"Error in Phase 3: {e}")
                st.stop()

        # --- PHASE 4: Delivery ---
        with st.status("🚚 Phase 4: Delivery to Server...", expanded=True) as status:
            try:
                sender = NavidromeSender()
                
                st.write("🏷️ Stamping Metadata (ID3 Tags)...")
                sender.tag_files(output_audio_dir, final_json_path)
                
                st.write(f"🚀 Uploading to {sender.host}...")
                sender.upload_to_server(output_audio_dir)
                
                status.update(label="✅ Delivery Complete!", state="complete", expanded=False)
            except Exception as e:
                st.error(f"Error in Phase 4: {e}")
                st.stop()

        st.balloons()
        st.success("🎉 Audiobook is live on Navidrome! Check your Amperfy app.")