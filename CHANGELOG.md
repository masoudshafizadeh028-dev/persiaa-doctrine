# Changelog — منظومه فکری و دکترین راهبردی

تمام تغییرات قابل‌اکتشاف این پروژه در این فایل مستند می‌شود.
نسخه‌ها از [SemVer](https://semver.org) پیروی می‌کنند و تاریخ به تقویم میلادی است.

## [6.3.0] — 2026-12-30 — «به‌روزرسانی محتوا از پیکرهٔ رسمی rahbar.ir + پشتیبان ثابت داشبورد»
- **شاهد رسمی تازه برای ادعاهای بذری (v6.3.0):** نه نقل‌قول تازه از چهار صفحهٔ رسمی farsi.khamenei.ir (شناسه‌های ۱۷۲۲۶، ۱۷۵۹۷، ۲۵۷۹۵، ۵۱۰۴۸) که با واکشی مستقل و تطبیق زیررشته‌ای کلمه‌به‌کلمه تأیید شدند، در `evidence/seed_claims_evidence.json` ثبت شد؛ دفتر شاهد از ۷ به ۱۵ نقل‌قول رسید (ادعای ۱: ۴، ادعای ۲: ۳، ادعای ۳: ۴، ادعای ۴: ۴، ادعای ۵: صفر). صفحهٔ ۲۵۷۹۵ (بیانات ۱۳۹۲/۱۲/۲۰ دربارهٔ سیاست‌های اقتصاد مقاومتی) منبع تازهٔ ادعای ۲ است و واژهٔ «مردم‌محوری» را دارد. هر نقل‌قول شناسهٔ یکتای `ev-<ادعا>-<شماره>` گرفت و در زنجیرهٔ شواهد هم نمایش داده می‌شود (`doctrine_evidence.py`، `SourceLedgerEntry.id`). متن پنج ادعا و `statement_sha256` دست‌نخورده است؛ وضعیت‌ها همان ۴ مستند و ۱ نیازمند بازبینی و نسبت مستندسازی همان ۰٫۸ است. یادداشت هر ادعا شکاف‌ها را صریح نگه می‌دارد (نبود «گره بوروکراسی»، «سایبری»، «سه رکن» و…). `worker/data`، بستهٔ Worker و `doctrine_app.html` بازتولید شدند؛ تست‌های `tests/test_seed_evidence.py` به‌روز و دو تست تازه افزوده شد (۱۲۹ pytest).

- **۱۹ سند تازه از پیکرهٔ رسمی rahbar.ir (doc-016 تا doc-034):** پیام‌های 2088 تا 2680 پیکرهٔ MJT با تاریخ‌های ۱۴۰۵/۷/۶ تا ۱۴۰۵/۹/۱۸ به ترتیب تاریخ صعودی افزوده شدند: هفتهٔ دفاع مقدس و سالگرد شهید سیدحسن نصرالله، اجلاس سراسری نماز، هفتهٔ فراجا، ولادت حضرت زینب و روز پرستار، قهرمانی کشتی فرنگی و کشتی آزاد زیر ۲۳ سال جهان، نخبگان و مدال‌آوران علمی و ورزشی، پاسخ به نامه‌های دانشجویان، سالروز عملیات ذوالفقاری، پاسخ به نامهٔ دانش‌آموز علیرضا بخشی، ۱۳ آبان، تسلیت درگذشت کوروش زارعی، منصور انوری و رضا امیرخانی، ارتحال آیت‌الله‌العظمی وحید خراسانی، جایزهٔ ملی جوانی جمعیت، هفتهٔ بسیج، میلاد حضرت زهرا و روز زن، و اجلاسیهٔ ائمهٔ جمعه و جماعت اهل سنت. هر سند در همان ساختار پیشین (دسته، موضوع‌ها، مفاهیم با وزن و بسامد، لایه‌های زیرین و روبنایی، پیوندهای درونی، وزن راهبردی و خلاصه) نوشته شد و چهار کلید منبع هم گرفت: `source_url`، `date_shamsi`، `archive_cid` و `provenance`.
- **این اسناد شاهدند، نه حقیقت:** متن از پیکرهٔ رسمی rahbar.ir گرفته شده و تحلیل‌ها خوانش تحلیلی از خود متن‌اند؛ هیچ ادعایی در این نسخه تأیید نشده و برچسب «شاهد، نه حقیقت؛ تأییدشده نیست» روی همهٔ اسناد تازه ثبت است.
- **ارتقای نسخه به 6.3.0:** `doctrine_engine.py` (خروجی `get_system_info` و سرصفحهٔ ماژول)، `doctrine_data.json` (`_meta.version` و `_meta.documents` = ۳۴)، `complaints.json`، `Makefile`، `README.md`، `README_DOCTRINE_ENGINE.md` و `docs/README_DOCTRINE_ENGINE.md`؛ شمار «۱۵ سند» در README، `docs/DOMAIN_AND_STATIC_FALLBACK_FA.md` و `worker/README.md` به ۳۴ اصلاح شد و شمارشگر «قالب از سند» در استودیوی داشبورد پویا شد.
- **پشتیبانی موتور و API از فرادادهٔ منبع:** فیلدهای اختیاری `source_url`، `date_shamsi`، `archive_cid` و `provenance` به dataclass سند افزوده شد و در `_load_documents`، پاسخ `/api/documents/{id}`، فهرست `/api/documents` و دادهٔ داشبورد (با نمایش خط منبع در استودیو) آمد. دو دستهٔ تازهٔ «فرهنگی-اجتماعی» و «علمی-فناوری» به `DocumentCategory` اضافه شد و الگوهای وحدت ملی، اقتصاد مقاومتی و تمدن‌سازی نوین اسلامی در `related_docs` به اسناد تازهٔ مرتبط پیوند خوردند؛ ساختار درخت ۱۵۶ گره و گراف ۴۰ گره دست‌نخورده است.
- **بازسازی snapshot و bundle:** `worker/data/` و `worker/dist/persiaa-doctrine-api.mjs` با `worker/build_snapshot.py` و `worker/bundle.py` از دادهٔ تازه ساخته شدند (`system.json` نسخهٔ 6.3.0 با ۳۴ سند) و شمارش اسناد در `tests/test_invariants.py`، `tests/test_worker_snapshot.py` و `tests/test_worker_app.mjs` به ۳۴ به‌روز شد.
- **ابزار واردکردن پیش‌نویس و یادداشت ارتقا:** `tools/import_mjt_corpus.py` پیام‌های تازه‌تر از یک تاریخ را از پیکرهٔ MJT می‌خواند و فقط پیش‌نویس با فیلدهای قطعی (id، عنوان، تاریخ، `source_url`، `archive_cid`، `provenance`) و جای خالی بازبینی انسانی می‌سازد، بی‌آنکه دست به `doctrine_data.json` بزند یا متن تحلیلی را حدس بزند؛ `docs/UPGRADE_6.3.0_RAHBAR_CORPUS_FA.md` این ارتقا و معنای «شاهد، نه حقیقت» را کوتاه توضیح می‌دهد.
- **پشتیبان ثابت همین میزبان برای «دریافت از API»:** `fetchChain` در `build_app.py` اول `LIVE_API_URL` را با مهلت ۴ ثانیه صدا می‌زند و اگر جواب نداد (workers.dev در ایران فیلتر) `SNAPSHOT_PATH="data/evidence-chain.json"` را نسبی از کنار داشبورد می‌خواند و وضعیت «نسخهٔ ثابت همین میزبان» را نشان می‌دهد؛ اگر آن هم نبود، دادهٔ جاسازی‌شده با پیام «API در دسترس نیست». تست‌های `test_evidence_file_origin.mjs` و `test_dashboard_api_base.mjs` به‌روز شدند. داشبورد با این نسخه روی <https://pershiaa.qd.je/doctrine/> (GitHub Pages مخزن PerShiaA) منتشر شد.
- **یادداشت دامنه و جایگزین بی‌نیاز از دامنه:** `docs/DOMAIN_AND_STATIC_FALLBACK_FA.md` — چرا `api.pershiaa.qd.je` فعلاً وصل نمی‌شود (نام‌سرورهای دامنه روی دیجیتال‌پلت است، هیچ زونی در سه حساب کلادفلر نیست، API دیجیتال‌پلت ۴۰۹ می‌دهد)، سه گام مسعود برای انتقال دامنه به کلادفلر، جایگزین خواندن JSONهای `worker/data/` از کنار داشبورد روی GitHub Pages، و جدول تست‌شدهٔ همهٔ مسیرهای خواندنی Worker.
- **دیپلوی زندهٔ Worker روی حساب outlook کلادفلر:** `persiaa-doctrine-api` روی حساب outlook (`60f1176acdc7233923d060a298fa18a0`، زیردامنهٔ `masoudshafizadeh1-60f`) دیپلوی شد و نشانی زندهٔ <https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev> با تست دود تأیید شد (evidence-chain ۲۰۰ با ۵ ادعا/۴ مستند/۱ نیازمند بازبینی؛ نوشتن ۴۰۵؛ CORS فقط مبدأهای مجاز)؛ حساب Gmail هنوز ۴۰۳ است؛ CORS نشانی جدید و مشتق از میزبان workers.dev، `LIVE_API_URL` داشبورد و مستندات به‌روز شد.
- **API خواندنی عمومی روی Cloudflare Worker (گزینهٔ ب):** Worker سبک جاوااسکریپت `persiaa-doctrine-api` فقط مسیرهای خواندنی `GET /api/system`، `/api/evidence-chain`، `/api/documents`، `/api/documents/{id}`، `/api/patterns`، `/api/patterns/{id}`، `/api/roadmap`، `/api/skills`، `/api/plugins` و `/api/search?q=` را از عکس‌های JSON پیش‌تولیدشده در `worker/data/` (ساختهٔ `worker/build_snapshot.py`، بازتولیدپذیر با `--check`) سرو می‌کند؛ مسیرهای نوشتن و وب‌هوک پشت `doctrine_api.py` می‌مانند و Worker برای آن‌ها پاسخ ۴۰۵ JSON با راهنمای `doctrine_api.py` می‌دهد. CORS فقط برای فهرست صریح مبدأها (GitHub Pages، `pershiaa.qd.je` و `www`، خودِ workers.dev، `127.0.0.1:8000` و `localhost:8000`)؛ `Origin: null` اضافه نشد. بستهٔ تک‌فایلی با `worker/bundle.py`؛ داشبورد `doctrine_app.html` روی GitHub Pages به‌طور پیش‌فرض به آدرس زندهٔ Worker وصل می‌شود و با `?api=` قابل بازنویسی است. آزمون‌ها: `tests/test_worker_snapshot.py`، `tests/test_worker_app.mjs`، `tests/test_dashboard_api_base.mjs`.
- **شواهد اولیهٔ ادعاهای پایهٔ موتور دکترین (۵ ادعا):** فایل دادهٔ `evidence/seed_claims_evidence.json` با نقل‌قول‌های عیناً رونویسی‌شده از صفحه‌های رسمی KHAMENEI.IR (URL، تاریخ دسترسی ۲۰۲۶-۱۲-۳۰ و درجهٔ اعتماد هر شاهد) و اتصال آن در `EpistemicEngine._seed_core_claims` با تطبیق شمارهٔ ادعا + اثرانگشت SHA-256 متن ادعا؛ فقط شاهد دارای URL و نقل‌قول پذیرفته می‌شود و متن ادعا، کد قطعیت و نوع ادعا تغییر نمی‌کند. نتیجه در زنجیرهٔ شواهد: ادعاهای ۱ تا ۴ «مستند» و ادعای ۵ «نیازمند بازبینی» (بدون شاهد اولیهٔ تأییدشده)؛ دو ادعای «واقعیت» اکنون «واقعیت مستند» هستند. تفاوت‌های واژگانی منبع با متن ادعا در یادداشت رکوردها ثبت شده است. آزمون‌ها: `tests/test_seed_evidence.py` (۱۲ آزمون).
- **رفع P2 بازبینی Codex — دکمهٔ «دریافت از API» در file://:** در تب «زنجیرهٔ شواهد»، اگر داشبورد مستقیم از `file://` باز شود، دیگر درخواست بی‌صدا به API محلی فرستاده نمی‌شود؛ پیام فارسی روشن نشان می‌دهد که مرورگر درخواست از `file://` را مسدود می‌کند و راهنمایی می‌کند داشبورد را از `http://127.0.0.1:8000` باز کنید یا از دادهٔ آفلاین استفاده کنید (فهرست CORS دست‌نخورده؛ `Origin: null` اضافه نشد). آزمون‌ها: `tests/test_evidence_file_origin.mjs` + تست‌های pytest در `tests/test_evidence_chain.py`.
- **زنجیرهٔ شواهد تا اقدام:** ماژول مشترک `doctrine_evidence.py` با پنج گام «منبع و نقل‌قول ← ادعای اتمی ← رابطهٔ شاهد ← ارزیابی و فرضیهٔ رقیب ← اقدام پیشنهادی»، تب تازهٔ «زنجیرهٔ شواهد» در داشبورد (نمودار پنج‌گامی، خلاصهٔ پوشش شاهد و شکاف‌ها، کارت هر ادعا با نوع/قطعیت/دفتر شاهد) و مسیر عمومی `GET /api/evidence-chain` در FastAPI و stdlib؛ ادعای بدون URL یا نقل‌قول با وضعیت «نیازمند بازبینی» نمایش داده می‌شود و هرگز «واقعیت تأییدشده» نیست. آزمون‌ها: `tests/test_evidence_chain.py`.
- **وب‌هوک دوطرفه:** افزودن `POST /api/webhooks/inbound` برای تحلیل رویداد/متن با HMAC و موتور INTEL و ارسال callback امضاشدهٔ `analysis.completed`؛ پوشش FastAPI و stdlib، timeout پنج‌ثانیه‌ای، خطای امن 502، محدودیت بدنه/متن، مستندات فارسی و آزمون‌های بدون اتصال بیرونی.

## [Unreleased]

## [6.2.0] — 2026-06-27 — «Software Factory»

اعمال ۵ اصل کارخانه نرم‌افزار. خلاصه در یک نگاه:

| اصل | نتیجه |
|---|---|
| Make agents complain | [`COMPLAINTS.md`](COMPLAINTS.md) + `complaints.json` — ۱۴ شکایت واقعی با شاخص بدهی ماژول‌ها |
| Automate yourself out | [`Makefile`](Makefile) — verify/test/release یک‌فرمانی |
| Delete half the codebase | ۱۰,۳۴۹ → ۸,۵۰۳ خط موتور (−۱۸٪) + ۹۷KB داده از کد جدا؛ رفتار بی‌تغییر (selftest 51/51) |
| Bug → property test | ۹ باگ تاریخی + ۴ باگ تازه → ۷۹ تست hypothesis/pytest + تست node |
| Invariant proof | ۱۰ ناوردایی صریح (I1–I10) + فازی؛ ۴ نمونه نقض پیدا و رفع شد |

### تبدیل ساختار (رفع شکایت‌های C1–C4, C7–C14)
- **تفکیک داده از کد:** `doctrine_data.json` (۱۵ سند، ۳ الگو، درخت ۱۵۶ گره، گراف ۴۰ گره، چارچوب، نقشه راه). موتور بدون آن بالا نمی‌آید.
- **جدول ارسال:** `_EVALUATION_DISPATCH` جایگزین زنجیره elif ۵۲شاخه‌ای؛ افزودن ارزیابی جدید = یک خط.
- **دی‌داپ:** `_full_export()` منبع واحد `export_as_json`/`get_strategic_map`.
- **حذف کد مرده:** ۱۸ متد بی‌مرجع + enum `StrategicPattern` + `create_sample_assessment` (~۱۶۰ خط) + ~۳۰۰ خط بنر تزئینی + docstring سربرگ ۱۵۰ خطی.
- **کوکرک امن `_s()`:** رفع کلاس باگ `(x or "").strip()` در ۶ محل.

### باگ‌ها — تاریخی (B1–B9) و تازه‌یافته توسط تست property (B10–B13)
هر باگ یک تست property دارد (`tests/test_bugs_properties.py`):

- **B1** پارس enum با ورودی خراب/فارسی — `parse_threat_level` و خواهران.
- **B2** خروجی‌های غیرقابل سریال‌سازی (TypeError) — اکنون: هر خروجیِ هر نوعِ ارزیابی با هر payload → JSON-serializable.
- **B3** positions غیرdict در CLASH/DOMAINS → خطای ساخت‌یافته.
- **B4** فاز غیرعددی TRANSFORM_ROADMAP → بدون کرش.
- **B5** ورگیمینگ: امتیازها ∈ [0,100]، log=2×turn، پایان فقط طبق قاعده آستانه.
- **B6** اعتبارسنجی id پلاگین: `^[a-z0-9][a-z0-9_-]{1,39}$` + بومی‌ها بدون force رد.
- **B7** ورودی SIMULATE clamp به [0,1].
- **B8** درون‌ریزی مهارت تکراری → جایگزینی نه رکورد تکراری.
- **B9** store در opaque origin (JS) — تست مستقل node (`tests/test_store_js.mjs`).
- **B10** 🆕 `ClashMatrix.evaluate_alignment` با کلید غیرعددی positions → `ValueError` خام (نمونه نقض hypothesis: `{'': None}`).
- **B11** 🆕 `MissionDossierCompiler.compile` با `request` غیررشته‌ای → `AttributeError`.
- **B12** 🆕 `get_document`/`_get` با کلید غیرقابل‌هش → `TypeError` خام.
- **B13** 🆕 کلاس باگ `(x or "").strip()` — ریشه مشترک B11؛ کوکرک `_s()`.

### ناوردایی‌های اثبات‌شده (I1–I10) — `tests/test_invariants.py`
1. هر مقدار `_EVALUATION_DISPATCH` متد واقعی است (پیمایش کامل).
2. `APP_SPEC.supported_evaluation_types` ≡ کلیدهای جدول ارسال.
3. selftest همیشه ۱۰۰٪.
4. نوع ناشناخته → خطای ساخت‌یافته + فهرست مجاز.
5. `PLUGIN:<هرچی>` → یا اجرا یا «یافت نشد».
6. payload غیرdict → بسته‌بندی، نه کرش.
7. صحت داده seed: ۱۵ سند/۱۵۶ گره/۴۰ گره.
8. جاکارد ∈ [0,1] برای هر جفت سند.
9. فازی: هر نوع × payload بازگشتی → dict بدون exception.
10. smoke پارامتری همه انواع.

### CI
- workflow به‌روز شد: نصب hypothesis + pytest + گام selftest (قبلاً exit 5 «no tests»).

### شکسته‌ها (Breaking)
- `doctrine_data.json` باید کنار `doctrine_engine.py` باشد (مخزن/پیاده‌سازی: هر دو فایل با هم).
- متدهای حذف‌شده بی‌مرجع (C10) «API عمومی» محسوب نمی‌شوند — اگر کسی استفاده می‌کرد، issue بزند.

## [6.1.0] — 2026 (قبل)
نشست‌های موازی ورگیمینگ + کامپایلر دوسیه + تیم عامل + رفع باگ‌های B1–B9.

## [6.0.0] — 2026 (قبل)
سیستم پلاگین مهارت (SKILL.md) + تیم عامل + تئوری/رویدادها.

## [5.x] — 2026 (قبل)
NLP فارسی، استودیوی محتوا، قیف روایی، مهارت‌زنجیره، خط لوله، دشمن‌شناسی، PDFKB، SIMULATE/COMPARE.

## [3–4] — 2026 (قبل)
۷ دامنه، SYSBUILD، SCAE، DESIGN، VICTORY، SPIDER، ATTRIBUTION، NEXUS، درخت دکترین، گراف گفتمان.

## [2] — 2026 (قبل)
سیستم اسناد + پایگاه داده اسناد.

## [1] — 2026 (قبل)
هسته: POLICY/THREAT/ECONOMIC/CIVILIZATION/FOREIGN_POLICY/SOCIAL/DECISION.
