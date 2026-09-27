#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║   خط لوله OCR پروژه دکترین — نسخه ۱.۰.۰                                       ║
║   استخراج دقیق متن فارسی از PDFها (حالی و آینده)                              ║
╚══════════════════════════════════════════════════════════════════════════════╝

استراتژی دو مرحله‌ای:
    ۱) لایه متنی (pypdf + نرمال‌سازی NFKC فرم‌های نمایشی عربی) — سریع
    ۲) OCR واقعی (pdftoppm + tesseract fas+eng) — دقیق، برای PDFهای تصویری
       یا لایه متنی خراب

اجرا روی همه PDFها:      python3 ocr_pipeline.py
اجرا روی یک فایل:         python3 ocr_pipeline.py path/to/file.pdf
خروجی:                    pdf_texts.json  (متن‌ها + نگاشت به بخش‌های موتور)

وابستگی‌ها:
    pip install pypdf
    apt install tesseract-ocr tesseract-ocr-fas poppler-utils
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Any

_HERE = os.path.dirname(os.path.abspath(__file__))
STORE_PATH = os.path.join(_HERE, "pdf_texts.json")

# ─── نگاشت PDFهای شناخته‌شده به بخش‌های پروژه ───
KNOWN_MAPPINGS = {
    "چارچوب منظومه فکری.pdf": {
        "section": "doctrine_tree",
        "title": "چارچوب تحقیقاتی کلان منظومه فکری رهبر انقلاب",
        "subsystem": "DoctrineTreeSystem / SevenDomainsFramework",
    },
    "پایان جنگ و شاخصه‌های فتح براساس قرآن کریم.05.Pgl.pdf": {
        "section": "victory",
        "title": "پایان جنگ و شاخصه‌های فتح بر اساس منطق قرآن کریم",
        "subsystem": "VictoryCriteriaDoctrine",
    },
    "content_28823_[Leader.ir].pdf": {
        "section": "doc-014",
        "title": "انتصاب شش فرمانده عالی‌رتبه (متن رسمی Leader.ir)",
        "subsystem": "DocumentDatabase → doc-014",
    },
    "خلاصه اجرایی.pdf": {
        "section": "nexus",
        "title": "خلاصه اجرایی PerShiaA Nexus",
        "subsystem": "NexusArchitecture",
    },
    "strategic-defense-doctrine.pdf": {
        "section": "security",
        "title": "دکترین جامع پدافند نامتقارن و بازدارندگی فعال",
        "subsystem": "HybridWarfareDoctrine / SecurityDoctrine",
    },
    "cognitive-defense-framework.pdf": {
        "section": "cognitive_defense",
        "title": "چارچوب پژوهشی راهبردی: جهاد تبیین و سواد رسانه‌ای",
        "subsystem": "CognitiveDefenseDoctrine",
    },
    "cognitive-defense-research-framework.pdf": {
        "section": "cognitive_defense",
        "title": "نقش جهاد تبیین و سواد رسانه‌ای در پدافند شناختی",
        "subsystem": "CognitiveDefenseDoctrine",
    },
    "strategic-c2-failure-report.pdf": {
        "section": "security",
        "title": "گزارش ارزیابی راهبردی: فراپاشی زنجیره فرماندهی ناتو در خلیج فارس",
        "subsystem": "SecurityDoctrine / StrategicDesignOS",
    },
}


@dataclass
class OcrResult:
    """نتیجه استخراج یک PDF"""
    filename: str
    method: str                  # "text_layer" یا "ocr"
    pages: int
    chars: int
    persian_chars: int
    quality: float               # ۰ تا ۱
    text: str
    title: str = ""
    section: str = ""
    subsystem: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        return d


