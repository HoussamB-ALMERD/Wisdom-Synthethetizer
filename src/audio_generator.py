# PDF2Audiobook_Automation/src/audio_generator.py

import asyncio
import os
import edge_tts
import json

class AudioGenerator:
    def __init__(self, voice: str = "en-US-AndrewNeural", rate: str = "+0%"):
        self.voice = voice
        self.rate = rate

    async def _generate_file(self, text: str, output_file: str):
        if not text or len(text.strip()) == 0:
            return
        print(f"🎙️  Synthesizing segment: {os.path.basename(output_file)}...")
        communicate = edge_tts.Communicate(text, self.voice, rate=self.rate)
        await communicate.save(output_file)

    def process_json(self, json_path: str, output_base_dir: str) -> str:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        book_title = data.get("book_title", "Unknown_Book")
        safe_title = "".join(x for x in book_title if x.isalnum() or x in "._- ").strip()
        book_audio_dir = os.path.join(output_base_dir, safe_title)
        os.makedirs(book_audio_dir, exist_ok=True)
        
        print(f"📂 Preparing Audio Destination: {book_audio_dir}")

        # Fix for Streamlit Event Loop
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        generated_files = []

        # 1. Generate Intro
        if "global_context" in data:
            intro_path = os.path.join(book_audio_dir, "00_Introduction.mp3")
            intro_text = data["global_context"]
            loop.run_until_complete(self._generate_file(intro_text, intro_path))
            if os.path.exists(intro_path):
                generated_files.append(intro_path)

        # 2. Generate Chapters
        chapters = data.get("chapters", [])
        for idx, chapter in enumerate(chapters):
            track_num = str(idx + 1).zfill(2)
            safe_chapter_title = "".join(x for x in chapter['title'] if x.isalnum() or x in "._- ")[:30]
            filename = f"{track_num}_{safe_chapter_title}.mp3"
            file_path = os.path.join(book_audio_dir, filename)
            
            text_script = chapter.get('summary_script', '')
            
            # Skip empty scripts to avoid "ghost" files
            if len(text_script) > 10:
                loop.run_until_complete(self._generate_file(text_script, file_path))
                if os.path.exists(file_path):
                    generated_files.append(file_path)

        # --- MERGE INTO ONE FILE ---
        print("🔗 Merging chapters into single audiobook...")
        full_audio_path = os.path.join(book_audio_dir, "Full_Audiobook.mp3")
        
        with open(full_audio_path, 'wb') as outfile:
            for fname in generated_files:
                with open(fname, 'rb') as infile:
                    outfile.write(infile.read())
        
        print(f"✅ Full Audiobook created at: {full_audio_path}")
        return book_audio_dir  # We return the folder, but the full file is inside