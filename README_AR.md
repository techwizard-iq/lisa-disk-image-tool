# Lisa Disk Image Tool

أداة مفتوحة المصدر لإنشاء وقراءة واستخراج ملفات أقراص Apple Lisa LOS 3.0
بصيغة DiskCopy 4.2 (`.dc42`).

يوفر المشروع واجهة رسومية تعمل بواسطة Tkinter، بالإضافة إلى أوامر CLI.

> هذا مشروع مجتمعي غير رسمي، ولا يتبع شركة Apple ولا يحظى بتأييد منها.

## الوظائف

- إنشاء صورة 400KB من مجلد كامل أو ملفات مختارة.
- عرض Lisa Catalog مع File ID والحجم والنوع.
- استخراج ملف محدد أو جميع الملفات.
- تحويل ملفات `.TEXT` إلى تنسيق Lisa Workshop، مع منع انقسام السطر الواحد
  بين صفحات النص ذات حجم 1024 byte.
- تحويل `MINESWEEPER-MAIN.TEXT` إلى `MINESWEEPER/MAIN.TEXT`.
- دعم الملفات الثنائية مع الحفاظ على محتواها.
- إعادة حساب Data checksum وTag checksum والتحقق منهما.

## ملاحظة قانونية مهمة

لا يحتوي المشروع على أي Disk Images أو ROMs أو ملفات من نظام Apple Lisa.

يجب على المستخدم توفير Blank Lisa LOS 3.0 DC42 image حصل عليها بصورة
قانونية. لا ترفع ملفات `.dc42` إلى GitHub مع المشروع.

## التشغيل من Source Code

```powershell
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -e .
lisa-disk-tool-gui
```

أو شغّل:

```text
Run_Lisa_Disk_Tool.bat
```

## استخدام CLI

إنشاء صورة:

```powershell
lisa-disk-tool create SourceFolder Output.dc42 --template Blank.dc42
```

عرض الملفات:

```powershell
lisa-disk-tool list Output.dc42
```

استخراج الملفات:

```powershell
lisa-disk-tool extract Output.dc42 ExtractedFiles
```

## بناء Windows EXE

```text
build_windows_exe.bat
```

الملف الناتج:

```text
dist\LisaDiskImageTool.exe
```

لا يحتوي ملف EXE على Disk Image؛ يختار المستخدم القالب من داخل البرنامج.

## حدود الإصدار 0.1.1

- يدعم Lisa LOS 3.0 بحجم 400KB و12-byte tags.
- إنشاء الصور يعتمد على Blank template متوافق يحتوي `{F7}`.
- يمكن قراءة واستخراج الصور المملوءة.
- لا يمكن حاليًا إضافة وحذف الملفات مباشرة داخل صورة مملوءة.

## التطوير بمساعدة الذكاء الاصطناعي

تم تصميم وتطوير هذا المشروع بواسطة صادق المهندس (techwizard)، بمساعدة ChatGPT من OpenAI في توليد بعض أجزاء الكود، وإعادة هيكلته، وكتابة الوثائق والاختبارات.

تمت مراجعة واختبار ودمج جميع المخرجات التي ساعد بها الذكاء الاصطناعي من قبل مطور المشروع، وهو المسؤول عن النسخة النهائية وصيانة المشروع وإصداراته.

## الترخيص

كود المشروع ووثائقه تحت ترخيص [MIT](LICENSE). لا يشمل الترخيص أي برامج أو
صور أقراص أو علامات تجارية تابعة إلى Apple أو أي جهة أخرى.
