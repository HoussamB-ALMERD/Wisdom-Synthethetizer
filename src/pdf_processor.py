# PDF2Audiobook_Automation/src/pdf_processor.py

import fitz  # PyMuPDF
import json
import os
import re

class PDFProcessor:
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.doc = fitz.open(file_path)
        self.filename = os.path.splitext(os.path.basename(file_path))[0]
        self.metadata = self.doc.metadata
        self.structure = [] 

    def _clean_text(self, text: str) -> str:
        text = re.sub(r'\n+', '\n', text)
        text = "".join(ch for ch in text if ch.isprintable() or ch == '\n')
        return text.strip()

    def extract_cover(self, output_dir: str):
        """
        Saves the first page of the PDF as 'cover.jpg' in the output directory.
        Used for Audiobook metadata.
        """
        try:
            if self.doc.page_count > 0:
                page = self.doc.load_page(0)  # Load first page
                pix = page.get_pixmap()       # Render as image
                
                cover_path = os.path.join(output_dir, "cover.jpg")
                pix.save(cover_path)
                print(f"🖼️  Cover art extracted: {cover_path}")
        except Exception as e:
            print(f"⚠️  Could not extract cover art: {e}")

    def extract_by_toc(self) -> bool:
        """
        Attempts to extract text based on ToC. 
        Returns True ONLY if it finds a substantial amount of content (3+ chapters).
        """
        toc = self.doc.get_toc()
        if not toc:
            return False

        temp_structure = []
        print(f"👀 Found ToC with {len(toc)} entries. Checking quality...")

        for i in range(len(toc)):
            level, title, start_page = toc[i]
            
            # Accept Level 1 AND Level 2 to catch sub-chapters
            if level <= 2:
                if i + 1 < len(toc):
                    end_page = toc[i+1][2] - 1
                else:
                    end_page = self.doc.page_count

                chapter_text = ""
                for p_num in range(start_page - 1, end_page):
                    if p_num < self.doc.page_count:
                        page = self.doc.load_page(p_num)
                        chapter_text += page.get_text()

                clean_txt = self._clean_text(chapter_text)
                
                # Only add if the chapter actually has text
                if len(clean_txt) > 200:
                    temp_structure.append({
                        "id": len(temp_structure) + 1,
                        "title": title,
                        "start_page": start_page,
                        "end_page": end_page,
                        "text": clean_txt
                    })

        # SAFETY CHECK: If we found fewer than 3 chapters, the ToC is probably broken.
        if len(temp_structure) < 3:
            print(f"⚠️  ToC looked weak ({len(temp_structure)} chapters). Discarding and using Brute Force.")
            return False
        
        self.structure = temp_structure
        print(f"✅ ToC is good. Extracted {len(self.structure)} chapters.")
        return True

    def extract_by_fixed_chunks(self, pages_per_chunk: int = 5):
        """
        Splits the PDF into fixed 5-page chunks.
        This guarantees we read everything even if the ToC is bad.
        """
        print(f"🔧 Brute Force Mode: Slicing PDF into {pages_per_chunk}-page chunks...")
        
        total_pages = self.doc.page_count
        chunk_id = 1

        for start in range(0, total_pages, pages_per_chunk):
            end = min(start + pages_per_chunk, total_pages)
            
            chunk_text = ""
            for p_num in range(start, end):
                page = self.doc.load_page(p_num)
                chunk_text += page.get_text()

            # Create a generic title "Part 1", "Part 2", etc.
            title = f"Part {chunk_id} (Pages {start+1}-{end})"
            
            self.structure.append({
                "id": chunk_id,
                "title": title,
                "start_page": start + 1,
                "end_page": end,
                "text": self._clean_text(chunk_text)
            })
            chunk_id += 1

    def save_to_json(self, output_dir: str) -> str:
        raw_title = self.metadata.get("title", "")
        # Fallback to filename if metadata title is empty
        if not raw_title or not raw_title.strip():
            final_title = self.filename
        else:
            final_title = raw_title.strip()

        output_data = {
            "book_title": final_title,
            "author": self.metadata.get("author", "Unknown"),
            "total_pages": self.doc.page_count,
            "chapters": self.structure
        }
        
        safe_name = "".join(x for x in self.filename if x.isalnum() or x in "._- ")
        output_path = os.path.join(output_dir, f"{safe_name}_parsed.json")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=4, ensure_ascii=False)
            
        print(f"💾 Processed data saved to: {output_path}")
        return output_path

    def process(self, output_dir: str) -> str:
        # First try ToC. If it returns False (because it was weak), run Fixed Chunks.
        if not self.extract_by_toc():
            self.extract_by_fixed_chunks()
        
        return self.save_to_json(output_dir)