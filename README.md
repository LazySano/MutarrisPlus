<p align="center"><img src="logo.svg" width="132" alt="Mutarris Plus"></p>
<h1 align="center">المُطَرِّس بلس</h1>
<p align="center"><strong>Mutarris Plus</strong><br>تحرير المانغا وترجمتها وتنسيقها بالعربية<br>Arabic manga translation, cleanup and typesetting</p>
<p align="center"><a href="#arabic">العربية</a> · <a href="#english">English</a></p>

<div dir="rtl">

<a id="arabic"></a>

## من الصفحة الخام إلى الفصل المترجم

**المُطَرِّس بلس** تطبيق مكتبي لتحرير المانغا بالعربية، مبني على [المُطَرِّس](https://github.com/adil7sai7/Mutarris) من تطوير [adil7sai7](https://github.com/adil7sai7). افتح مجلد فصل، وأزل النص الأصلي، واضبط الحوار داخل الفقاعات، ثم راجع الفصل وصدّره. يحتفظ ملف المشروع بالنصوص والأقنعة لتتمكن من تعديلها لاحقًا.

### التحميل

[ويندوز 64 بت](https://github.com/LazySano/MutarrisPlus/releases/latest/download/Mutarris-Windows.zip) · [لينكس 64 بت](https://github.com/LazySano/MutarrisPlus/releases/latest/download/Mutarris-Linux.zip) · [جميع الإصدارات](https://github.com/LazySano/MutarrisPlus/releases)

أُضيف بناء macOS لأجهزة Apple Silicon إلى الشيفرة بعد إصدار 1.1.0. عند توفر حزمة <code>Mutarris-macOS.zip</code> في الإصدارات، فكّ ضغطها وانقل <code>Mutarris.app</code> إلى مجلد التطبيقات.

### أدوات العمل

- **التبييض والترميم** لاكتشاف الفقاعات وإزالة النصوص من الخلفيات، مع فرش يدوية للاستنساخ والتصحيح.
- **الترجمة والمطابقة** لقراءة النصوص وربط الحوار بملفات الترجمة من نوع SRT وASS، مع اقتراحات ترجمة اختيارية عبر واجهة برمجية.
- **التنسيق العربي** للتحكم في الخط والمحاذاة وتوازن السطور بالكشيدة والانحناء والمنظور والتدرجات والحدود المزدوجة.
- **المراجعة** لمقارنة الصفحة بالأصل، وتدقيق حوار الفصل، وتوحيد الأسماء والمصطلحات بالقواميس.
- **الحفظ والتصدير** لمتابعة العمل من ملف <code>project.mutarris</code> وتصدير الصور أو ملفات PSD بطبقات حوار قابلة للتحرير أو مرسومة، مع الحفاظ على الخلفية منفصلة.

### التشغيل من المصدر

استخدم Python 3.12 في بيئة افتراضية. نفّذ الأوامر أدناه من مجلد المشروع. بعض أدوات الذكاء الاصطناعي تتطلب نماذج إضافية غير مضمّنة في الشيفرة. قد ترسل ميزات الترجمة الخارجية النص إلى المزوّد الذي تختاره.

</div>

<a id="english"></a>

## From raw pages to a translated chapter

**Mutarris Plus** is a desktop editor for Arabic manga translation, based on [Mutarris by adil7sai7](https://github.com/adil7sai7/Mutarris). Open a chapter folder, clean the artwork, fit Arabic dialogue into speech balloons and review the result against the original. The interface is in Arabic.

- **Clean up artwork** with balloon detection, background inpainting, cloning and manual brushes.
- **Match dialogue** using OCR, SRT or ASS subtitles and optional translation providers.
- **Typeset Arabic** with font profiles, per-word styling, curved text, perspective, gradients and double outlines.
- **Review a chapter** with a dialogue table, terminology dictionaries and a before-and-after view.
- **Resume and export** using editable project files, numbered images or layered PSD files.

### Run from source

Use a Python 3.12 virtual environment. Some AI tools require additional model files. External translation providers may receive the text you submit.

#### Windows · PowerShell

```powershell
git clone https://github.com/LazySano/MutarrisPlus.git
cd MutarrisPlus
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-studio.txt
.\.venv\Scripts\python.exe studio.py
```

#### Linux

```bash
git clone https://github.com/LazySano/MutarrisPlus.git
cd MutarrisPlus
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-studio.txt
.venv/bin/python studio.py
```

<div dir="rtl">

## التحديثات والإصدارات

يفحص التطبيق الإصدارات المستقرة في [صفحة الإصدارات](https://github.com/LazySano/MutarrisPlus/releases) بعد فتح البرنامج. تظهر ملاحظات الإصدار عند وجود إصدار أحدث متوافق مع نظامك. اختر تحديث النسخة المحمولة أو فتح صفحة الإصدار أو تأجيل التحديث. يعيد الفحص اليدوي من الأدوات المتقدمة إظهار الإصدار الذي تخطّيته.

لتشغيل واجهة Qt Quick على ويندوز، استخدم <code>run_windows.bat</code>. تظل واجهة PyQt5 متاحة عبر <code>run_windows.bat --classic</code> أو <code>python mutarris.py</code>.

### نشر إصدار للمشرفين

1. حدّث [ملاحظات الإصدار](RELEASE.md) واكتب التغييرات التي تريد إظهارها للمستخدم.
2. ارفع التعديلات ثم أنشئ وسمًا جديدًا مثل <code>v1.1.0</code> على الالتزام المطلوب، أو شغّل مسار الإصدار يدويًا من Actions برقم جديد.
3. انتظر نجاح بناء ويندوز ولينكس وماك وظهور الحزم الست في صفحة الإصدار. يأخذ التطبيق رقم النسخة من الوسم والملاحظات من وصف الإصدار المنشور. تعديل الملف وحده لا يرسل إشعارًا.

</div>

## Updates and releases

Packaged builds check this fork for a newer stable release. Review the notes before installing, or skip a version and check again manually. Maintainers can edit [RELEASE.md](RELEASE.md) and push a new numeric tag such as `v1.1.0`. The release workflow packages Qt Quick for Windows, Linux and Apple Silicon Macs, writes the version into each build, and publishes the Markdown notes and platform archives. Use the full ZIP for a first installation.

Qt Quick uses PySide6, Tajawal and Material Symbols Rounded. See the [font license](ui_fonts/OFL.txt) and [icon license](ui_fonts/Symbols-LICENSE.txt). The classic editor remains available via `python mutarris.py`.

## المساهمات والاعتمادات · Credits

[Report an issue / الإبلاغ عن مشكلة](https://github.com/LazySano/MutarrisPlus/issues) · [Original project / المشروع الأصلي](https://github.com/adil7sai7/Mutarris) · [Support the original developer / دعم المطوّر الأصلي](https://buymeacoffee.com/adil7sai)

The editor builds on PyQt5, ONNX Runtime, Comic Text Detector, LaMa, Manga-OCR, Florence-2, RapidOCR and PaddleOCR. Model availability depends on the installation.

## الترخيص · License

[GNU GPL v3.0](LICENSE) · [Upstream project](https://github.com/adil7sai7/Mutarris). Fonts, icons and external models retain their respective licenses.
