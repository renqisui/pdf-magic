#!/usr/bin/env python3
"""
PDF Magic - AI-Powered PDF Processing Tool
============================================
Extract text, tables, and generate summaries from PDFs using AI.

Usage:
    python3 pdf_magic.py <pdf_file> [--output FORMAT] [--summary] [--tables]
    
Examples:
    python3 pdf_magic.py report.pdf --summary
    python3 pdf_magic.py report.pdf --tables --output json
    python3 pdf_magic.py report.pdf --summary --tables --output markdown

Author: bangbangai
License: MIT
"""

import os
import sys
import json
import argparse
import tempfile
from pathlib import Path
from typing import Optional

# ── Core PDF libraries ──
try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    import pdfplumber
except ImportError:
    pdfplumber = None

# ── AI support (optional) ──
try:
    from openai import OpenAI
    AI_AVAILABLE = True
except ImportError:
    AI_AVAILABLE = False


# ══════════════════════════════════════════════
#  Configuration
# ══════════════════════════════════════════════

def get_config():
    """Load configuration from environment variables (not hardcoded)."""
    return {
        "ai_provider": os.environ.get("PDFMAGIC_AI_PROVIDER", "deepseek"),
        "api_key": os.environ.get("PDFMAGIC_API_KEY", ""),
        "base_url": os.environ.get("PDFMAGIC_BASE_URL", "https://api.deepseek.com"),
        "model": os.environ.get("PDFMAGIC_MODEL", "deepseek-chat"),
        "temperature": float(os.environ.get("PDFMAGIC_TEMPERATURE", "0.3")),
    }


# ══════════════════════════════════════════════
#  PDF Extraction Engine
# ══════════════════════════════════════════════

class PDFExtractor:
    """Extract text and tables from PDF files."""

    def __init__(self, pdf_path: str):
        self.path = Path(pdf_path)
        if not self.path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        if self.path.suffix.lower() != ".pdf":
            raise ValueError(f"File is not a PDF: {pdf_path}")

    def extract_text(self) -> str:
        """Extract all text from PDF using PyMuPDF (fast)."""
        if fitz is None:
            return self._extract_text_fallback()
        
        doc = fitz.open(str(self.path))
        pages = []
        for page_num, page in enumerate(doc, 1):
            text = page.get_text().strip()
            if text:
                pages.append(f"--- Page {page_num} ---\n{text}")
        doc.close()
        
        if not pages:
            return self._extract_text_fallback()
        
        return "\n\n".join(pages)

    def _extract_text_fallback(self) -> str:
        """Fallback using pdfplumber."""
        if pdfplumber is None:
            return "[ERROR] No PDF library available. Install: pip install pymupdf pdfplumber"
        pages = []
        with pdfplumber.open(str(self.path)) as pdf:
            for i, page in enumerate(pdf.pages, 1):
                text = page.extract_text() or ""
                if text.strip():
                    pages.append(f"--- Page {i} ---\n{text.strip()}")
        return "\n\n".join(pages) if pages else "[No extractable text found]"

    def extract_tables(self) -> list:
        """Extract tables from PDF using pdfplumber."""
        if pdfplumber is None:
            return [{"error": "pdfplumber not installed. Install: pip install pdfplumber"}]
        
        all_tables = []
        with pdfplumber.open(str(self.path)) as pdf:
            for i, page in enumerate(pdf.pages, 1):
                tables = page.extract_tables()
                for j, table in enumerate(tables):
                    if table and len(table) > 1:
                        headers = table[0]
                        rows = table[1:]
                        all_tables.append({
                            "page": i,
                            "table": j + 1,
                            "headers": headers,
                            "rows": rows,
                            "row_count": len(rows),
                        })
        return all_tables

    def get_metadata(self) -> dict:
        """Get PDF metadata."""
        meta = {
            "filename": self.path.name,
            "size_bytes": self.path.stat().st_size,
            "size_kb": round(self.path.stat().st_size / 1024, 1),
        }
        if fitz:
            doc = fitz.open(str(self.path))
            meta["pages"] = doc.page_count
            meta["format"] = doc.metadata.get("format", "")
            doc.close()
        return meta


# ══════════════════════════════════════════════
#  AI Summary Engine
# ══════════════════════════════════════════════

