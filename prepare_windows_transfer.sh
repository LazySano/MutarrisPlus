#!/usr/bin/env bash
set -euo pipefail

# Prepares a clean, minimal folder ready to copy to Windows (excludes backups,
# sample chapters, personal creator bridge, benchmark images, and stray files).

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="${1:-$SRC_DIR/../Mutarris_Windows_Source}"

echo "Source: $SRC_DIR"
echo "Output: $OUT_DIR"

rm -rf "$OUT_DIR"
mkdir -p "$OUT_DIR/models/manga_ocr" "$OUT_DIR/style_engine" "$OUT_DIR/fonts"

# Core Python source files (no _private_creator, no *.bak)
PY_FILES=(
    mutarris.py
    qt_runtime.py
    quick_workspace.py
    quick_forms.py
    studio.py
    onboarding_tour.py
    updater.py
    cleaner.py
    advanced_tools.py
    ai_region_tools.py
    api_translator.py
    help_guide.py
    idml_importer.py
    project_manager.py
    psd_exporter.py
    script_parser.py
    subtitle_aligner.py
    ui_theme.py
)
for f in "${PY_FILES[@]}"; do
    cp -f "$SRC_DIR/$f" "$OUT_DIR/$f"
done

# Icons & Windows build kit
META_FILES=(
    mutarris_icon.png
    mutarris_icon.ico
    requirements.txt
    requirements-studio.txt
    requirements-build.txt
    logo.svg
    mutarris.spec
    build_windows.bat
    run_windows.bat
    run_studio.bat
    README.md
)
for f in "${META_FILES[@]}"; do
    if [[ -f "$SRC_DIR/$f" ]]; then
        cp -f "$SRC_DIR/$f" "$OUT_DIR/$f"
    fi
done

cp -r "$SRC_DIR/qml" "$OUT_DIR/"
mkdir -p "$OUT_DIR/ui_fonts"
cp -f "$SRC_DIR/ui_fonts/"* "$OUT_DIR/ui_fonts/"
cp -f "$SRC_DIR/fonts/"* "$OUT_DIR/fonts/"

# Clean style_engine (no benchmark_188_outputs, no __pycache__)
cp -f "$SRC_DIR/style_engine/arabic_style_brain.py" "$OUT_DIR/style_engine/"
cp -f "$SRC_DIR/style_engine/golden_corpus_185_187.json" "$OUT_DIR/style_engine/"
cp -f "$SRC_DIR/style_engine/qt_font_calibration.json" "$OUT_DIR/style_engine/"

# ONNX models (excluding test_orig.png / test_inpaint.png)
cp -f "$SRC_DIR/models/comictextdetector.pt.onnx" "$OUT_DIR/models/"
cp -f "$SRC_DIR/models/lama_mat.onnx" "$OUT_DIR/models/"
cp -f "$SRC_DIR/models/manga_ocr/encoder_model.onnx" "$OUT_DIR/models/manga_ocr/"
cp -f "$SRC_DIR/models/manga_ocr/decoder_model.onnx" "$OUT_DIR/models/manga_ocr/"
cp -f "$SRC_DIR/models/manga_ocr/vocab.txt" "$OUT_DIR/models/manga_ocr/"

echo ""
echo "=== Clean Windows Transfer Summary ==="
du -sh "$OUT_DIR" "$OUT_DIR/models" "$OUT_DIR/models/manga_ocr" "$OUT_DIR/fonts" "$OUT_DIR/style_engine"
echo "Done! Transfer '$OUT_DIR' to Windows and run build_windows.bat"
