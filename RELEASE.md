## المُطَرِّس بلس 1.2.0

- وازن أطوال السطور العربية بالكشيدة داخل فقاعات الحوار، تلقائيًا أثناء التنسيق أو يدويًا من أدوات النص. يمكنك التراجع عن الموازنة اليدوية.
- صدّر النصوص إلى Photoshop كطبقات PSD قابلة للتحرير مع تأثيرات الحدود، أو اختر الطبقات النقطية للحفاظ على مظهر النص. يتوفر أيضًا ملف JSX اختياري.
- أصلحنا اكتشاف الكشيدة في خطوط مثل تاجوال على Qt 6، وأضفنا خيارات الموازنة والتصدير إلى واجهة QML.
- أصلحنا تشغيل مثبّت تحديثات ويندوز في الخلفية للتحديثات التالية.
- ستُضاف حزمة Mac لأجهزة Apple Silicon عند نجاح بنائها. الحزمة غير موثّقة من Apple.

**للترقية من 1.1.0 على ويندوز ولينكس** احفظ مشروعك وخذ نسخة احتياطية. في ويندوز قد يُغلق محدّث 1.1.0 دون تثبيت التحديث. نوصي بإغلاق التطبيق وفك ضغط Mutarris-Windows-update.zip ثم نسخ محتويات مجلد Mutarris فوق ملفات النسخة الحالية مع قبول الاستبدال والإبقاء على مجلد models. في لينكس استخدم التحديث من داخل التطبيق. للتثبيت الأول، اختر الحزمة الكاملة بدون كلمة update.

## Mutarris Plus 1.2.0

- Balance Arabic lines in speech bubbles with kashida during automatic formatting or from the text tools. Manual balancing supports Undo.
- Export editable Photoshop text layers with stroke effects, or keep raster layers for visual fidelity. An optional JSX companion file is available.
- Fixed kashida detection for fonts such as Tajawal on Qt 6 and added balancing and export controls to the QML interface.
- Fixed the Windows background installer for future updates.
- Apple Silicon packages will be attached when the macOS build succeeds. The app is not notarized by Apple.

**Upgrading from 1.1.0 on Windows or Linux** Save and back up your work. The Windows 1.1.0 updater may exit without installing the update. Close the app, extract Mutarris-Windows-update.zip and copy the contents of Mutarris over your current installation. Replace matching files and keep the models folder. On Linux, use the in-app updater. For a fresh installation, download the full archive without “update” in its name.