class AISummarizer:
    """Generate AI-powered summaries of PDF content."""

    def __init__(self, config: dict):
        self.config = config
        self.client = None
        if config["api_key"] and AI_AVAILABLE:
            self.client = OpenAI(
                api_key=config["api_key"],
                base_url=config["base_url"],
            )

    def is_available(self) -> bool:
        return self.client is not None

    def summarize(self, text: str, language: str = "auto") -> dict:
        """
        Generate a structured summary of the text using AI.
        
        Returns:
            dict with keys: summary, key_points, tags, suggestions
        """
        if not self.is_available():
            return self._local_summary(text)
        
        # Truncate to avoid token limits
        max_chars = 30000
        if len(text) > max_chars:
            text = text[:max_chars] + "\n\n[... content truncated ...]"
        
        lang_instruction = "Use the same language as the document."
        if language == "zh":
            lang_instruction = "用中文回复。"
        elif language == "en":
            lang_instruction = "Reply in English."

        prompt = f"""You are a professional document analyst. Analyze the following document text and provide:
1. A concise summary (3-5 sentences)
2. 3-5 key points
3. 3-5 relevant tags
4. Smart suggestions for further processing

{lang_instruction}

Document text:
{text}"""

        try:
            response = self.client.chat.completions.create(
                model=self.config["model"],
                messages=[{"role": "user", "content": prompt}],
                temperature=self.config["temperature"],
                max_tokens=2000,
            )
            result = response.choices[0].message.content
            
            # Parse structured response
            return self._parse_ai_response(result, text)
            
        except Exception as e:
            return {
                "summary": f"[AI Error] {str(e)}",
                "key_points": [],
                "tags": [],
                "suggestions": "AI service unavailable. Check your API key and network.",
                "_fallback": True,
            }

    def _local_summary(self, text: str) -> dict:
        """Generate a basic summary without AI (always available)."""
        words = text.split()
        sentences = text.replace("\n", " ").split(".")
        sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
        
        # Simple extractive summary: take first few meaningful sentences
        summary_sentences = sentences[:3] if len(sentences) >= 3 else sentences
        
        return {
            "summary": ". ".join(summary_sentences) + "." if summary_sentences else "No content to summarize.",
            "key_points": [f"Document contains approximately {len(words)} words"],
            "tags": ["pdf", "document"],
            "suggestions": "Set PDFMAGIC_API_KEY environment variable to enable AI-powered analysis.",
            "_ai_unavailable": True,
        }

    def _parse_ai_response(self, response: str, original_text: str) -> dict:
        """Parse the AI response into structured fields."""
        result = {
            "summary": response,
            "key_points": [],
            "tags": [],
            "suggestions": "",
        }

        # Try to extract structured sections
        sections = response.split("\n\n")
        for i, section in enumerate(sections):
            lower = section.lower()
            if any(k in lower for k in ["key point", "key find", "key takeaway"]):
                result["key_points"] = [
                    line.strip("- *").strip()
                    for line in section.split("\n")[1:]
                    if line.strip() and not line.strip().startswith("#")
                ][:5]
            elif any(k in lower for k in ["tag", "keyword", "category"]):
                result["tags"] = [
                    line.strip("- *").strip()
                    for line in section.split("\n")[1:]
                    if line.strip() and not line.strip().startswith("#")
                ][:5]
            elif any(k in lower for k in ["suggest", "recommend", "next step"]):
                result["suggestions"] = section

        return result


# ══════════════════════════════════════════════
#  Output Formatters
# ══════════════════════════════════════════════

def format_text(text: str, summary: dict, tables: list, metadata: dict) -> str:
    """Format as human-readable text."""
    lines = []
    lines.append("=" * 60)
    lines.append(f"  PDF Magic - Analysis Report")
    lines.append(f"  File: {metadata['filename']}")
    lines.append(f"  Size: {metadata.get('size_kb', '?')} KB | Pages: {metadata.get('pages', '?')}")
    lines.append("=" * 60)
    
    # Summary
    lines.append("\n📋 SUMMARY")
    lines.append("-" * 40)
    lines.append(summary.get("summary", "N/A"))
    
    # Key Points
    if summary.get("key_points"):
        lines.append("\n🔑 KEY POINTS")
        lines.append("-" * 40)
        for kp in summary["key_points"]:
            lines.append(f"  • {kp}")
    
    # Tags
    if summary.get("tags"):
        lines.append("\n🏷️  TAGS")
        lines.append("-" * 40)
        lines.append("  " + ", ".join(summary["tags"]))
    
    # Tables
    if tables:
        lines.append(f"\n📊 TABLES FOUND: {len(tables)}")
        lines.append("-" * 40)
        for t in tables:
            lines.append(f"\n  Table {t['table']} (Page {t['page']}, {t['row_count']} rows):")
            if t.get("headers"):
                lines.append(f"  Headers: {', '.join(str(h) for h in t['headers'])}")
    
    # Suggestions
    if summary.get("suggestions"):
        lines.append("\n💡 SUGGESTIONS")
        lines.append("-" * 40)
        lines.append(summary["suggestions"])
    
    lines.append("\n" + "=" * 60)
    return "\n".join(lines)