class DoctrineOCR:
    """
    موتور OCR پروژه دکترین [۵.۱]
    
    متدها:
        extract(path) → OcrResult        استخراج تک‌فایل
        process_all(directory) → dict     پردازش همه PDFها
        load_store() → dict               بارگذاری pdf_texts.json
    """
    
    PERSIAN_RE = re.compile(r"[\u0600-\u06FF]")
    
    def __init__(self, store_path: str = STORE_PATH):
        self.store_path = store_path
        self._tesseract_ok = shutil.which("tesseract") is not None
        self._pdftoppm_ok = shutil.which("pdftoppm") is not None
        self._pypdf_ok = False
        try:
            import pypdf  # noqa: F401
            self._pypdf_ok = True
        except ImportError:
            pass
    
    # ─── ابزارهای پاکسازی ───
    
    @staticmethod
    def _clean_text_layer(raw: str) -> str:
        """پاکسازی لایه متنی: NFKC + رفع فرم‌های نمایشی + مرتب‌سازی"""
        
        if not raw:
            return ""
        # فرم‌های نمایشی عربی → استاندارد
        t = unicodedata.normalize("NFKC", raw)
        # حذف نویسه‌های کنترلی جز نویسه خط
        t = re.sub(r"[\u0000-\u0008\u000B-\u000C\u000E-\u001F]", "", t)
        # فاصله‌های صفر تکراری
        t = t.replace("\u200b", "")
        # خطوط خالی متوالی → یکی
        t = re.sub(r"\n{3,}", "\n\n", t)
        return t.strip()
    
    @staticmethod
    def _quality_score(text: str, pages: int) -> float:
        """امتیاز کیفیت استخراج + تشخیص وارونگی ترتیب و چسبیدگی حروف"""
        
        if not text or pages == 0:
            return 0.0
        persian = len(DoctrineOCR.PERSIAN_RE.findall(text))
        total = len(text)
        chars_per_page = total / pages
        # کیفیت = ترکیب نسبت فارسی + چگالی متن در صفحه
        density = min(chars_per_page / 800.0, 1.0)      # ۸۰۰+ کاراکتر/صفحه = خوب
        ratio = persian / total if total else 0
        quality = min(ratio * 0.55 + density * 0.45, 1.0)
        
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        if lines:
            # نشانه ۱: نقطه/ویرگول ابتدای خط = ترتیب کلمات وارونه است
            starts_punct = sum(1 for l in lines if l[0] in ".،؛؟!:…" )
            if starts_punct / len(lines) > 0.10:
                quality *= 0.25   # وارونگی جدی
            elif starts_punct / len(lines) > 0.03:
                quality *= 0.7
        tokens = text.split()
        if tokens:
            # نشانه ۲: توکن‌های فوق‌بلند = چسبیدگی حروف (فقدان فاصله)
            mega = sum(1 for w in tokens if len(w) > 30)
            if mega:
                quality *= max(0.3, 1 - mega * 0.08)
        return round(quality, 3)
    
    # ─── روش ۱: لایه متنی ───
    
    def _extract_text_layer(self, path: str) -> Optional[str]:
        if not self._pypdf_ok:
            return None
        try:
            from pypdf import PdfReader
            reader = PdfReader(path)
            parts = []
            for page in reader.pages:
                parts.append(page.extract_text() or "")
            raw = "\n".join(parts)
            return self._clean_text_layer(raw), len(reader.pages)
        except Exception:
            return None
    
    # ─── روش ۲: OCR واقعی ───
    
    def _ocr_pdf(self, path: str, dpi: int = 200, max_pages: int = 60,
                 progress: Optional = None) -> tuple:
        """OCR صفحه‌به‌صفحه با tesseract fas+eng"""
        
        if not (self._tesseract_ok and self._pdftoppm_ok):
            return None, 0
        
        with tempfile.TemporaryDirectory(prefix="doctrine_ocr_") as tmp:
            # رستر کردن صفحات
            prefix = os.path.join(tmp, "pg")
            cmd = ["pdftoppm", "-png", "-r", str(dpi), "-l", str(max_pages),
                   path, prefix]
            try:
                subprocess.run(cmd, check=True, capture_output=True, timeout=600)
            except Exception:
                return None, 0
            
            images = sorted(f for f in os.listdir(tmp) if f.startswith("pg"))
            texts = []
            for i, img in enumerate(images):
                if progress:
                    progress(i + 1, len(images))
                out = subprocess.run(
                    ["tesseract", os.path.join(tmp, img), "stdout",
                     "-l", "fas+eng", "--psm", "3"],
                    capture_output=True, timeout=300
                )
                texts.append(out.stdout.decode("utf-8", errors="replace"))
            
            return self._clean_text_layer("\n\n".join(texts)) or "", len(images)
    
    # ─── رابط اصلی ───
    
    def extract(self, path: str, force_ocr: bool = False,
                progress: Optional = None) -> OcrResult:
        """استخراج تک‌فایل: لایه متنی → ارزیابی → OCR در صورت نیاز"""
        
        fname = os.path.basename(path)
        mapping = KNOWN_MAPPINGS.get(fname, {})
        
        text, pages, method = None, 0, "none"
        
        # مرحله ۱: لایه متنی
        if not force_ocr:
            tl = self._extract_text_layer(path)
            if tl:
                text, pages = tl
                method = "text_layer"
                # اگر کیفیت پایین بود → OCR
                if self._quality_score(text, pages) < 0.35:
                    text = None
        
        # مرحله ۲: OCR
        if text is None:
            ocr = self._ocr_pdf(path, progress=progress)
            if ocr and ocr[0]:
                text, pages = ocr
                method = "ocr"
            elif text is None:
                text, pages = "", 0
                method = "failed"
        
        persian = len(self.PERSIAN_RE.findall(text))
        return OcrResult(
            filename=fname,
            method=method,
            pages=pages,
            chars=len(text),
            persian_chars=persian,
            quality=self._quality_score(text, pages),
            text=text,
            title=mapping.get("title", fname),
            section=mapping.get("section", "unassigned"),
            subsystem=mapping.get("subsystem", "—"),
        )
    
    def process_all(self, directory: str, save: bool = True) -> Dict[str, Any]:
        """پردازش همه PDFهای یک پوشه"""
        
        results = []
        pdfs = sorted(f for f in os.listdir(directory) if f.lower().endswith(".pdf"))
        for i, f in enumerate(pdfs, 1):
            print(f"  [{i}/{len(pdfs)}] {f} …", end=" ", flush=True)
            r = self.extract(os.path.join(directory, f))
            print(f"{r.method} | {r.pages} صفحه | کیفیت {r.quality}")
            results.append(r)
        
        store = {
            "_meta": {
                "total": len(results),
                "ocr_available": self._tesseract_ok and self._pdftoppm_ok,
                "description": "متن استخراج‌شده PDFها با خط لوله OCR پروژه دکترین",
            },
            "documents": {r.filename: r.to_dict() for r in results},
        }
        
        if save:
            with open(self.store_path, "w", encoding="utf-8") as fh:
                json.dump(store, fh, ensure_ascii=False, indent=1)
            print(f"\n💾 ذخیره شد: {self.store_path}")
        
        return store
    
    def load_store(self) -> Dict[str, Any]:
        if os.path.exists(self.store_path):
            with open(self.store_path, encoding="utf-8") as fh:
                return json.load(fh)
        return {"_meta": {"total": 0}, "documents": {}}


def main():
    import sys
    
    ocr = DoctrineOCR()
    uploads = os.path.join(_HERE, "uploads")
    
    if len(sys.argv) > 1:
        target = sys.argv[1]
        if not os.path.exists(target):
            print(f"❌ فایل یافت نشد: {target}")
            return
        r = ocr.extract(target, progress=lambda i, n: print(f"    صفحه {i}/{n}", end="\r"))
        print(json.dumps({k: v for k, v in r.to_dict().items() if k != "text"},
                         ensure_ascii=False, indent=2))
        print("\n── نمونه متن:")
        print(r.text[:600])
        return
    
    if not os.path.isdir(uploads):
        print("پوشه uploads یافت نشد")
        return
    
    print("═" * 60)
    print("خط لوله OCR پروژه دکترین — پردازش همه PDFها")
    print("═" * 60)
    store = ocr.process_all(uploads)
    
    print("\n" + "─" * 60)
    print("خلاصه:")
    for fname, d in store["documents"].items():
        print(f"  • {fname[:45]:<46} {d['method']:<11} کیفیت {d['quality']:<6} → {d['section']}")


if __name__ == "__main__":
    main()
