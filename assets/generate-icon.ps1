param([string]$OutputDirectory = $PSScriptRoot,
      [ValidateSet('brand', 'app')][string]$Kind = 'brand')

Add-Type -AssemblyName System.Drawing
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null

function New-RoundedPath([single]$X, [single]$Y, [single]$W, [single]$H, [single]$R) {
    $path = [System.Drawing.Drawing2D.GraphicsPath]::new()
    $d = 2 * $R
    $path.AddArc($X, $Y, $d, $d, 180, 90)
    $path.AddArc(($X + $W - $d), $Y, $d, $d, 270, 90)
    $path.AddArc(($X + $W - $d), ($Y + $H - $d), $d, $d, 0, 90)
    $path.AddArc($X, ($Y + $H - $d), $d, $d, 90, 90)
    $path.CloseFigure()
    return $path
}

$bitmap = [System.Drawing.Bitmap]::new(1024, 1024, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($bitmap)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.ScaleTransform(4, 4)
if ($Kind -eq 'brand') {
$background = New-RoundedPath 8 8 240 240 48
$gradient = [System.Drawing.Drawing2D.LinearGradientBrush]::new(
    [System.Drawing.Rectangle]::new(8, 8, 240, 240),
    [System.Drawing.ColorTranslator]::FromHtml('#163B66'),
    [System.Drawing.ColorTranslator]::FromHtml('#101C36'), 55)
$g.FillPath($gradient, $background)
$window = New-RoundedPath 36 46 176 134 18
$cyan = [System.Drawing.ColorTranslator]::FromHtml('#63E0F2')
$pen = [System.Drawing.Pen]::new($cyan, 9)
$pen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
$pen.StartCap = $pen.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
$g.DrawPath($pen, $window)
$g.DrawLine($pen, 38, 83, 210, 83)
$brush = [System.Drawing.SolidBrush]::new($cyan)
$g.FillEllipse($brush, 53, 60, 10, 10)
$g.FillEllipse($brush, 70, 60, 10, 10)
$g.DrawLines($pen, [System.Drawing.Point[]]@([System.Drawing.Point]::new(92, 103), [System.Drawing.Point]::new(75, 122), [System.Drawing.Point]::new(92, 141)))
$g.DrawLines($pen, [System.Drawing.Point[]]@([System.Drawing.Point]::new(121, 103), [System.Drawing.Point]::new(138, 122), [System.Drawing.Point]::new(121, 141)))
$gold = [System.Drawing.SolidBrush]::new([System.Drawing.ColorTranslator]::FromHtml('#FFC35A'))
$g.FillEllipse($gold, 158, 145, 76, 76)
$arrow = [System.Drawing.Pen]::new([System.Drawing.ColorTranslator]::FromHtml('#17243E'), 8)
$arrow.StartCap = $arrow.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
$arrow.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
$g.DrawLine($arrow, 178, 183, 212, 183)
$g.DrawLines($arrow, [System.Drawing.Point[]]@([System.Drawing.Point]::new(198, 169), [System.Drawing.Point]::new(212, 183), [System.Drawing.Point]::new(198, 197)))
} else {
    $background = New-RoundedPath 25 43 206 170 20
    $gradient = [System.Drawing.Drawing2D.LinearGradientBrush]::new(
        [System.Drawing.Rectangle]::new(25, 43, 206, 170),
        [System.Drawing.ColorTranslator]::FromHtml('#526479'),
        [System.Drawing.ColorTranslator]::FromHtml('#344256'), 90)
    $g.FillPath($gradient, $background)
    $window = New-RoundedPath 33 51 190 154 14
    $brush = [System.Drawing.SolidBrush]::new([System.Drawing.ColorTranslator]::FromHtml('#F1F4F7'))
    $g.FillPath($brush, $window)
    $gold = [System.Drawing.SolidBrush]::new([System.Drawing.ColorTranslator]::FromHtml('#AAB9C8'))
    $state = $g.Save()
    $g.SetClip($window)
    $g.FillRectangle($gold, 33, 51, 190, 38)
    $g.Restore($state)
    $pen = [System.Drawing.Pen]::new([System.Drawing.ColorTranslator]::FromHtml('#63788E'), 7)
    $pen.StartCap = $pen.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
    $g.DrawLine($pen, 49, 70, 52, 70)
    $g.DrawLine($pen, 66, 70, 69, 70)
    $arrow = [System.Drawing.Pen]::new([System.Drawing.ColorTranslator]::FromHtml('#C0CCD8'), 7)
    $arrow.StartCap = $arrow.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
    $g.DrawLine($arrow, 58, 120, 159, 120)
    $g.DrawLine($arrow, 58, 141, 183, 141)
    $g.DrawLine($arrow, 58, 162, 133, 162)
}
$g.Dispose()

$sizes = @(16, 24, 32, 48, 64, 128, 256)
$images = @()
foreach ($size in $sizes) {
    $small = [System.Drawing.Bitmap]::new($size, $size, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $draw = [System.Drawing.Graphics]::FromImage($small)
    $draw.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $draw.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $draw.DrawImage($bitmap, 0, 0, $size, $size)
    $draw.Dispose()
    $stream = [System.IO.MemoryStream]::new()
    $small.Save($stream, [System.Drawing.Imaging.ImageFormat]::Png)
    $images += ,$stream.ToArray()
    $stream.Dispose()
    $small.Dispose()
}
$basename = if ($Kind -eq 'brand') { 'html2exe' } else { 'app-default' }
[System.IO.File]::WriteAllBytes((Join-Path $OutputDirectory "$basename.png"), $images[-1])
$file = [System.IO.File]::Create((Join-Path $OutputDirectory "$basename.ico"))
$writer = [System.IO.BinaryWriter]::new($file)
try {
    $writer.Write([uint16]0); $writer.Write([uint16]1); $writer.Write([uint16]$sizes.Count)
    $offset = 6 + 16 * $sizes.Count
    for ($i = 0; $i -lt $sizes.Count; $i++) {
        $dimension = [byte]($sizes[$i] % 256)
        $writer.Write($dimension); $writer.Write($dimension)
        $writer.Write([byte]0); $writer.Write([byte]0)
        $writer.Write([uint16]1); $writer.Write([uint16]32)
        $writer.Write([uint32]$images[$i].Length); $writer.Write([uint32]$offset)
        $offset += $images[$i].Length
    }
    foreach ($image in $images) { $writer.Write([byte[]]$image) }
} finally {
    $writer.Dispose(); $file.Dispose(); $bitmap.Dispose()
    $background.Dispose(); $gradient.Dispose(); $window.Dispose(); $pen.Dispose()
    $brush.Dispose(); $gold.Dispose(); $arrow.Dispose()
}