def format_json(text: str, summary: dict, tables: list, metadata: dict) -> str:
    """Format as JSON."""
    output = {
        "metadata": metadata,
        "summary": summary,
        "tables": tables,
        "total_tables": len(tables),
        "text_length": len(text),
    }
    return json.dumps(output, ensure_ascii=False, indent=2)


def format_markdown(text: str, summary: dict, tables: list, metadata: dict) -> str:
    """Format as Markdown."""
    lines = []
    lines.append(f"# PDF Magic Report: {metadata['filename']}")
    lines.append(f"\n**Size:** {metadata.get('size_kb', '?')} KB | **Pages:** {metadata.get('pages', '?')}")
    
    lines.append("\n## 📋 Summary")
    lines.append(summary.get("summary", "N/A"))
    
    if summary.get("key_points"):
        lines.append("\n## 🔑 Key Points")
        for kp in summary["key_points"]:
            lines.append(f"- {kp}")
    
    if summary.get("tags"):
        lines.append("\n## 🏷️ Tags")
        lines.append(", ".join(summary["tags"]))
    
    if tables:
        lines.append(f"\n## 📊 Tables ({len(tables)})")
        for t in tables:
            lines.append(f"\n### Table {t['table']} (Page {t['page']})")
            if t.get("headers"):
                lines.append("| " + " | ".join(str(h) for h in t["headers"]) + " |")
                lines.append("|" + "|".join("---" for _ in t["headers"]) + "|")
                for row in t["rows"]:
                    lines.append("| " + " | ".join(str(c or "") for c in row) + " |")
    
    if summary.get("suggestions"):
        lines.append("\n## 💡 Suggestions")
        lines.append(summary["suggestions"])
    
    return "\n".join(lines)


# ══════════════════════════════════════════════
#  Main CLI
# ══════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="PDF Magic - AI-powered PDF processing tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s document.pdf
  %(prog)s document.pdf --summary
  %(prog)s document.pdf --tables --output json
  %(prog)s document.pdf --summary --tables --output markdown
  PDFMAGIC_API_KEY=sk-xxx %(prog)s document.pdf --summary
        """,
    )
    parser.add_argument("pdf", help="Path to PDF file")
    parser.add_argument("--summary", "-s", action="store_true", help="Generate AI summary")
    parser.add_argument("--tables", "-t", action="store_true", help="Extract tables")
    parser.add_argument("--output", "-o", choices=["text", "json", "markdown"],
                        default="text", help="Output format (default: text)")
    parser.add_argument("--language", choices=["auto", "zh", "en"], default="auto",
                        help="Language for summary output")
    
    args = parser.parse_args()
    
    # ── Extract PDF ──
    try:
        extractor = PDFExtractor(args.pdf)
    except (FileNotFoundError, ValueError) as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        sys.exit(1)
    
    metadata = extractor.get_metadata()
    print(f"📄 Processing: {metadata['filename']}", file=sys.stderr)
    print(f"   Pages: {metadata.get('pages', '?')}, Size: {metadata.get('size_kb', '?')} KB", file=sys.stderr)
    
    text = extractor.extract_text()
    print(f"   Extracted: ~{len(text)} chars", file=sys.stderr)
    
    # ── Extract tables ──
    tables = []
    if args.tables:
        print("   Extracting tables...", file=sys.stderr)
        tables = extractor.extract_tables()
        print(f"   Found: {len(tables)} tables", file=sys.stderr)
    
    # ── Generate summary ──
    summary = {"summary": "", "key_points": [], "tags": [], "suggestions": ""}
    if args.summary:
        config = get_config()
        summarizer = AISummarizer(config)
        
        if summarizer.is_available():
            print(f"   AI Summary: using {config['model']}...", file=sys.stderr)
        else:
            print("   AI Summary: local mode (no API key)", file=sys.stderr)
        
        summary = summarizer.summarize(text, language=args.language)
    
    # ── Output ──
    formatters = {
        "text": format_text,
        "json": format_json,
        "markdown": format_markdown,
    }
    output = formatters[args.output](text, summary, tables, metadata)
    print(output)


if __name__ == "__main__":
    main()
