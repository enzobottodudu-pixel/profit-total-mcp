param([string]$Imagem)
# OCR do Windows (Windows.Media.Ocr) de uma imagem. Saida: texto<TAB>x<TAB>y<TAB>largura<TAB>altura<TAB>linha, em UTF-8.
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Esperar($op, $tipo) { $t = $asTask.MakeGenericMethod($tipo).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
$arq = Esperar ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Imagem)) ([Windows.Storage.StorageFile])
$fluxo = Esperar ($arq.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$dec = Esperar ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($fluxo)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bmp = Esperar ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($null -eq $motor) { Write-Error "sem OCR instalado"; exit 2 }
$res = Esperar ($motor.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
$n = 0
foreach ($l in $res.Lines) { foreach ($p in $l.Words) {
    "{0}`t{1}`t{2}`t{3}`t{4}`t{5}" -f $p.Text, [int]$p.BoundingRect.X, [int]$p.BoundingRect.Y, [int]$p.BoundingRect.Width, [int]$p.BoundingRect.Height, $n }
    $n++ }
$fluxo.Dispose()
