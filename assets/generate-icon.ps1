param([string]$OutputDirectory = $PSScriptRoot)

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
[System.IO.File]::WriteAllBytes((Join-Path $OutputDirectory 'html2exe.png'), $images[-1])
$file = [System.IO.File]::Create((Join-Path $OutputDirectory 'html2exe.ico'))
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
