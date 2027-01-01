<p align="center"><img src="logo.svg" width="132" alt="Mutarris Plus"></p>
<h1 align="center">المُطَرِّس بلس</h1>
<p align="center"><strong>Mutarris Plus</strong><br>تحرير المانغا وترجمتها وتنسيقها بالعربية<br>Arabic manga translation, cleanup and typesetting</p>
<p align="center"><a href="#arabic">العربية</a> · <a href="#english">English</a></p>

<div dir="rtl">

<a id="arabic"></a>

## من الصفحة الخام إلى الفصل المترجم

**المُطَرِّس بلس** تطبيق مكتبي لتحرير المانغا بالعربية، مبني على [المُطَرِّس](https://github.com/adil7sai7/Mutarris) من تطوير [adil7sai7](https://github.com/adil7sai7). افتح مجلد فصل، وأزل النص الأصلي، واضبط الحوار داخل الفقاعات، ثم راجع الفصل وصدّره. يحتفظ ملف المشروع بالنصوص والأقنعة لتتمكن من تعديلها لاحقًا.

### أدوات العمل

- **التبييض والترميم** لاكتشاف الفقاعات وإزالة النصوص من الخلفيات، مع فرش يدوية للاستنساخ والتصحيح.
- **الترجمة والمطابقة** لقراءة النصوص وربط الحوار بملفات الترجمة من نوع SRT وASS، مع اقتراحات ترجمة اختيارية عبر واجهة برمجية.
- **التنسيق العربي** للتحكم في الخط والمحاذاة والانحناء والمنظور والتدرجات والحدود المزدوجة.
- **المراجعة** لمقارنة الصفحة بالأصل، وتدقيق حوار الفصل، وتوحيد الأسماء والمصطلحات بالقواميس.
- **الحفظ والتصدير** لمتابعة العمل من ملف <code>project.mutarris</code> وتصدير الصور أو ملفات PSD بطبقات منفصلة للحوار والخلفية.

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
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe mutarris.py
```

#### Linux

```bash
git clone https://github.com/LazySano/MutarrisPlus.git
cd MutarrisPlus
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python mutarris.py
```

## المساهمات والاعتمادات · Credits

[Report an issue / الإبلاغ عن مشكلة](https://github.com/LazySano/MutarrisPlus/issues) · [Original project / المشروع الأصلي](https://github.com/adil7sai7/Mutarris) · [Support the original developer / دعم المطوّر الأصلي](https://buymeacoffee.com/adil7sai)

The editor builds on PyQt5, ONNX Runtime, Comic Text Detector, LaMa, Manga-OCR, Florence-2, RapidOCR and PaddleOCR. Model availability depends on the installation.
