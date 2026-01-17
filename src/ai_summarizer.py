# PDF2Audiobook_Automation/src/ai_summarizer.py

import json
import os

# --- UPDATED IMPORTS ---
# We use the community or specific ollama package to avoid deprecation warnings
try:
    from langchain_ollama import ChatOllama
except ImportError:
    # Fallback if the specific package isn't installed
    from langchain_community.chat_models import ChatOllama

class AISummarizer:
    def __init__(self, model_name="llama3"):
        print(f"🧠 Initializing Local AI with model: {model_name}...")
        # Temperature 0.3 is good for factual summaries
        self.llm = ChatOllama(model=model_name, temperature=0.3)

    def _generate_global_context(self, full_text: str, book_title: str) -> str:
        """
        Internal Helper: Generates a 'Hook' introduction/Global Context.
        """
        # Fallback if text is empty/too short
        if not full_text or len(full_text) < 50:
            return f"Welcome to the audio summary of {book_title}. Let's begin."

        # Truncate to save tokens
        intro_text = full_text[:4000]
        
        prompt = f"""
        You are a professional audiobook narrator.
        BOOK TITLE: {book_title}
        
        TASK: 
        Write a short, engaging 3-sentence introduction (The "Hook") for this audiobook.
        
        RULES:
        - DO NOT talk to the user (e.g. no "Here is the summary").
        - DO NOT start with "In this book...". Start directly with the hook.
        - Just output the script text.
        
        SOURCE TEXT:
        {intro_text}
        """
        
        try:
            # We pass the string prompt directly (invoke supports string in newer versions)
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            return content.strip()
        except Exception as e:
            print(f"⚠️ Global Context Error: {e}")
            return f"Welcome to the audio summary of {book_title}."

    def _summarize_chunk(self, text: str, chapter_title: str) -> str:
        if not text or len(text) < 50:
            return "" 
            
        if len(text) > 40000:
            text = text[:40000]

        prompt = f"""
        You are an expert storyteller.
        CHAPTER: {chapter_title}
        
        TASK:
        Detailed narrative explanation of this text.
        Tell the story. Explain the concepts.
        Write at least 800 words.
        
        TEXT:
        {text}
        """
        
        try:
            print(f"    Thinking about '{chapter_title}'... (This takes 10-20s)")
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            # --- VISUAL CONFIRMATION ---
            word_count = len(content.split())
            print(f"    📝 Generated script length: {word_count} words.") 
            # ---------------------------
            
            return content.strip()
        except Exception as e:
            print(f"❌ Error summarizing chunk: {e}")
            return ""

    def process_json(self, json_path: str) -> str:
        """
        Main runner: Reads parsed JSON -> Generates Scripts -> Saves new JSON.
        """
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        book_title = data.get("book_title", "Unknown Book")
        print("🔍 Generating Global Context...")
        
        # 1. Gather some text for the Intro (use first 2 chapters)
        sample_text = ""
        # Handle cases where chapters might be missing text or empty
        safe_chapters = [ch for ch in data.get('chapters', []) if 'text' in ch]
        
        for ch in safe_chapters[:2]:
            sample_text += ch.get('text', '') + "\n"
            
        data['global_context'] = self._generate_global_context(sample_text, book_title)

        # 2. Loop through chapters and summarize
        for chapter in safe_chapters:
            print(f"📖 Summarizing chapter: {chapter['title']}...")
            chapter_text = chapter.get('text', '')
            script = self._summarize_chunk(chapter_text, chapter['title'])
            chapter['summary_script'] = script

        # 3. Save the result
        output_path = json_path.replace("_parsed.json", "_summarized.json")
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

        print(f"✅ Summarization complete. Saved to: {output_path}")
        return output_path

if __name__ == "__main__":
    # Test Block
    summarizer = AISummarizer()
    print("✅ AISummarizer loaded successfully.")