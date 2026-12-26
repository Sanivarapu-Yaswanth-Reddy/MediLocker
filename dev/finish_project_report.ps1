# Opens the report in Word, fills in the index (table of contents) and page numbers, saves it, and exports a PDF.
#   powershell -File dev\finish_project_report.ps1 <full path to .docx> [index font size] [space after each index line]
param([string]$Docx, [double]$TocSize = 10.5, [double]$TocAfter = 2)
$pdf = [System.IO.Path]::ChangeExtension($Docx, ".pdf")
$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    $doc = $word.Documents.Open($Docx)
    $doc.Fields.Update() | Out-Null
    foreach ($toc in $doc.TablesOfContents) {
        $toc.Update()
        $toc.Range.ParagraphFormat.SpaceBefore = 0
        $toc.Range.ParagraphFormat.SpaceAfter = $TocAfter
        $toc.Range.ParagraphFormat.LineSpacingRule = 0   # single
        $toc.Range.Font.Size = $TocSize
        foreach ($p in $toc.Range.Paragraphs) {              # the chapters stand out from their sections
            $p.Range.Font.Bold = [int]($p.LeftIndent -lt 5)
        }
    }
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.UpdatePageNumbers() }
    # the folder tree of the source code: page numbers, each page once per entry
    $refs = @($doc.Fields | Where-Object { $_.Code.Text -match "PAGEREF c_" })
    foreach ($f in $refs) { [void]$f.Update() }
    for ($k = $refs.Count - 1; $k -gt 0; $k--) {
        $a = [regex]::Match($refs[$k].Code.Text, "c_(\d+)_(\d+)")
        $b = [regex]::Match($refs[$k - 1].Code.Text, "c_(\d+)_(\d+)")
        if ($a.Success -and $a.Groups[1].Value -eq $b.Groups[1].Value -and $refs[$k].Result.Text -eq $refs[$k - 1].Result.Text) {
            [void]$doc.Range($refs[$k].Code.Start - 3, $refs[$k].Result.End + 1).Delete()     # the ", " and the repeated number
        }
    }
    $doc.Save()
    $doc.ExportAsFixedFormat($pdf, 17)   # 17 = PDF
    $doc.Close()
    "pdf: $pdf"
} finally {
    $word.Quit()
}
