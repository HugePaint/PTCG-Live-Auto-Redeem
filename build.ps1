$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

python -m pip install -U pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller

# Warm OCR models into %USERPROFILE%\.paddlex
python -c "from paddleocr import PaddleOCR; PaddleOCR(text_detection_model_name='PP-OCRv6_tiny_det', text_recognition_model_name='PP-OCRv6_tiny_rec', engine='onnxruntime', device='cpu', use_doc_orientation_classify=False, use_doc_unwarping=False, use_textline_orientation=False); print('models ready')"

if (Get-Command upx -ErrorAction SilentlyContinue) {
    Write-Host "UPX found — compression enabled in spec"
} else {
    Write-Host "UPX not on PATH — PyInstaller will skip compression if UPX missing"
}

if (Test-Path dist) { Remove-Item -Recurse -Force dist }
if (Test-Path build) { Remove-Item -Recurse -Force build }

python -m PyInstaller --noconfirm ptcg_live_auto_redeem.spec

$out = Join-Path $PSScriptRoot "dist\PTCG-Live-Auto-Redeem"
Copy-Item "packaging\README.txt" $out -Force
if (Test-Path "layout_override.json") {
    Copy-Item "layout_override.json" $out -Force
}

# pywin32 may ship Pythonwin IDE bits unused by this app
$pythonwin = Join-Path $out "_internal\Pythonwin"
if (Test-Path $pythonwin) {
    Remove-Item -Recurse -Force $pythonwin
    Write-Host "Removed unused Pythonwin from bundle"
}

$bytes = (Get-ChildItem $out -Recurse -File | Measure-Object Length -Sum).Sum
Write-Host ("Output: {0}" -f $out)
Write-Host ("Size: {0:N1} MB" -f ($bytes / 1MB))

$models = Join-Path $out "_internal\.paddlex\official_models"
if (-not (Test-Path (Join-Path $models "PP-OCRv6_tiny_det_onnx\inference.onnx"))) {
    throw "Missing bundled det model"
}
if (-not (Test-Path (Join-Path $models "PP-OCRv6_tiny_rec_onnx\inference.onnx"))) {
    throw "Missing bundled rec model"
}
Write-Host "Bundle checks OK"

$zip = Join-Path $PSScriptRoot "dist\PTCG-Live-Auto-Redeem.zip"
if (Test-Path $zip) { Remove-Item -Force $zip }
Compress-Archive -Path (Join-Path $out "*") -DestinationPath $zip -Force
Write-Host ("Zip: {0:N1} MB" -f ((Get-Item $zip).Length / 1MB))
