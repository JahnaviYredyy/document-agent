#This file cleans the text extracted from docs
import re 

class TextPreprocessor:
    """Cleans extracted document text"""
    
    def clean_text(self,text:str)->str:
        """Normalize extracted text while preserving meaningful para and line breaks"""

        if not text:
            return ""
        #normalize windows and mac line endings
        text = text.replace("\r\n", "\n")
        text = text.replace("\r", "\n")

        #remove null characters
        text = text.replace("\x00", "")     #x00 represents a null character

        #replace tabs with space
        text = text.replace("\t", " ")

        #remove unnecessary spaces within lines
        lines=[
            re.sub(r" +", " ",line).strip()
            for line in text.split("\n")
        ]

        #Remove excessive consecutive blank lines
        cleaned_lines=[]
        previous_blank=False

        for line in lines:
            is_blank = not line

            if is_blank and previous_blank:
                continue
            
            cleaned_lines.append(line)
            previous_blank = is_blank

        return "\n".join(cleaned_lines).strip()


class TextChunker:
    """Divides cleaned doc into smaller chunks"""

    def __init__(
        self,
        chunk_size:int = 1000,
        chunk_overlap:int = 200
    ):
        if chunk_size <=0:
            raise ValueError("Chunk size must be positive")
        if chunk_overlap < 0:
            raise ValueError("Chunk overlap cannot be negative")
        if chunk_overlap >= chunk_size:
            raise ValueError("Chunk overlap must be smaller than chunk size")

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_text(self,text: str)->list[str]:
        """split text into chunks while maintaining some overlapping content between chunk"""

        if not text or not text.strip():
            return[]

        chunks=[]
        start = 0

        while start < len(text):
            end = min(
                start + self.chunk_size,
                len(text)
            )
            #prefer ending at a paragraph or word boundary
            if end < len(text):
                boundary = text.rfind("\n", start + self.chunk_overlap + 1, end)

                if boundary == -1 or boundary <=start:
                    boundary = text.rfind(" ",start + self.chunk_overlap + 1, end)

                if boundary > start:
                    end = boundary
            
            chunk = text[start:end].strip()

            if chunk:
                chunks.append(chunk)

            if end >= len(text):
                break

            start = max(
                start + 1,
                end - self.chunk_overlap
            )

        return chunks